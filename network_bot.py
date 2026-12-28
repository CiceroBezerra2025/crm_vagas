import json
import sqlite3
import time
import random
from pathlib import Path
from datetime import datetime
from urllib.parse import quote
from playwright.sync_api import sync_playwright

# ================= CONFIGURAÇÕES =================
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "crm_vagas.db"
CONFIG_PATH = BASE_DIR / "config_crm.json"
CHROME_PROFILE_DIR = str(BASE_DIR / "chrome_profile")

HEADLESS = False                # Mude para True depois de validar o funcionamento
MAX_EMPRESAS_POR_CICLO = 3      # Segurança contra bloqueios do LinkedIn
MAX_CONVITES_POR_EMPRESA = 3    # Quantidade máxima de convites por empresa/ciclo
PAUSA_MIN_SEG = 4
PAUSA_MAX_SEG = 9
LIMITE_NOTA_GRATUITA = 200      # Limite rígido exibido pelo LinkedIn na conta gratuita
# =================================================

PALAVRAS_RECRUTADOR = [
    "recrutador", "recruiter", "talent", "aquisição de talentos",
    "aquisicao de talentos", "rh", "recursos humanos", "people",
    "hunting", "headhunter", "seleção", "selecao", "attrition",
    "hr ", "hrbp", "tech recruiter", "it recruiter"
]

TERMOS_LIXO_NOME = [
    "dados de contato", "grupo em comum", "grupos em comum",
    "conteúdo de mídia", "conteudo de midia", "exibir todos",
    "ver perfil", "atividades", "seguidores", "conexões", "conexoes",
    "mensagem", "conectar", "seguir", "saiba mais"
]

SEGMENTOS_LIXO_URL = [
    "/overlay/", "/details/", "/opportunities/", "/recent-activity/", "/edit/"
]

MSG_RECRUTADOR_PADRAO = (
    "Olá, {primeiro_nome}! Acompanho a {empresa} e gostaria de me conectar. "
    "+20 anos liderando Operações de TI, Cloud e Sustentação 24x7. Será um prazer ampliar a rede!"
)
MSG_COMPATIVEL_PADRAO = (
    "Olá, {primeiro_nome}! Atuo com liderança de Infraestrutura, Cloud e Sustentação 24x7 "
    "com foco em observabilidade e IA. Ótimo nos conectarmos para trocar experiências!"
)


def _carregar_mensagens_config():
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return cfg.get("mensagens_crm", {})
        except Exception:
            pass
    return {}


def gerar_mensagem_conexao(nome: str, cargo: str, empresa: str) -> str:
    primeiro_nome = (nome or "").strip().split()[0].capitalize() if nome else "tudo bem"
    empresa_limpa = (empresa or "sua empresa").strip()
    cargo_lower = (cargo or "").lower()
    eh_recrutador = any(p in cargo_lower for p in PALAVRAS_RECRUTADOR)

    msgs_cfg = _carregar_mensagens_config()
    if eh_recrutador:
        template = msgs_cfg.get("recrutador") or MSG_RECRUTADOR_PADRAO
    else:
        template = msgs_cfg.get("compativel") or MSG_COMPATIVEL_PADRAO

    msg = (
        template
        .replace("{primeiro_nome}", primeiro_nome)
        .replace("{nome}", primeiro_nome)
        .replace("{empresa}", empresa_limpa)
        .replace("{empresa_limpa}", empresa_limpa)
    )
    if len(msg) > LIMITE_NOTA_GRATUITA:
        msg = msg[:LIMITE_NOTA_GRATUITA - 3].rstrip() + "..."
    return msg


def pausa_humana(min_s: int = PAUSA_MIN_SEG, max_s: int = PAUSA_MAX_SEG):
    time.sleep(random.uniform(min_s, max_s))


from resiliencia_bots import CooldownPerfis
_cooldown_convites = CooldownPerfis(ttl_segundos=3600.0)

