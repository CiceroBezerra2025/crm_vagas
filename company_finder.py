import json
import os
import random
import sqlite3
import time
from datetime import datetime
from urllib.parse import quote_plus
from dotenv import load_dotenv
from google import genai
from playwright.sync_api import sync_playwright
from resiliencia_bots import executar_com_retry

try:
    from ai_matcher import MEU_PERFIL
except ImportError:
    MEU_PERFIL = """
    Profissional de Tecnologia com experiência em desenvolvimento de software,
    automação, dados e cloud. Busco empresas de tecnologia, fintechs, SaaS ou
    startups com cultura de engenharia forte, vagas remotas ou híbridas.
    """

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

DB_PATH = "crm_vagas.db"
CHROME_PROFILE_DIR = "./chrome_profile"
MAX_EMPRESAS_POR_BUSCA = 5

PALAVRAS_CHAVE_PADRAO = [
    "fintech brasil",
    "SaaS tecnologia",
    "desenvolvimento de software",
    "consultoria de dados cloud",
]


def registrar_log(nivel: str, mensagem: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
        (datetime.now().isoformat(), "COMPANY_FINDER", nivel, mensagem)
    )
    conn.commit()
    conn.close()
    print(f"[{nivel}] {mensagem}")


def pausa_humana(min_seg=3.0, max_seg=6.0):
    time.sleep(random.uniform(min_seg, max_seg))


def gerar_palavras_chave_com_ia(perfil: str, quantidade: int = 5) -> list[str]:
    prompt = f"""
    Com base no perfil profissional abaixo, sugira exatamente {quantidade} termos curtos
    (de 2 a 4 palavras cada) para buscar EMPRESAS aderentes na busca do LinkedIn
    (exemplos: "fintech brasil", "SaaS B2B", "consultoria cloud dados").

    Responda APENAS com um array JSON válido de strings, sem texto adicional.

    PERFIL DO CANDIDATO:
    {perfil}
    """
    try:
        resposta = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        texto = resposta.text.strip().replace("```json", "").replace("```", "").strip()
        termos = json.loads(texto)
        if isinstance(termos, list) and len(termos) > 0:
            registrar_log("INFO", f"Palavras-chave geradas pela IA: {', '.join(termos)}")
            return termos[:quantidade]
    except Exception as e:
        registrar_log("WARNING", f"Falha ao gerar termos via IA ({e}). Usando lista padrão.")

    return PALAVRAS_CHAVE_PADRAO


def salvar_empresa_nova(nome: str, url: str, setor: str, descricao: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO empresas (nome, linkedin_url, setor, descricao, seguindo, status_ia)
               VALUES (?, ?, ?, ?, 0, 'NOVA')""",
            (nome.strip(), url.strip(), setor.strip(), descricao.strip())
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def buscar_empresas():
    total_novas = 0
    palavras_chave = gerar_palavras_chave_com_ia(MEU_PERFIL, quantidade=5)

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE_DIR,
            headless=False,  # Mude para True depois que validar o login
            slow_mo=150
        )
        page = browser.pages[0]

        for termo in palavras_chave:
            try:
                url_busca = (
                    f"https://www.linkedin.com/search/results/companies/"
                    f"?keywords={quote_plus(termo)}"
                )
                print(f"\n--> Buscando empresas para: '{termo}'")
                executar_com_retry(lambda: page.goto(url_busca, wait_until="domcontentloaded", timeout=60000), tentativas=2, espera_base_seg=3.0)
                pausa_humana(4, 7)

                page.mouse.wheel(0, 700)
                pausa_humana(2, 4)

                links = page.locator("a[href*='/company/']").all()
                vistas_nesta_busca = set()
                coletadas_no_termo = 0

                for link in links:
                    if coletadas_no_termo >= MAX_EMPRESAS_POR_BUSCA:
                        break

                    href = link.get_attribute("href")
                    if not href or "/company/" not in href:
                        continue

                    url_limpa = href.split("?")[0].rstrip("/") + "/"
                    if url_limpa in vistas_nesta_busca:
                        continue

                    nome = link.inner_text().strip().split("\n")[0]
                    if not nome or len(nome) < 2:
                        continue

                    vistas_nesta_busca.add(url_limpa)

                    try:
                        container_texto = link.locator("xpath=ancestor::li[1]").inner_text().strip()
                        linhas = [l.strip() for l in container_texto.split("\n") if l.strip()]
                        setor = linhas[1] if len(linhas) > 1 else termo
                        descricao = " | ".join(linhas[2:4]) if len(linhas) > 2 else f"Encontrada pela busca: {termo}"
                    except Exception:
                        setor = termo
                        descricao = f"Encontrada pela busca: {termo}"

                    if salvar_empresa_nova(nome, url_limpa, setor, descricao):
                        total_novas += 1
                        coletadas_no_termo += 1
                        registrar_log("INFO", f"Nova empresa encontrada: {nome} ({url_limpa})")

                pausa_humana(5, 10)

            except Exception as e:
                registrar_log("ERROR", f"Erro ao buscar '{termo}': {str(e)}")

        browser.close()

    print(f"\nFinalizado! {total_novas} novas empresas adicionadas à fila de avaliação da IA.")


if __name__ == "__main__":
    buscar_empresas()
