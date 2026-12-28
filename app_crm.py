import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

from config_ia_ui import render_config_ia
from config_perfil_ui import render_config_perfil
from config_mensagens_ui import render_config_mensagens
from monitor_robos_ui import render_monitor_robos

# ================= CONFIGURAÇÃO DA PÁGINA =================
st.set_page_config(
    page_title="CRM de Vagas & Networking - LinkedIn",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

from onboarding_ui import renderizar_onboarding
if not renderizar_onboarding():
    st.stop()


DB_PATH = "crm_vagas.db"


# ================= FUNÇÕES DE BANCO DE DADOS =================
def get_conn():
    return sqlite3.connect(DB_PATH)


def carregar_dados(query: str) -> pd.DataFrame:
    with get_conn() as conn:
        try:
            return pd.read_sql_query(query, conn)
        except Exception:
            return pd.DataFrame()


def atualizar_status_vaga(vaga_id: int, novo_status: str, registrar_data_candidatura: bool = False):
    with get_conn() as conn:
        cursor = conn.cursor()
        if registrar_data_candidatura:
            cursor.execute(
                "UPDATE vagas SET status = ?, data_candidatura = ? WHERE id = ?",
                (novo_status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), vaga_id)
            )
        else:
            cursor.execute(
                "UPDATE vagas SET status = ? WHERE id = ?",
                (novo_status, vaga_id)
            )
        cursor.execute(
            "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
            (datetime.now().isoformat(), "CRM_UI", "INFO", f"Vaga ID {vaga_id} alterada para {novo_status}")
        )
        conn.commit()


def adicionar_empresa(nome: str, url: str, setor: str):
    with get_conn() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO empresas (nome, linkedin_url, setor, seguindo) VALUES (?, ?, ?, 0)",
                (nome.strip(), url.strip(), setor.strip())
            )
            cursor.execute(
                "INSERT INTO logs (timestamp, modulo, nivel, mensagem) VALUES (?, ?, ?, ?)",
                (datetime.now().isoformat(), "CRM_UI", "INFO", f"Empresa adicionada à fila: {nome}")
            )
            conn.commit()
            return True, "Empresa adicionada com sucesso!"
        except sqlite3.IntegrityError:
            return False, "Essa URL de empresa já está cadastrada no banco."


# ================= FUNÇÕES DE TELAS DE VAGAS =================
def render_vagas_externas():
    st.title("🌐 Vagas Externas (Manual)")
    st.write("Vagas que redirecionam para portais externos (Gupy, Workday, Greenhouse, site da empresa).")

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, titulo, empresa_nome, localidade, match_score, justificativa_ia, url, link_externo, descricao
            FROM vagas
            WHERE status = 'EXTERNA_PENDENTE'
            ORDER BY COALESCE(match_score, 0) DESC
            """
        ).fetchall()

    if not rows:
        st.info("Nenhuma vaga externa pendente no momento.")
        return

    for vid, titulo, empresa, local, score, just, url, link_ext, desc in rows:
        alvo = link_ext or url
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"### {titulo} — *{empresa or 'N/A'}* ({local or 'N/A'})")
                st.markdown(f"**Match IA:** `{score or 0}%` | [🔗 Abrir Vaga Externa]({alvo})")
                st.write(f"**Análise da IA:** {just or 'Sem justificativa registrada.'}")
                if desc:
                    with st.expander("Ver descrição completa da vaga"):
                        st.write(desc)
            with c2:
                st.write("")
                if st.button("✅ Marcar como Candidatado", key=f"cand_ext_{vid}", use_container_width=True, type="primary"):
                    atualizar_status_vaga(vid, "CANDIDATADO", registrar_data_candidatura=True)
                    st.toast(f"Vaga '{titulo}' marcada como candidatada!")
                    st.rerun()
                if st.button("❌ Descartar", key=f"desc_btn_ext_{vid}", use_container_width=True):
                    atualizar_status_vaga(vid, "DESCARTADA")
                    st.toast(f"Vaga '{titulo}' descartada.")
                    st.rerun()


def render_revisao_manual_vagas():
    st.title("🧐 Fila de Revisão Manual")
    st.write("Vagas em que a IA teve dúvida (`match_score` intermediário) ou que exigiram revisão no Easy Apply.")

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, titulo, empresa_nome, localidade, match_score, justificativa_ia, url, tipo_candidatura, descricao
            FROM vagas
            WHERE status = 'REVISAO_MANUAL'
            ORDER BY COALESCE(match_score, 0) DESC
            """
        ).fetchall()

    if not rows:
        st.success("🎉 Tudo limpo! Não há vagas pendentes de aprovação no momento.")
        return

    for vid, titulo, empresa, local, score, just, url, tipo, desc in rows:
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"### {titulo} — *{empresa or 'N/A'}* `[{tipo or 'N/A'}]`")
                st.markdown(f"**Match IA:** `{score or 0}%` | [Abrir vaga no LinkedIn]({url})")
                st.write(f"**Análise da IA:** {just or 'Sem justificativa registrada.'}")
                if desc:
                    with st.expander("Ver descrição completa da vaga"):
                        st.write(desc)
            with c2:
                st.write("")
                if st.button("🤖 Tentar Auto-Apply", key=f"auto_{vid}", use_container_width=True, type="primary"):
                    atualizar_status_vaga(vid, "APROVADA_AUTO")
                    st.toast(f"Vaga '{titulo}' enviada para fila de Auto-Apply!")
                    st.rerun()
                if st.button("✅ Já Me Candidatei", key=f"cand_rev_{vid}", use_container_width=True):
                    atualizar_status_vaga(vid, "CANDIDATADO", registrar_data_candidatura=True)
                    st.toast(f"Vaga '{titulo}' marcada como candidatada!")
                    st.rerun()
                if st.button("❌ Descartar", key=f"desc_rev_{vid}", use_container_width=True):
                    atualizar_status_vaga(vid, "DESCARTADA")
                    st.toast(f"Vaga '{titulo}' descartada.")
                    st.rerun()


