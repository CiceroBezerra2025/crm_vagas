# -*- coding: utf-8 -*-
import os
import random
import sqlite3
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

DB_PATH = "crm_vagas.db"
CHROME_PROFILE = os.path.abspath("chrome_profile")
MAX_CANDIDATURAS_POR_CICLO = 5


def log_db(nivel, mensagem):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "job_apply_bot", nivel, mensagem),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass
    print(f"[{nivel}] {mensagem}")


def atualizar_status(vaga_id, status, data_candidatura=None):
    conn = sqlite3.connect(DB_PATH)
    if data_candidatura:
        conn.execute(
            "UPDATE vagas SET status = ?, data_candidatura = ? WHERE id = ?",
            (status, data_candidatura, vaga_id),
        )
    else:
        conn.execute("UPDATE vagas SET status = ? WHERE id = ?", (status, vaga_id))
    conn.commit()
    conn.close()


def executar_candidaturas():
    conn = sqlite3.connect(DB_PATH)
    vagas = conn.execute(
        "SELECT id, titulo, empresa_nome, url, tipo_candidatura FROM vagas "
        "WHERE status IN ('APROVADA_AUTO', 'APROVADA_MANUAL') "
        "ORDER BY COALESCE(match_score, 0) DESC LIMIT ?",
        (MAX_CANDIDATURAS_POR_CICLO,),
    ).fetchall()
    conn.close()

    if not vagas:
        log_db("INFO", "Nenhuma vaga aprovada pendente para candidatura.")
        return

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            CHROME_PROFILE, headless=False, viewport={"width": 1280, "height": 800}
        )
        page = context.pages[0] if context.pages else context.new_page()

        for vaga_id, titulo, empresa_nome, url, tipo in vagas:
            if tipo != "EASY_APPLY":
                atualizar_status(vaga_id, "EXTERNA_PENDENTE")
                log_db("INFO", f"Vaga externa movida para fila manual: {titulo} | {empresa_nome}")
                continue

            try:
                log_db("INFO", f"Tentando Easy Apply: {titulo} | {empresa_nome}")
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(random.uniform(3, 5))

                btn_easy = page.locator(
                    "button.jobs-apply-button, button:has-text('Candidatura simplificada'), button:has-text('Easy Apply')"
                ).first
                if btn_easy.count() == 0:
                    atualizar_status(vaga_id, "EXTERNA_PENDENTE")
                    log_db("INFO", f"Sem botão Easy Apply, movida para externa: {titulo}")
                    continue

                btn_easy.click()
                time.sleep(random.uniform(2, 3))

                enviado = False
                for _ in range(8):
                    btn_enviar = page.locator(
                        "button:has-text('Enviar candidatura'), button:has-text('Submit application')"
                    ).first
                    if btn_enviar.count() > 0 and btn_enviar.is_visible():
                        btn_enviar.click()
                        time.sleep(3)
                        enviado = True
                        break

                    btn_rev = page.locator("button:has-text('Revisar'), button:has-text('Review')").first
                    if btn_rev.count() > 0 and btn_rev.is_visible():
                        btn_rev.click()
                        time.sleep(2)
                        continue

                    btn_next = page.locator("button:has-text('Avançar'), button:has-text('Next')").first
                    if btn_next.count() > 0 and btn_next.is_visible():
                        btn_next.click()
                        time.sleep(2)
                        continue

                    break

                if enviado:
                    atualizar_status(vaga_id, "CANDIDATADO", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    log_db("INFO", f"Easy Apply enviado: {titulo} | {empresa_nome}")
                else:
                    atualizar_status(vaga_id, "REVISAO_MANUAL")
                    log_db("WARN", f"Easy Apply requer revisão manual: {titulo} | {empresa_nome}")
            except Exception as e:
                atualizar_status(vaga_id, "REVISAO_MANUAL")
                log_db("ERROR", f"Erro ao aplicar em {titulo}: {e}")

        context.close()


if __name__ == "__main__":
    executar_candidaturas()