def conectar_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def registrar_log(conn, mensagem: str, nivel: str = "INFO"):
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{agora}] [NETWORK_BOT] [{nivel}] {mensagem}")
    try:
        conn.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (agora, "network_bot", nivel, mensagem)
        )
        conn.commit()
    except Exception:
        pass


def buscar_empresas_aprovadas(conn):
    cur = conn.cursor()
    return cur.execute(
        "SELECT id, nome, linkedin_url FROM empresas "
        "WHERE status_ia = 'APROVADA_AUTO' AND (seguindo IS NULL OR seguindo = 0) LIMIT ?",
        (MAX_EMPRESAS_POR_CICLO,)
    ).fetchall()


def url_perfil_valida(url: str) -> bool:
    u = (url or "").lower()
    if "/in/" not in u:
        return False
    return not any(seg in u for seg in SEGMENTOS_LIXO_URL)


def nome_perfil_valido(nome: str) -> bool:
    n = (nome or "").strip().lower()
    if len(n) < 3 or n[0].isdigit():
        return False
    return not any(lixo in n for lixo in TERMOS_LIXO_NOME)


def seguir_empresa(page, conn, nome_empresa: str, url_empresa: str) -> str:
    if not url_empresa:
        return "NAO_ENCONTRADO"
    try:
        page.goto(url_empresa, wait_until="domcontentloaded", timeout=60000)
        pausa_humana(4, 7)
        botoes_seguindo = page.locator(
            "button:has-text('Seguindo'), button:has-text('Following'), "
            "button[aria-label*='Seguindo' i], button[aria-label*='Following' i]"
        )
        for i in range(min(botoes_seguindo.count(), 5)):
            btn = botoes_seguindo.nth(i)
            if btn.is_visible():
                registrar_log(conn, f"Já seguia a empresa '{nome_empresa}' no LinkedIn.")
                return "JA_SEGUIA"
        candidatos = page.locator(
            "button[aria-label^='Seguir ' i], button[aria-label^='Follow ' i], "
            "button:has-text('Seguir'), button:has-text('Follow')"
        )
        for i in range(min(candidatos.count(), 10)):
            btn = candidatos.nth(i)
            if not btn.is_visible():
                continue
            texto = (btn.inner_text() or "").strip().lower().replace("+", "").strip()
            aria = (btn.get_attribute("aria-label") or "").strip().lower()
            if texto in ("seguir", "follow") or aria.startswith("seguir ") or aria.startswith("follow "):
                if "seguindo" not in texto and "following" not in texto:
                    try:
                        btn.click(force=True, timeout=5000)
                        pausa_humana(2, 4)
                        return "SEGUIU"
                    except Exception:
                        continue
        registrar_log(conn, f"Botão 'Seguir' não encontrado ou inerte em '{nome_empresa}' ({url_empresa}).", nivel="WARNING")
    except Exception as e:
        registrar_log(conn, f"Erro ao seguir '{nome_empresa}': {e}", nivel="ERROR")
    return "NAO_ENCONTRADO"


def salvar_contato(conn, empresa_id, nome: str, cargo: str, url_perfil: str, status_envio: str, nome_empresa: str):
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO contatos (empresa_id, vaga_id, nome, cargo, linkedin_url, status_conexao, data_contato) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (empresa_id, None, nome, cargo, url_perfil, status_envio, agora)
    )
    conn.commit()
    registrar_log(conn, f"Convite salvo ({status_envio}) para {nome} ({cargo}) @ {nome_empresa}")


