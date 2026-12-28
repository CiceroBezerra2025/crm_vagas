import csv, io, re, sqlite3
from datetime import datetime
from urllib.parse import urlparse, urlunparse

STATUS_AVANCADOS = {"MENSAGEM_POS_ACEITE_ENVIADA", "MENSAGEM_ENVIADA"}
STATUS_BLOQUEIO_CONVITE = STATUS_AVANCADOS | {"ACEITO", "CONVITE_ENVIADO_SEM_NOTA", "AGUARDANDO_ACEITE"}

def normalizar_url_linkedin(url):
    if not url:
        return None
    u = str(url).strip()
    if not u or u.startswith("sem_url_"):
        return None
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    parsed = urlparse(u.lower())
    path = re.sub(r"/+$", "", parsed.path)
    if "/in/" not in path:
        return None
    return urlunparse(("https", "www.linkedin.com", path, "", "", ""))

def _ler_csv_linkedin(conteudo_bytes):
    texto = conteudo_bytes.decode("utf-8-sig", errors="replace")
    linhas = texto.splitlines()
    idx_header = 0
    for i, linha in enumerate(linhas):
        if "First Name" in linha and ("URL" in linha or "Connected On" in linha):
            idx_header = i
            break
    return list(csv.DictReader(io.StringIO("\n".join(linhas[idx_header:]))))

def _montar_cargo(cargo_csv, empresa_csv):
    cargo = (cargo_csv or "").strip()
    empresa = (empresa_csv or "").strip()
    if cargo and empresa:
        return f"{cargo} @ {empresa}"
    return cargo or empresa or None

def importar_conexoes_csv(db_path, conteudo_bytes):
    linhas = _ler_csv_linkedin(conteudo_bytes)
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    resumo = {"lidos": len(linhas), "sem_url": 0, "novos_externos": 0, "promovidos_aceito": 0, "ja_sincronizados": 0}
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT id, linkedin_url, status_conexao, cargo FROM contatos")
    mapa = {}
    for cid, url, status, cargo_atual in cur.fetchall():
        norm = normalizar_url_linkedin(url)
        if norm:
            mapa[norm] = (cid, status, cargo_atual)
    for row in linhas:
        nome = f"{(row.get('First Name') or '').strip()} {(row.get('Last Name') or '').strip()}".strip() or "Perfil LinkedIn"
        url_norm = normalizar_url_linkedin(row.get("URL") or row.get("Profile URL"))
        cargo_fmt = _montar_cargo(row.get("Position"), row.get("Company"))
        conectado_em = (row.get("Connected On") or "").strip() or None
        if not url_norm:
            resumo["sem_url"] += 1
            continue
        if url_norm in mapa:
            cid, status_atual, cargo_atual = mapa[url_norm]
            status_norm = (status_atual or "").upper()
            novo_cargo = cargo_atual or cargo_fmt
            if status_norm in STATUS_AVANCADOS:
                cur.execute("UPDATE contatos SET validado_em = ?, cargo = COALESCE(cargo, ?), data_conexao_linkedin = COALESCE(data_conexao_linkedin, ?) WHERE id = ?", (agora, novo_cargo, conectado_em, cid))
                resumo["ja_sincronizados"] += 1
            elif status_norm != "ACEITO":
                cur.execute("UPDATE contatos SET status_conexao = 'ACEITO', validado_em = ?, cargo = COALESCE(cargo, ?), data_conexao_linkedin = COALESCE(data_conexao_linkedin, ?) WHERE id = ?", (agora, novo_cargo, conectado_em, cid))
                resumo["promovidos_aceito"] += 1
            else:
                cur.execute("UPDATE contatos SET validado_em = ?, data_conexao_linkedin = COALESCE(data_conexao_linkedin, ?) WHERE id = ?", (agora, conectado_em, cid))
                resumo["ja_sincronizados"] += 1
        else:
            cur.execute("INSERT INTO contatos (empresa_id, vaga_id, nome, cargo, linkedin_url, status_conexao, data_contato, origem, validado_em, data_conexao_linkedin) VALUES (NULL, NULL, ?, ?, ?, 'ACEITO', ?, 'LINKEDIN_EXTERNO', ?, ?)", (nome, cargo_fmt, url_norm, agora, agora, conectado_em))
            mapa[url_norm] = (cur.lastrowid, "ACEITO", cargo_fmt)
            resumo["novos_externos"] += 1
    conn.commit()
    conn.close()
    return resumo

def contato_ja_abordado_ou_conectado(db_path, url):
    norm = normalizar_url_linkedin(url)
    if not norm:
        return False
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT linkedin_url, status_conexao FROM contatos WHERE linkedin_url IS NOT NULL")
    for db_url, status in cur.fetchall():
        if normalizar_url_linkedin(db_url) == norm and (status or "").upper() in STATUS_BLOQUEIO_CONVITE:
            conn.close()
            return True
    conn.close()
    return False
