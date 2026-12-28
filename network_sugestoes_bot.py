# -*- coding: utf-8 -*-
"""
network_sugestoes_bot.py (v2.1)
Acessa Minha Rede -> Amplie sua rede (/mynetwork/grow/) no LinkedIn,
captura perfis das seções:
  - "Pessoas que talvez você conheça com base nas suas atividades recentes"
  - "Sugestões para você"
Usa extração robusta via JavaScript (raw string para não quebrar '\n' e '\s')
para garantir nome, cargo e URL reais no crm_vagas.db e deduplicação confiável.
"""

import os
import random
import sqlite3
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

DB_PATH = "crm_vagas.db"
CHROME_PROFILE = os.path.abspath("chrome_profile")

MAX_CONEXOES_POR_CICLO = 5
MAX_CONEXOES_POR_DIA = 15

SECOES_ALVO = [
    "Pessoas que talvez você conheça com base nas suas atividades recentes",
    "Sugestões para você",
    "People you may know based on your recent activity",
    "Suggestions for you",
]


def log_db(nivel, mensagem):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "network_sugestoes_bot", nivel, mensagem),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass
    print(f"[{nivel}] {mensagem}")


def garantir_tabela_contatos():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS contatos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            cargo TEXT,
            empresa_id INTEGER,
            linkedin_url TEXT UNIQUE,
            status_conexao TEXT,
            data_contato TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def contar_convites_hoje():
    hoje = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT COUNT(*) FROM contatos WHERE data_contato LIKE ?",
        (f"{hoje}%",),
    ).fetchone()
    conn.close()
    return row[0] if row else 0


def contato_ja_existe(url):
    if not url:
        return False
    conn = sqlite3.connect(DB_PATH)
    existe = conn.execute("SELECT 1 FROM contatos WHERE linkedin_url = ?", (url,)).fetchone() is not None
    conn.close()
    return existe


