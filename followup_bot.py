import json
import sqlite3
import time
import random
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright

from resiliencia_bots import CooldownPerfis
_cooldown_chat = CooldownPerfis(ttl_segundos=3600.0)

# ================= CONFIGURAÇÕES =================
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "crm_vagas.db"
CONFIG_PATH = BASE_DIR / "config_crm.json"
CHROME_PROFILE_DIR = str(BASE_DIR / "chrome_profile")

HEADLESS = False
MAX_CONTATOS_POR_CICLO = 10
PAUSA_MIN_SEG = 4
PAUSA_MAX_SEG = 8
# =================================================

PALAVRAS_RECRUTADOR = [
    "recrutador", "recruiter", "talent", "aquisição de talentos",
    "aquisicao de talentos", "rh", "recursos humanos", "people",
    "hunting", "headhunter", "seleção", "selecao", "attrition",
    "hr ", "hrbp", "tech recruiter", "it recruiter"
]

STATUS_PENDENTES_ACEITE = (
    "CONVITE_ENVIADO",
    "CONVITE_ENVIADO_SEM_NOTA",
    "CONVITE_ENVIADO_DIRETO"
)

MSG_FOLLOWUP_RECRUTADOR_PADRAO = (
    "Olá, {primeiro_nome}! Muito obrigado por aceitar a conexão.\n\n"
    "Acompanho o trabalho da {empresa} e achei importante estarmos conectados por aqui. "
    "Atuo há +20 anos liderando Operações de TI, Cloud, Data Center e Sustentação em missão crítica "
    "(Meios de Pagamento e Tech), com foco em governança, observabilidade e automação com IA.\n\n"
    "Fico à disposição caso surjam oportunidades de liderança ou projetos aderentes ao meu perfil. "
    "Será um prazer manter contato!"
)
MSG_FOLLOWUP_COMPATIVEL_PADRAO = (
    "Olá, {primeiro_nome}! Muito obrigado por aceitar o convite.\n\n"
    "Trabalho com liderança de Infraestrutura, Cloud Operations, Data Center e Sustentação 24x7, "
    "unindo governança, observabilidade e automação com IA. "
    "Acompanho a atuação da {empresa} e seria ótimo trocarmos experiências sobre tecnologia "
    "e desafios da área por aqui. Um abraço!"
)


def _carregar_mensagens_config():
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return cfg.get("mensagens_crm", {})
        except Exception:
            pass
    return {}


def gerar_mensagem_pos_aceite(nome: str, cargo: str, empresa: str, status_origem: str) -> str:
    primeiro_nome = (nome or "").strip().split()[0].capitalize() if nome else "tudo bem"
    empresa_limpa = (empresa or "sua empresa").strip()
    cargo_lower = (cargo or "").lower()
    eh_recrutador = any(p in cargo_lower for p in PALAVRAS_RECRUTADOR)

    msgs_cfg = _carregar_mensagens_config()
    if eh_recrutador:
        template = msgs_cfg.get("followup_recrutador") or MSG_FOLLOWUP_RECRUTADOR_PADRAO
    else:
        template = msgs_cfg.get("followup_compativel") or MSG_FOLLOWUP_COMPATIVEL_PADRAO

    return (
        template
        .replace("{primeiro_nome}", primeiro_nome)
        .replace("{nome}", primeiro_nome)
        .replace("{empresa}", empresa_limpa)
        .replace("{empresa_limpa}", empresa_limpa)
    )


def pausa_humana(min_s: int = PAUSA_MIN_SEG, max_s: int = PAUSA_MAX_SEG):
    time.sleep(random.uniform(min_s, max_s))


def conectar_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def registrar_log(conn, mensagem: str, nivel: str = "INFO"):
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{agora}] [FOLLOWUP_BOT] [{nivel}] {mensagem}")
    try:
        conn.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (agora, "followup_bot", nivel, mensagem)
        )
        conn.commit()
    except Exception:
        pass


def buscar_contatos_aguardando_aceite(conn):
    placeholders = ",".join("?" for _ in STATUS_PENDENTES_ACEITE)
    query = (
        "SELECT c.id, c.nome, c.cargo, c.linkedin_url, c.status_conexao, "
        "COALESCE(e.nome, 'sua empresa') AS empresa_nome "
        "FROM contatos c LEFT JOIN empresas e ON c.empresa_id = e.id "
        f"WHERE c.status_conexao IN ({placeholders}) AND c.linkedin_url IS NOT NULL "
        "ORDER BY c.id ASC LIMIT ?"
    )
    return conn.execute(query, (*STATUS_PENDENTES_ACEITE, MAX_CONTATOS_POR_CICLO)).fetchall()


