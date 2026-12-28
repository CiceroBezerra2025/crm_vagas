# -*- coding: utf-8 -*-
import os, random, re, sqlite3, time, urllib.parse
from datetime import datetime
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
DB_PATH = 'crm_vagas.db'
CHROME_PROFILE = os.path.abspath('chrome_profile')
MAX_VAGAS_POR_TERMO = 8

def log_db(nivel, mensagem):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute('INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)', (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'job_finder', nivel, mensagem))
        conn.commit()
        conn.close()
    except Exception:
        pass
    print(f'[{nivel}] {mensagem}')

def carregar_preferencias_salvas():
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute('SELECT cargos, localidades, tipos_trabalho, hash_preferencias FROM preferencias_vagas WHERE id = 1').fetchone()
    conn.close()
    if row:
        return {'cargos': row[0] or '', 'localidades': row[1] or '', 'tipos_trabalho': row[2] or '', 'hash': row[3] or ''}
    return {'cargos': 'Gerente de Operações de TI; Coordenador de Operações de TI; Gerente de Sustentação de Sistemas; Gerente de Infraestrutura de TI; Coordenador de Infraestrutura de TI', 'localidades': 'Sorocaba, São Paulo, Brasil; São Paulo, São Paulo, Brasil; Barueri, São Paulo, Brasil', 'tipos_trabalho': 'Presencial; Híbrido; Remoto', 'hash': ''}

def montar_filtro_wt(tipos_str):
    mapa = {'Presencial': '1', 'Remoto': '2', 'Híbrido': '3'}
    return ','.join([cod for nome, cod in mapa.items() if nome.lower() in tipos_str.lower()])

def vaga_ja_existe(url):
    conn = sqlite3.connect(DB_PATH)
    existe = conn.execute('SELECT 1 FROM vagas WHERE url = ?', (url,)).fetchone() is not None
    conn.close()
    return existe

def salvar_vaga(titulo, empresa_nome, localidade, url, descricao, tipo_candidatura, link_externo=''):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR IGNORE INTO vagas (titulo, empresa_nome, localidade, url, descricao, status, data_coleta, tipo_candidatura, link_externo) VALUES (?, ?, ?, ?, ?, 'NOVA', ?, ?, ?)", (titulo, empresa_nome, localidade, url, descricao, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), tipo_candidatura, link_externo))
    conn.commit()
    conn.close()

def extrair_vaga_aberta(page, loc, cargo_fallback):
    url_limpa = ''
    links = page.locator("a[href*='/jobs/view/']")
    if links.count() > 0:
        href = links.first.get_attribute('href') or ''
        if href:
            url_limpa = href.split('?')[0]
            if not url_limpa.startswith('http'):
                url_limpa = 'https://www.linkedin.com' + url_limpa
    if not url_limpa:
        m = re.search(r'currentJobId=(\d+)', page.url)
        if m:
            url_limpa = f'https://www.linkedin.com/jobs/view/{m.group(1)}/'
    if not url_limpa or vaga_ja_existe(url_limpa):
        return False
    t_el = page.locator("h1, h2.t-24, div[class*='job-title']").first
    titulo = t_el.inner_text().strip()[:150] if t_el.count() > 0 else cargo_fallback
    e_el = page.locator("a[href*='/company/'], div[class*='company-name']").first
    empresa_nome = e_el.inner_text().strip()[:120] if e_el.count() > 0 else 'Empresa não informada'
    d_el = page.locator("#job-details, div[class*='description'], main").first
    descricao = d_el.inner_text().strip()[:4000] if d_el.count() > 0 else ''
    btn_apply = page.locator("button:has-text('Candidatura'), button:has-text('Candidatar'), a:has-text('Candidatar'), button:has-text('Easy Apply')").first
    texto_btn = btn_apply.inner_text().strip().lower() if btn_apply.count() > 0 else ''
    if 'simplificada' in texto_btn or 'easy apply' in texto_btn:
        tipo, link_externo = 'EASY_APPLY', ''
    else:
        tipo, link_externo = 'EXTERNA', url_limpa
    salvar_vaga(titulo, empresa_nome, loc, url_limpa, descricao, tipo, link_externo)
    log_db('INFO', f'Nova vaga [{tipo}]: {titulo} | {empresa_nome}')
    return True

def buscar_vagas():
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(CHROME_PROFILE, headless=False, viewport={'width': 1280, 'height': 800})
        page = context.pages[0] if context.pages else context.new_page()
        prefs = carregar_preferencias_salvas()
        cargos = [c.strip() for c in prefs['cargos'].split(';') if c.strip()]
        localidades = [l.strip() for l in prefs['localidades'].split(';') if l.strip()] or ['São Paulo, Brasil']
        wt = montar_filtro_wt(prefs['tipos_trabalho'])
        novas_total = 0
        for cargo in cargos:
            for loc in localidades:
                params = {'keywords': cargo, 'location': loc, 'sortBy': 'DD'}
                if wt:
                    params['f_WT'] = wt
                search_url = 'https://www.linkedin.com/jobs/search/?' + urllib.parse.urlencode(params)
                log_db('INFO', f'Buscando: {cargo} em {loc}')
                try:
                    page.goto(search_url, wait_until='domcontentloaded', timeout=30000)
                    time.sleep(random.uniform(5, 7))
                    if extrair_vaga_aberta(page, loc, cargo):
                        novas_total += 1
                    for _ in range(3):
                        page.mouse.move(300, 500)
                        page.mouse.wheel(0, 600)
                        time.sleep(1.5)
                    cards = page.locator("div.job-card-container, li.jobs-search-results__list-item, div[data-view-name='job-card'], div[role='button'][tabindex='0']")
                    for i in range(min(cards.count(), MAX_VAGAS_POR_TERMO)):
                        try:
                            cards.nth(i).click(timeout=5000)
                            time.sleep(random.uniform(2, 3.5))
                            if extrair_vaga_aberta(page, loc, cargo):
                                novas_total += 1
                        except Exception:
                            pass
                except Exception as e_busca:
                    log_db('ERROR', f'Erro na busca: {e_busca}')
        context.close()
        log_db('INFO', f'Total de novas vagas salvas: {novas_total}')

if __name__ == '__main__':
    buscar_vagas()
