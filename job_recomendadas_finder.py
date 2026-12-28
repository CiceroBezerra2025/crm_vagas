# -*- coding: utf-8 -*-
"""
job_recomendadas_finder.py (v3)
Acessa a página principal de Vagas (/jobs/) e as coleções recomendadas do LinkedIn
(preferências, perfil, mais vagas), captura links tanto em /jobs/view/ID quanto em
currentJobId=ID e extrai o título exato da vaga usando múltiplos seletores + fallback
pelo <title> da página (ex.: "Engenheiro de Software | Empresa | LinkedIn").
"""

import os
import random
import re
import sqlite3
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

DB_PATH = "crm_vagas.db"
CHROME_PROFILE = os.path.abspath("chrome_profile")
MAX_VAGAS_POR_CICLO = 12


def log_db(nivel, mensagem):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "job_recomendadas_finder", nivel, mensagem),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass
    print(f"[{nivel}] {mensagem}")


def vaga_ja_existe(url):
    conn = sqlite3.connect(DB_PATH)
    existe = conn.execute("SELECT 1 FROM vagas WHERE url = ?", (url,)).fetchone() is not None
    conn.close()
    return existe


def salvar_vaga(titulo, empresa_nome, localidade, url, descricao, tipo_candidatura, link_externo=""):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        INSERT OR IGNORE INTO vagas
        (titulo, empresa_nome, localidade, url, descricao, status, data_coleta, tipo_candidatura, link_externo)
        VALUES (?, ?, ?, ?, ?, 'NOVA', ?, ?, ?)
        """,
        (
            titulo,
            empresa_nome,
            localidade,
            url,
            descricao,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            tipo_candidatura,
            link_externo,
        ),
    )
    conn.commit()
    conn.close()


def extrair_titulo_vaga(page):
    """Tenta múltiplos seletores do LinkedIn (layout antigo e novo) + fallback via page.title()."""
    seletores = [
        "h1.t-24",
        "h1.job-details-jobs-unified-top-card__job-title",
        "div.job-details-jobs-unified-top-card__job-title h1",
        "div.job-details-jobs-unified-top-card__job-title",
        "h1.topcard__title",
        "h1.top-card-layout__title",
        "h1",
        "h2.t-24",
        "div[class*='job-title']",
    ]
    for sel in seletores:
        try:
            el = page.locator(sel).first
            if el.count() > 0:
                txt = el.inner_text().strip()
                if txt and len(txt) > 2:
                    return txt[:150]
        except Exception:
            continue

    # Fallback confiável: o <title> da aba no LinkedIn costuma vir como "Cargo | Empresa | LinkedIn"
    try:
        page_title = (page.title() or "").strip()
        if page_title:
            # Remove sufixo "| LinkedIn" e pega a primeira parte (o cargo)
            partes = [p.strip() for p in page_title.split("|") if p.strip()]
            if partes:
                candidato = re.sub(r"^\(\d+\)\s*", "", partes[0]).strip()
                if candidato and candidato.lower() != "linkedin":
                    return candidato[:150]
    except Exception:
        pass

    return "Vaga recomendada"


def coletar_links_recomendados(page):
    urls = set()
    paginas_alvo = [
        "https://www.linkedin.com/jobs/",
        "https://www.linkedin.com/jobs/collections/recommended/",
        "https://www.linkedin.com/jobs/collections/top-picks/",
    ]

    for alvo in paginas_alvo:
        try:
            page.goto(alvo, wait_until="domcontentloaded", timeout=30000)
            time.sleep(random.uniform(4, 6))
            print(f"[DEBUG] Visitando: {page.url}")

            for _ in range(4):
                page.mouse.wheel(0, 800)
                time.sleep(1.5)

            links = page.locator("a[href*='/jobs/']")
            qtd = links.count()
            print(f"[DEBUG] Links '/jobs/' encontrados em {alvo}: {qtd}")

            for i in range(qtd):
                try:
                    href = links.nth(i).get_attribute("href") or ""
                    m = re.search(r"/jobs/view/(\d+)", href) or re.search(r"currentJobId=(\d+)", href)
                    if m:
                        url_limpa = f"https://www.linkedin.com/jobs/view/{m.group(1)}/"
                        if not vaga_ja_existe(url_limpa):
                            urls.add(url_limpa)
                except Exception:
                    continue
        except Exception as e:
            print(f"[DEBUG] Erro ao abrir {alvo}: {e}")

    return list(urls)[:MAX_VAGAS_POR_CICLO]


def extrair_e_salvar_vaga(page, url):
    if vaga_ja_existe(url):
        return False

    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    time.sleep(random.uniform(3, 5))

    titulo = extrair_titulo_vaga(page)

    e_el = page.locator("a[href*='/company/'], div[class*='company-name']").first
    empresa_nome = e_el.inner_text().strip()[:120] if e_el.count() > 0 else "Empresa não informada"

    l_el = page.locator("span[class*='bullet'], div[class*='primary-description-container']").first
    localidade = l_el.inner_text().strip()[:120] if l_el.count() > 0 else "Brasil"

    d_el = page.locator("#job-details, div[class*='description'], main").first
    descricao = d_el.inner_text().strip()[:4000] if d_el.count() > 0 else ""

    btn_apply = page.locator(
        "button:has-text('Candidatura'), button:has-text('Candidatar'), "
        "a:has-text('Candidatar'), button:has-text('Easy Apply')"
    ).first
    texto_btn = btn_apply.inner_text().strip().lower() if btn_apply.count() > 0 else ""

    if "simplificada" in texto_btn or "easy apply" in texto_btn:
        tipo, link_externo = "EASY_APPLY", ""
    else:
        tipo, link_externo = "EXTERNA", url

    salvar_vaga(titulo, empresa_nome, localidade, url, descricao, tipo, link_externo)
    log_db("INFO", f"Nova vaga recomendada [{tipo}]: {titulo} | {empresa_nome}")
    return True


def buscar_vagas_recomendadas():
    novas = 0
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            CHROME_PROFILE, headless=False, viewport={"width": 1280, "height": 800}
        )
        page = context.pages[0] if context.pages else context.new_page()

        try:
            log_db("INFO", "Buscando vagas recomendadas (preferências, perfil e mais vagas)...")
            urls = coletar_links_recomendados(page)
            log_db("INFO", f"Links novos encontrados: {len(urls)}")

            for url in urls:
                try:
                    if extrair_e_salvar_vaga(page, url):
                        novas += 1
                    time.sleep(random.uniform(2, 4))
                except Exception as e_vaga:
                    log_db("WARNING", f"Erro ao extrair {url}: {e_vaga}")
        except Exception as e:
            log_db("ERROR", f"Erro geral em job_recomendadas_finder: {e}")
        finally:
            context.close()

    log_db("INFO", f"Total de novas vagas recomendadas salvas: {novas}")


if __name__ == "__main__":
    buscar_vagas_recomendadas()
