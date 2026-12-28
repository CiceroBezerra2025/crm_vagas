import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config_crm.json"
CURRICULO_PATH = BASE_DIR / "curriculo.pdf"
CSV_PATH = BASE_DIR / "Profile.csv"
CONSOLIDADO_PATH = BASE_DIR / "perfil_consolidado.txt"
LOADER_PATH = BASE_DIR / "profile_loader.py"
LINKEDIN_DEFAULT = "https://www.linkedin.com/in/cicero-da-silva-bezerra/"


def _carregar_config():
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _salvar_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def _atualizar_url_no_loader(nova_url: str):
    if not LOADER_PATH.exists():
        return
    texto = LOADER_PATH.read_text(encoding="utf-8")
    padrao = r"""MEU_LINKEDIN_URL\s*=\s*["'][^"']+["']"""
    novo_texto, qtd = re.subn(
        padrao,
        f'MEU_LINKEDIN_URL = "{nova_url}"',
        texto,
        count=1,
    )
    if qtd > 0:
        LOADER_PATH.write_text(novo_texto, encoding="utf-8")


def _info_arquivo(caminho: Path):
    if not caminho.exists():
        return None
    stat = caminho.stat()
    dt = datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M")
    kb = stat.st_size / 1024
    return {"tamanho_kb": f"{kb:.1f} KB", "modificado_em": dt}


def render_config_perfil_ui():
    st.subheader("Perfil & LinkedIn (3 Fontes Consolidadas)")
    cfg = _carregar_config()

    st.caption(
        "As 3 fontes abaixo são consolidadas pelo `profile_loader.py` no arquivo "
        "`perfil_consolidado.txt`, usado pela IA para dar match em vagas e networking."
    )

    col1, col2 = st.columns(2)

    # --- Fonte 1: Currículo PDF ---
    with col1:
        st.markdown("#### 1. Currículo (PDF)")
        info_pdf = _info_arquivo(CURRICULO_PATH)
        if info_pdf:
            st.success(
                f"Detectado: **curriculo.pdf** ({info_pdf['tamanho_kb']}) | "
                f"Atualizado em: {info_pdf['modificado_em']}"
            )
        else:
            st.warning("Arquivo **curriculo.pdf** não encontrado na pasta.")

        up_pdf = st.file_uploader(
            "Substituir curriculo.pdf", type=["pdf"], key="upload_curriculo_pdf"
        )
        if up_pdf is not None:
            CURRICULO_PATH.write_bytes(up_pdf.getbuffer())
            st.success("curriculo.pdf atualizado! Clique em 'Gerar / Atualizar Perfil Consolidado'.")

    # --- Fonte 2: Exportação LinkedIn (Profile.csv) ---
    with col2:
        st.markdown("#### 2. Exportação LinkedIn (Profile.csv)")
        info_csv = _info_arquivo(CSV_PATH)
        if info_csv:
            st.success(
                f"Detectado: **Profile.csv** ({info_csv['tamanho_kb']}) | "
                f"Atualizado em: {info_csv['modificado_em']}"
            )
        else:
            st.warning("Arquivo **Profile.csv** não encontrado na pasta.")

        up_csv = st.file_uploader(
            "Substituir Profile.csv", type=["csv"], key="upload_profile_csv"
        )
        if up_csv is not None:
            CSV_PATH.write_bytes(up_csv.getbuffer())
            st.success("Profile.csv atualizado! Clique em 'Gerar / Atualizar Perfil Consolidado'.")

        with st.expander("Como exportar o Profile.csv do LinkedIn?"):
            st.markdown("1. No LinkedIn, vá em **Eu > Configurações e privacidade**.")
            st.markdown("2. Acesse **Privacidade de dados > Obter uma cópia dos seus dados**.")
            st.markdown("3. Marque **Perfil** e baixe o `Profile.csv`.")

    st.markdown("---")

    # --- Fonte 3: URL do Perfil do LinkedIn ---
    st.markdown("#### 3. URL do Perfil do LinkedIn")
    url_atual = cfg.get("meu_linkedin_url") or LINKEDIN_DEFAULT
    nova_url = st.text_input(
        "MEU_LINKEDIN_URL",
        value=url_atual,
        help="URL pública do seu perfil usada para coletar experiências, certificações e competências.",
    )
    if st.button("Salvar URL do LinkedIn"):
        nova_url_limpa = nova_url.strip()
        cfg["meu_linkedin_url"] = nova_url_limpa
        _salvar_config(cfg)
        _atualizar_url_no_loader(nova_url_limpa)
        st.success("URL salva no `config_crm.json` e atualizada no `profile_loader.py`!")

    st.markdown("---")

    # --- Consolidação e Visualização ---
    st.markdown("#### Perfil Consolidado (`perfil_consolidado.txt`)")
    info_cons = _info_arquivo(CONSOLIDADO_PATH)
    if info_cons:
        st.info(f"Última geração: **{info_cons['modificado_em']}** ({info_cons['tamanho_kb']})")
    else:
        st.warning("`perfil_consolidado.txt` ainda não foi gerado.")

    if st.button("Gerar / Atualizar Perfil Consolidado", type="primary"):
        if not LOADER_PATH.exists():
            st.error("Arquivo `profile_loader.py` não encontrado na pasta.")
        else:
            with st.spinner("Executando profile_loader.py..."):
                res = subprocess.run(
                    [sys.executable, str(LOADER_PATH)],
                    cwd=str(BASE_DIR),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            if res.returncode == 0:
                st.success("Perfil consolidado atualizado com sucesso!")
                if res.stdout:
                    with st.expander("Ver log da execução"):
                        st.code(res.stdout)
            else:
                st.error(f"Erro ao executar profile_loader.py (código {res.returncode}).")
                st.code(res.stderr or res.stdout)

    if CONSOLIDADO_PATH.exists():
        with st.expander("Visualizar conteúdo atual de perfil_consolidado.txt", expanded=False):
            texto_cons = CONSOLIDADO_PATH.read_text(encoding="utf-8", errors="replace")
            st.text_area("Conteúdo", value=texto_cons, height=350, disabled=True)


# Compatibilidade com app_crm.py
render = render_config_perfil_ui
render_perfil_ui = render_config_perfil_ui
render_config_perfil = render_config_perfil_ui

if __name__ == "__main__":
    render_config_perfil_ui()