def salvar_contato(nome, cargo, url, origem):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        INSERT OR IGNORE INTO contatos (nome, cargo, empresa_id, linkedin_url, status_conexao, data_contato)
        VALUES (?, ?, NULL, ?, ?, ?)
        """,
        (
            nome[:120],
            f"{cargo[:120]} [{origem}]" if cargo else f"[{origem}]",
            url,
            "PENDENTE",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()


def extrair_dados_do_card(btn):
    """
    Sobe na árvore DOM a partir do botão 'Conectar' até encontrar o card individual
    que contém um link '/in/' (e no máximo 4 links '/in/' para não pegar a grade inteira).
    Retorna (nome, cargo, url_perfil).
    """
    try:
        dados = btn.evaluate(
            r"""(el) => {
                let node = el.parentElement;
                for (let step = 0; step < 8 && node; step++) {
                    const inLinks = Array.from(node.querySelectorAll('a[href*="/in/"]'));
                    if (inLinks.length > 0 && inLinks.length <= 4) {
                        const rawHref = inLinks[0].getAttribute('href') || '';
                        let url = rawHref.split('?')[0];
                        if (url && !url.startsWith('http')) {
                            url = 'https://www.linkedin.com' + url;
                        }

                        const ignore = new Set([
                            'conectar', 'connect', 'pendente', 'pending', 'seguir', 'follow',
                            'fechar', 'dismiss', 'enviar', 'remover', 'remove', 'mais', 'more'
                        ]);
                        const lines = (node.innerText || '')
                            .split('\n')
                            .map(s => s.trim())
                            .filter(s => s.length > 1 && !ignore.has(s.toLowerCase()));

                        let nome = '';
                        let cargo = '';
                        if (lines.length > 0) nome = lines[0];
                        if (lines.length > 1) cargo = lines[1];

                        if (!nome) {
                            const aria = el.getAttribute('aria-label') || '';
                            const mPt = aria.match(/Convidar\s+(.+?)\s+para\s+se\s+conectar/i);
                            const mEn = aria.match(/Invite\s+(.+?)\s+to\s+connect/i);
                            if (mPt) nome = mPt[1].trim();
                            else if (mEn) nome = mEn[1].trim();
                        }

                        return { nome, cargo, url };
                    }
                    node = node.parentElement;
                }

                const aria = el.getAttribute('aria-label') || '';
                const mPt = aria.match(/Convidar\s+(.+?)\s+para\s+se\s+conectar/i);
                const mEn = aria.match(/Invite\s+(.+?)\s+to\s+connect/i);
                const nome = mPt ? mPt[1].trim() : (mEn ? mEn[1].trim() : '');
                return { nome, cargo: '', url: '' };
            }"""
        )
        if isinstance(dados, dict):
            nome = (dados.get("nome") or "").strip() or "Perfil LinkedIn"
            cargo = (dados.get("cargo") or "").strip()
            url = (dados.get("url") or "").strip()
            return nome, cargo, url
    except Exception as e:
        log_db("WARNING", f"Falha ao extrair dados do card: {e}")
    return "Perfil LinkedIn", "", ""


def executar_sugestoes_network():
    garantir_tabela_contatos()

    enviados_hoje = contar_convites_hoje()
    if enviados_hoje >= MAX_CONEXOES_POR_DIA:
        log_db("INFO", f"Limite diário atingido ({enviados_hoje}/{MAX_CONEXOES_POR_DIA}). Ciclo encerrado.")
        return

    restante_dia = MAX_CONEXOES_POR_DIA - enviados_hoje
    limite_agora = min(MAX_CONEXOES_POR_CICLO, restante_dia)
    log_db("INFO", f"Iniciando sugestões de rede (enviados hoje: {enviados_hoje}, limite neste ciclo: {limite_agora}).")

    enviados_ciclo = 0

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            CHROME_PROFILE, headless=False, viewport={"width": 1280, "height": 800}
        )
        page = context.pages[0] if context.pages else context.new_page()

        try:
            page.goto("https://www.linkedin.com/mynetwork/grow/", wait_until="domcontentloaded", timeout=30000)
            time.sleep(random.uniform(5, 7))

            for _ in range(3):
                page.mouse.wheel(0, 700)
                time.sleep(1.5)

            for secao in SECOES_ALVO:
                if enviados_ciclo >= limite_agora:
                    break

                titulo_sec = page.locator(f"h2:has-text('{secao}'), h3:has-text('{secao}'), span:has-text('{secao}')").first
                if titulo_sec.count() == 0:
                    continue

                log_db("INFO", f"Seção encontrada: {secao}")
                container = titulo_sec.locator("xpath=ancestor::section[1]")
                if container.count() == 0:
                    container = titulo_sec.locator("xpath=ancestor::div[contains(@class, 'artdeco-card')][1]")
                if container.count() == 0:
                    continue

                botoes_conectar = container.locator(
                    "button:has-text('Conectar'), button:has-text('Connect')"
                )
                qtd = botoes_conectar.count()

                for i in range(qtd):
                    if enviados_ciclo >= limite_agora:
                        break
                    try:
                        btn = botoes_conectar.nth(i)
                        if not btn.is_visible():
                            continue

                        nome, cargo, url_perfil = extrair_dados_do_card(btn)

                        if url_perfil and contato_ja_existe(url_perfil):
                            continue

                        btn.scroll_into_view_if_needed()
                        time.sleep(random.uniform(1.0, 2.0))
                        btn.click(timeout=5000)
                        time.sleep(random.uniform(2.0, 3.5))

                        btn_sem_nota = page.locator(
                            "button:has-text('Enviar sem nota'), button:has-text('Send without a note')"
                        ).first
                        if btn_sem_nota.count() > 0 and btn_sem_nota.is_visible():
                            btn_sem_nota.click()
                            time.sleep(random.uniform(1.5, 2.5))

                        origem = "ATIVIDADE_RECENTE" if "atividade" in secao.lower() or "activity" in secao.lower() else "SUGESTOES_PARA_VOCE"
                        salvar_contato(nome, cargo, url_perfil or f"sem_url_{int(time.time())}_{i}", origem)
                        enviados_ciclo += 1
                        detalhe = f"{nome}" + (f" | {cargo[:45]}" if cargo else "")
                        log_db("INFO", f"Convite enviado [{origem}]: {detalhe} ({enviados_ciclo}/{limite_agora})")

                        time.sleep(random.uniform(4.0, 8.0))
                    except Exception as e_card:
                        log_db("WARNING", f"Erro ao processar card na seção '{secao}': {e_card}")

        except Exception as e:
            log_db("ERROR", f"Erro ao executar sugestões de rede: {e}")
        finally:
            context.close()

    log_db("INFO", f"Finalizado. Novos convites enviados neste ciclo: {enviados_ciclo}")


if __name__ == "__main__":
    executar_sugestoes_network()