# ================= BARRA LATERAL (MENU & KPIs) =================
st.sidebar.title("💼 CRM LinkedIn 24x7")
menu = st.sidebar.radio(
    "Navegação",
    [
        "📊 Visão Geral",
        "🧐 Revisão Manual de Vagas",
        "🌐 Vagas Externas (Manual)",
        "🏢 Empresas & Follow",
        "🤝 Recrutadores Abordados",
        "💬 Mensagens de Conexão",
        "👤 Perfil & LinkedIn",
        "🤖 Configurações de IA",
        "📡 Monitor de Robôs",
        "📜 Logs do Robô"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Dica: Clique abaixo para atualizar os dados lidos do SQLite.")
if st.sidebar.button("🔄 Atualizar Dados", use_container_width=True):
    st.rerun()


# ================= TELAS DO SISTEMA =================

# 1. VISÃO GERAL
if menu == "📊 Visão Geral":
    st.title("📊 Painel de Controle - Carreira & Networking")

    df_vagas = carregar_dados("SELECT * FROM vagas")
    df_empresas = carregar_dados("SELECT * FROM empresas")
    df_contatos = carregar_dados("SELECT * FROM contatos")

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        total_pendentes = len(df_vagas[df_vagas["status"] == "REVISAO_MANUAL"]) if not df_vagas.empty else 0
        st.metric("Aguardando Revisão", total_pendentes)
    with col2:
        total_externas = len(df_vagas[df_vagas["status"] == "EXTERNA_PENDENTE"]) if not df_vagas.empty else 0
        st.metric("Vagas Externas", total_externas)
    with col3:
        total_candidatadas = len(df_vagas[df_vagas["status"] == "CANDIDATADO"]) if not df_vagas.empty else 0
        st.metric("Candidaturas Enviadas", total_candidatadas)
    with col4:
        total_seguindo = len(df_empresas[df_empresas["seguindo"] == 1]) if not df_empresas.empty else 0
        st.metric("Empresas Seguidas", total_seguindo)
    with col5:
        total_contatos = len(df_contatos) if not df_contatos.empty else 0
        st.metric("Recrutadores Contatados", total_contatos)

    st.divider()
    st.subheader("Últimas Vagas Coletadas")
    if df_vagas.empty:
        st.info("Nenhuma vaga coletada ainda. Assim que o robô rodar, elas aparecerão aqui.")
    else:
        colunas_exibir = [c for c in ["id", "titulo", "empresa_nome", "tipo_candidatura", "match_score", "status", "data_coleta", "url"] if c in df_vagas.columns]
        st.dataframe(
            df_vagas[colunas_exibir].sort_values(by="id", ascending=False),
            use_container_width=True,
            hide_index=True
        )


# 2. REVISÃO MANUAL DE VAGAS
elif menu == "🧐 Revisão Manual de Vagas":
    try:
        render_revisao_manual_vagas()
    except Exception as e:
        if "no such table" in str(e).lower():
            st.info("Nenhuma vaga cadastrada ainda. Execute o primeiro ciclo de coleta para liberar a revis?o manual.")
        else:
            raise


# 3. VAGAS EXTERNAS (MANUAL)
elif menu == "🌐 Vagas Externas (Manual)":
    try:
        render_vagas_externas()
    except Exception as e:
        if "no such table" in str(e).lower():
            st.info("Nenhuma vaga externa cadastrada ainda. O banco de dados ser? criado no primeiro ciclo ou cadastro.")
        else:
            raise


# 4. EMPRESAS & FOLLOW
elif menu == "🏢 Empresas & Follow":
    st.title("🏢 Empresas de Tecnologia")

    with st.expander("➕ Adicionar nova empresa para o robô seguir e abordar recrutadores", expanded=True):
        with st.form("form_empresa", clear_on_submit=True):
            col1, col2, col3 = st.columns(3)
            with col1:
                emp_nome = st.text_input("Nome da Empresa", placeholder="Ex: Nubank")
            with col2:
                emp_url = st.text_input("URL do LinkedIn", placeholder="https://www.linkedin.com/company/nubank/")
            with col3:
                emp_setor = st.text_input("Setor / Foco", placeholder="Ex: Fintech / Engenharia")
            submitted = st.form_submit_button("Salvar na Fila do Robô", type="primary")
            if submitted:
                if emp_nome and emp_url:
                    ok, msg = adicionar_empresa(emp_nome, emp_url, emp_setor)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
                else:
                    st.warning("Preencha pelo menos o Nome e a URL do LinkedIn.")

    st.divider()
    df_emp = carregar_dados("SELECT id, nome, setor, seguindo, data_follow, linkedin_url FROM empresas ORDER BY id DESC")
    if df_emp.empty:
        st.info("Nenhuma empresa cadastrada ainda.")
    else:
        df_emp["Status"] = df_emp["seguindo"].map({1: "✅ Seguindo", 0: "⏳ Pendente"})
        st.dataframe(
            df_emp[["id", "nome", "setor", "Status", "data_follow", "linkedin_url"]],
            use_container_width=True,
            hide_index=True
        )


# 5. RECRUTADORES ABORDADOS
elif menu == "🤝 Recrutadores Abordados":
    st.title("🤝 Rede de Recrutadores & Gestores")
    query_contatos = """
        SELECT c.id, c.nome, c.cargo, e.nome AS empresa, c.status_conexao, c.data_contato, c.linkedin_url
        FROM contatos c
        LEFT JOIN empresas e ON c.empresa_id = e.id
        ORDER BY c.id DESC
    """
    df_cont = carregar_dados(query_contatos)
    if df_cont.empty:
        st.info("Nenhum convite de conexão registrado ainda. Execute o `network_bot.py` para começar.")
    else:
        st.dataframe(df_cont, use_container_width=True, hide_index=True)


# 6. MENSAGENS DE CONEXÃO
elif menu == "💬 Mensagens de Conexão":
    render_config_mensagens()


# 7. PERFIL & LINKEDIN
elif menu == "👤 Perfil & LinkedIn":
    render_config_perfil()


# 8. CONFIGURAÇÕES DE IA & BIBLIOTECAS
elif menu == "🤖 Configurações de IA":
    render_config_ia()


# 9. MONITOR DE ROBÔS
elif menu == "📡 Monitor de Robôs":
    render_monitor_robos()


# 10. LOGS DO ROBÔ
elif menu == "📜 Logs do Robô":
    st.title("📜 Auditoria e Logs 24x7")
    df_logs = carregar_dados("SELECT id, timestamp, modulo, nivel, mensagem FROM logs ORDER BY id DESC LIMIT 200")
    if df_logs.empty:
        st.info("Nenhum log registrado ainda.")
    else:
        nivel_filtro = st.multiselect(
            "Filtrar por nível:",
            ["INFO", "WARNING", "ERROR"],
            default=["INFO", "WARNING", "ERROR"]
        )
        df_filtrado = df_logs[df_logs["nivel"].isin(nivel_filtro)]
        st.dataframe(df_filtrado, use_container_width=True, hide_index=True)