def enviar_convite_pessoa(page, conn, empresa_id, nome_empresa: str, url_perfil: str, nome: str, cargo: str) -> bool:
    if not url_perfil_valida(url_perfil) or not nome_perfil_valido(nome):
        return False
    if url_perfil and _cooldown_convites.bloqueado(url_perfil):
        registrar_log(conn, f"Pulando por cooldown: {url_perfil}", "INFO")
        return "COOLDOWN"
    existe = conn.execute("SELECT 1 FROM contatos WHERE linkedin_url = ?", (url_perfil,)).fetchone()
    if existe:
        registrar_log(conn, f"Perfil já abordado anteriormente: {nome}")
        return False
    try:
        page.goto(url_perfil, wait_until="domcontentloaded", timeout=60000)
        pausa_humana(3, 6)
        mensagem = gerar_mensagem_conexao(nome=nome, cargo=cargo, empresa=nome_empresa)
        topo = page.locator("main")
        if topo.locator("button:has-text('Pendente'), button:has-text('Pending')").count() > 0:
            registrar_log(conn, f"Convite já estava pendente para {nome} @ {nome_empresa}")
            return False
        btn_conectar = topo.locator(
            "button:has-text('Conectar'), button:has-text('Connect'), "
            "button[aria-label*='Conectar' i], button[aria-label*='Connect' i], a:has-text('Conectar'), a:has-text('Connect')"
        ).first
        if btn_conectar.count() == 0 or not btn_conectar.is_visible():
            btn_mais = topo.locator(
                "button[aria-label*='Mais ações' i], button[aria-label*='More actions' i]"
            ).first
            if btn_mais.count() > 0 and btn_mais.is_visible():
                btn_mais.click(force=True)
                pausa_humana(1, 2)
                btn_conectar = page.locator(
                    "div[role='menuitem']:has-text('Conectar'), div[role='menuitem']:has-text('Connect'), "
                    "div.artdeco-dropdown__item:has-text('Conectar'), div.artdeco-dropdown__item:has-text('Connect')"
                ).first
        if btn_conectar.count() == 0 or not btn_conectar.is_visible():
            registrar_log(conn, f"Botão 'Conectar' indisponível no topo de {nome} ({cargo}) @ {nome_empresa}", nivel="INFO")
            return False
        btn_conectar.click(force=True)
        pausa_humana(2, 4)
        modal = page.locator("button:has-text('Adicionar nota'), button:has-text('Add a note'), button:has-text('Enviar sem nota'), button:has-text('Send without a note')")
        if modal.count() > 0:
            nota_adicionada = False
            btn_nota = page.locator("button:has-text('Adicionar nota'), button:has-text('Add a note')").first
            if btn_nota.count() > 0 and btn_nota.is_visible() and btn_nota.is_enabled():
                btn_nota.click(force=True)
                pausa_humana(1, 2)
                caixa_msg = page.locator("textarea[name='message'], textarea").first
                if caixa_msg.count() > 0 and caixa_msg.is_visible():
                    caixa_msg.fill(mensagem)
                    pausa_humana(1, 2)
                    nota_adicionada = True
            btn_enviar = page.locator(
                "button:has-text('Enviar convite'), button:has-text('Enviar agora'), "
                "button:has-text('Enviar'), button:has-text('Send')"
            ).first
            if btn_enviar.count() > 0 and btn_enviar.is_visible() and btn_enviar.is_enabled():
                btn_enviar.click(force=True)
                pausa_humana(2, 4)
                status = "CONVITE_ENVIADO" if nota_adicionada else "CONVITE_ENVIADO_SEM_NOTA"
                salvar_contato(conn, empresa_id, nome, cargo, url_perfil, status, nome_empresa)
                return True
            btn_sem_nota = page.locator(
                "button:has-text('Enviar sem nota'), button:has-text('Send without a note')"
            ).first
            if btn_sem_nota.count() > 0 and btn_sem_nota.is_visible() and btn_sem_nota.is_enabled():
                btn_sem_nota.click(force=True)
                pausa_humana(2, 4)
                salvar_contato(conn, empresa_id, nome, cargo, url_perfil, "CONVITE_ENVIADO_SEM_NOTA", nome_empresa)
                return True
            registrar_log(conn, f"Modal abriu para {nome}, mas nenhum botão de envio ficou ativo.", nivel="WARNING")
            btn_fechar = page.locator("button[aria-label='Fechar'], button[aria-label='Dismiss']").first
            if btn_fechar.count() > 0 and btn_fechar.is_visible():
                btn_fechar.click(force=True)
            return False
        if topo.locator("button:has-text('Pendente'), button:has-text('Pending')").count() > 0:
            salvar_contato(conn, empresa_id, nome, cargo, url_perfil, "CONVITE_ENVIADO_DIRETO", nome_empresa)
            return True
        registrar_log(conn, f"Nenhum modal abriu e botão não virou 'Pendente' para {nome} @ {nome_empresa}", nivel="WARNING")
    except Exception as e:
        if url_perfil:
            _cooldown_convites.registrar_falha(url_perfil)
        registrar_log(conn, f"Erro ao enviar convite para {nome} ({nome_empresa}): {e}", nivel="ERROR")
    return False


