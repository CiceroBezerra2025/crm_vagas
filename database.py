import sqlite3

def init_db():
    conn = sqlite3.connect("crm_vagas.db")
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS empresas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        linkedin_url TEXT UNIQUE NOT NULL,
        setor TEXT,
        seguindo INTEGER DEFAULT 0,
        data_follow TEXT
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS vagas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        empresa_id INTEGER,
        titulo TEXT NOT NULL,
        url TEXT UNIQUE NOT NULL,
        descricao TEXT,
        match_score INTEGER,
        justificativa_ia TEXT,
        status TEXT DEFAULT 'NOVA',
        data_coleta TEXT,
        data_candidatura TEXT,
        FOREIGN KEY(empresa_id) REFERENCES empresas(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS contatos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        empresa_id INTEGER,
        vaga_id INTEGER,
        nome TEXT,
        cargo TEXT,
        linkedin_url TEXT UNIQUE NOT NULL,
        status_conexao TEXT DEFAULT 'PENDENTE',
        data_contato TEXT,
        FOREIGN KEY(empresa_id) REFERENCES empresas(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        modulo TEXT,
        nivel TEXT,
        mensagem TEXT
    )''')
    conn.commit()
    conn.close()
    print("Banco de dados crm_vagas.db inicializado com sucesso!")

if __name__ == "__main__":
    init_db()