def verificar_e_enviar_mensagem(page, conn, contato) -> bool:
    contato_id = contato["id"]
    nome = contato["nome"]
    cargo = contato["cargo"]
    url_perfil = contato["linkedin_url"]
    empresa_nome = contato["empresa_nome"]
    status_origem = contato["status_conexao"]
    try:
        _chave_chat = (url_perfil or str(nome)).strip().lower()
        if _chave_chat and _cooldown_chat.bloqueado(_chave_chat):
            registrar_log(conn, f"Cooldown ativo para {nome} @ {empresa_nome} (pulando chat)")
            return False
        page.goto(url_perfil, wait_until="domcontentloaded", timeout=60000)
        pausa_humana(3, 6)
        topo = page.locator("main section").first
        if topo.locator("button:has-text('Pendente'), button:has-text('Pending')").count() > 0:
            registrar_log(conn, f"Ainda aguardando aceite: {nome} @ {empresa_nome}")
            return False
        btn_msg = topo.locator(
            "button:has-text('Mensagem'), button:has-text('Message'), "
            "a:has-text('Mensagem'), a:has-text('Message')"
        ).first
        if btn_msg.count() == 0 or not btn_msg.is_visible():
            registrar_log(conn, f"Botão 'Mensagem' ainda indisponível para {nome} @ {empresa_nome}")
            return False
        btn_msg.click(force=True)
        pausa_humana(2, 4)
        mensagem = gerar_mensagem_pos_aceite(nome, cargo, empresa_nome, status_origem)
        caixa_chat = page.locator(
            "div.msg-form__contenteditable[contenteditable='true'], "
            "div[role='textbox'][contenteditable='true']"
        ).last
        if caixa_chat.count() == 0 or not caixa_chat.is_visible():
            _chave_chat = str(nome).strip().lower()
            if _chave_chat:
                _cooldown_chat.registrar_falha(_chave_chat)
            registrar_log(conn, f"Janela de chat não abriu para {nome} @ {empresa_nome}", nivel="WARNING")
            return False
        caixa_chat.click(force=True)
        pausa_humana(1, 2)
        caixa_chat.fill(mensagem)
        pausa_humana(1, 2)
        btn_enviar = page.locator(
            "button.msg-form__send-button, button[type='submit']:has-text('Enviar'), button[type='submit']:has-text('Send')"
        ).last
        if btn_enviar.count() > 0 and btn_enviar.is_visible() and btn_enviar.is_enabled():
            btn_enviar.click(force=True)
            pausa_humana(2, 4)
            agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "UPDATE contatos SET status_conexao = ?, data_contato = ? WHERE id = ?",
                ("MENSAGEM_POS_ACEITE_ENVIADA", agora, contato_id)
            )
            conn.commit()
            persona = "Recrutador" if any(p in (cargo or "").lower() for p in PALAVRAS_RECRUTADOR) else "Par/Gestor"
            registrar_log(conn, f"Mensagem pós-aceite ({persona}) enviada para {nome} @ {empresa_nome}")
            btn_fechar = page.locator("button.msg-overlay-bubble-header__control--close-btn, button[aria-label*='Fechar conversa' i]").last
            if btn_fechar.count() > 0 and btn_fechar.is_visible():
                btn_fechar.click(force=True)
            return True
        else:
            registrar_log(conn, f"Botão 'Enviar' do chat não ficou habilitado para {nome} @ {empresa_nome}", nivel="WARNING")
    except Exception as e:
        registrar_log(conn, f"Erro no follow-up de {nome} ({empresa_nome}): {e}", nivel="ERROR")
    return False


def executar_followup():
    if not DB_PATH.exists():
        print(f"[ERRO] Banco de dados não encontrado em: {DB_PATH}")
        return
    conn = conectar_db()
    contatos = buscar_contatos_aguardando_aceite(conn)
    if not contatos:
        registrar_log(conn, "Nenhum contato aguardando verificação de aceite no momento.")
        conn.close()
        return
    registrar_log(conn, f"Verificando {len(contatos)} contato(s) pendente(s) de aceite.")
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE_DIR,
            headless=HEADLESS,
            slow_mo=80
        )
        page = browser.pages[0]
        enviados = 0
        for contato in contatos:
            if verificar_e_enviar_mensagem(page, conn, contato):
                enviados += 1
                pausa_humana(6, 12)
        browser.close()
    registrar_log(conn, f"Ciclo de follow-up finalizado. Mensagens enviadas: {enviados}")
    conn.close()


if __name__ == "__main__":
    executar_followup()