def buscar_e_conectar_pessoas(page, conn, empresa_id, nome_empresa: str):
    termos = [
        f"{nome_empresa} recrutador",
        f"{nome_empresa} rh",
        f"{nome_empresa} infraestrutura",
        f"{nome_empresa} ti"
    ]
    enviados = 0
    for termo in termos:
        if enviados >= MAX_CONVITES_POR_EMPRESA:
            break
        url_busca = f"https://www.linkedin.com/search/results/people/?keywords={quote(termo)}"
        try:
            page.goto(url_busca, wait_until="domcontentloaded", timeout=60000)
            pausa_humana(4, 6)
            page.mouse.wheel(0, 900)
            pausa_humana(2, 3)
            links = page.locator("main a[href*='/in/']")
            urls_vistas = set()
            for i in range(min(links.count(), 20)):
                if enviados >= MAX_CONVITES_POR_EMPRESA:
                    break
                href = links.nth(i).get_attribute("href") or ""
                url_perfil = href.split("?")[0].rstrip("/") + "/"
                if not url_perfil_valida(url_perfil) or url_perfil in urls_vistas:
                    continue
                texto_link = (links.nth(i).inner_text() or "").strip().splitlines()
                nome = texto_link[0].strip() if texto_link else ""
                if not nome_perfil_valido(nome) or "cicero da silva bezerra" in nome.lower():
                    continue
                urls_vistas.add(url_perfil)
                cargo = "RH / TI" if ("recrutador" in termo or "rh" in termo) else "Profissional de TI"
                if enviar_convite_pessoa(page, conn, empresa_id, nome_empresa, url_perfil, nome, cargo):
                    enviados += 1
                    pausa_humana(5, 10)
        except Exception as e:
            if url_perfil:
                _cooldown_convites.registrar_falha(url_perfil)
            registrar_log(conn, f"Erro na busca de contatos para '{termo}': {e}", nivel="ERROR")


def executar_networking():
    if not DB_PATH.exists():
        print(f"[ERRO] Banco de dados não encontrado em: {DB_PATH}")
        return
    conn = conectar_db()
    empresas = buscar_empresas_aprovadas(conn)
    if not empresas:
        registrar_log(conn, "Nenhuma empresa APROVADA_AUTO pendente de networking.")
        conn.close()
        return
    registrar_log(conn, f"Iniciando networking para {len(empresas)} empresa(s) aprovada(s).")
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE_DIR,
            headless=HEADLESS,
            slow_mo=80
        )
        page = browser.pages[0]
        for emp in empresas:
            emp_id = emp["id"]
            emp_nome = emp["nome"]
            emp_url = emp["linkedin_url"]
            registrar_log(conn, f"Processando empresa: {emp_nome}")
            resultado_follow = seguir_empresa(page, conn, emp_nome, emp_url)
            if resultado_follow in ("SEGUIU", "JA_SEGUIA"):
                agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    "UPDATE empresas SET seguindo = 1, data_follow = ? WHERE id = ?",
                    (agora, emp_id)
                )
                conn.commit()
                registrar_log(conn, f"Status atualizado no banco (seguindo=1) para: {emp_nome} [{resultado_follow}]")
            buscar_e_conectar_pessoas(page, conn, emp_id, emp_nome)
            pausa_humana(6, 12)
        browser.close()
    registrar_log(conn, "Ciclo de networking finalizado.")
    conn.close()


if __name__ == "__main__":
    executar_networking()
