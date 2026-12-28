import json
import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
from resiliencia_bots import executar_com_retry

def _erro_ia_transitorio(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(k in msg for k in ('503', 'UNAVAILABLE', '429', 'TIMEOUT'))

DB_PATH = "crm_vagas.db"

# ================= EDITE COM O SEU PERFIL =================
MEU_PERFIL = """
Profissional de Tecnologia com experiência em desenvolvimento de software,
automação, dados e cloud. Busco empresas de tecnologia, fintechs, SaaS ou
startups com cultura de engenharia forte, vagas remotas ou híbridas (SP/Sorocaba).
"""
# ==========================================================



# === CARREGAMENTO AUTOMATICO DO PERFIL CONSOLIDADO (3 FONTES) ===
from pathlib import Path as _Path
_PERFIL_FILE = _Path(__file__).parent / "perfil_consolidado.txt"
if _PERFIL_FILE.exists():
    MEU_PERFIL = _PERFIL_FILE.read_text(encoding="utf-8")


def registrar_log(nivel: str, mensagem: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
        (datetime.now().isoformat(), "AI_MATCHER", nivel, mensagem)
    )
    conn.commit()
    conn.close()
    print(f"[{nivel}] {mensagem}")


def classificar_por_score(score: int) -> str:
    if score >= 85:
        return "APROVADA_AUTO"
    elif score >= 60:
        return "REVISAO_MANUAL"
    return "DESCARTADA"


def avaliar_com_ia(tipo: str, titulo: str, descricao: str) -> dict:
    prompt = f"""
    Avalie a aderência deste(a) {tipo} ao perfil do candidato abaixo.
    Responda APENAS em JSON válido com duas chaves:
    - "match_score": número inteiro de 0 a 100
    - "justificativa": frase curta explicando o motivo da nota

    PERFIL DO CANDIDATO:
    {MEU_PERFIL}

    {tipo.upper()}:
    Nome/Título: {titulo}
    Detalhes/Setor: {descricao}
    """
    import time
    resposta = None
    modelos_fallback = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]
    ultimo_erro = None
    for modelo in modelos_fallback:
        for tentativa in range(3):
            try:
                resposta = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                )
                break
            except Exception as e:
                ultimo_erro = e
                msg = str(e)
                if ('503' in msg or 'UNAVAILABLE' in msg or '429' in msg) and tentativa < 2:
                    espera = (tentativa + 1) * 5
                    print(f"[WARNING] {modelo} indisponivel ({msg[:40]}). Retry em {espera}s...")
                    time.sleep(espera)
                else:
                    break
        if resposta is not None:
            break
    if resposta is None:
        raise ultimo_erro
    texto = resposta.text.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(texto)


def avaliar_empresas_novas():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, nome, setor, descricao FROM empresas WHERE status_ia = 'NOVA' OR status_ia IS NULL"
    )
    empresas = cursor.fetchall()
    conn.close()

    for emp_id, nome, setor, desc in empresas:
        texto_empresa = f"Setor: {setor or 'Não informado'} | Descrição: {desc or 'Empresa de tecnologia'}"
        try:
            resultado = avaliar_com_ia("empresa", nome, texto_empresa)
            score = int(resultado["match_score"])
            justificativa = resultado["justificativa"]
            status = classificar_por_score(score)

            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute(
                """UPDATE empresas
                   SET match_score = ?, justificativa_ia = ?, status_ia = ?
                   WHERE id = ?""",
                (score, justificativa, status, emp_id)
            )
            conn.commit()
            conn.close()

            registrar_log("INFO", f"Empresa '{nome}' avaliada: {score}% -> {status}")
        except Exception as e:
            registrar_log("ERROR", f"Erro ao avaliar empresa '{nome}': {str(e)}")


if __name__ == "__main__":
    avaliar_empresas_novas()

def avaliar_vagas_novas():
    import json
    import sqlite3

    conn = sqlite3.connect("crm_vagas.db")
    vagas = conn.execute(
        "SELECT id, titulo, empresa_nome, localidade, descricao FROM vagas WHERE status = 'NOVA'"
    ).fetchall()

    if not vagas:
        conn.close()
        print("[INFO] Nenhuma vaga NOVA para avaliar.")
        return

    for vaga_id, titulo, empresa_nome, localidade, descricao in vagas:
        texto_vaga = f"Empresa: {empresa_nome or 'N/A'} | Local: {localidade or 'N/A'} | Descricao: {(descricao or '')[:2500]}"
        try:
            res = avaliar_com_ia("vaga", titulo, texto_vaga)
            if isinstance(res, dict):
                score = int(res.get("match_score", res.get("score", 0)))
                just = res.get("justificativa", "")
            else:
                s = str(res)
                dados = json.loads(s[s.find("{"):s.rfind("}") + 1])
                score = int(dados.get("match_score", dados.get("score", 0)))
                just = dados.get("justificativa", "")

            novo_status = classificar_por_score(score)
            conn.execute(
                "UPDATE vagas SET match_score = ?, justificativa_ia = ?, status = ? WHERE id = ?",
                (score, just, novo_status, vaga_id),
            )
            conn.commit()
            registrar_log("INFO", f"Vaga '{titulo}' avaliada: {score}% -> {novo_status}")
        except Exception as e:
            registrar_log("ERROR", f"Erro ao avaliar vaga '{titulo}': {e}")

    conn.close()
