# -*- coding: utf-8 -*-
"""
onboarding_ui.py
Assistente interativo de configuracao inicial do CRM Vagas & Networking LinkedIn.
"""

import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

PROVEDORES_IA = {
    "Gemini (Google)": ("GEMINI_API_KEY", "gemini.txt"),
    "OpenAI (GPT)": ("OPENAI_API_KEY", "openai.txt"),
    "Anthropic (Claude)": ("ANTHROPIC_API_KEY", "anthropic.txt"),
    "Ollama (Local)": ("OLLAMA_BASE_URL", "ollama.txt"),
}

# Horarios padrao do Agendador de Tarefas do Windows (08:00 as 20:00, a cada 3h)
HORARIOS_AGENDADOS = [8, 11, 14, 17, 20]


def _ler_env() -> dict:
    dados = {}
    if ENV_FILE.exists():
        for linha in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            k, v = linha.split("=", 1)
            dados[k.strip()] = v.strip().strip('"').strip("'")
    return dados


def _salvar_env_chave(chave: str, valor: str):
    dados = _ler_env()
    dados[chave] = valor
    linhas = [f"{k}={v}" for k, v in dados.items()]
    ENV_FILE.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _checar_login_linkedin() -> bool:
    chrome_dir = BASE_DIR / "chrome_profile"
    return chrome_dir.exists() and any(chrome_dir.iterdir())


def _checar_ia_configurada() -> bool:
    dados = _ler_env()
    for chave in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        val = dados.get(chave, "")
        if val and "coloque_sua_chave" not in val.lower():
            return True
    return False


def _status_perfil() -> dict:
    dados = _ler_env()
    tem_pdf = (BASE_DIR / "curriculo.pdf").exists()
    tem_csv = (BASE_DIR / "Profile.csv").exists()
    linkedin_url = dados.get("LINKEDIN_PROFILE_URL", "").strip()
    tem_url = bool(linkedin_url and "linkedin.com/in/" in linkedin_url.lower())
    tem_consolidado = (BASE_DIR / "perfil_consolidado.txt").exists()
    return {
        "pdf": tem_pdf,
        "csv": tem_csv,
        "url": tem_url,
        "linkedin_url": linkedin_url,
        "consolidado": tem_consolidado,
        "completo": tem_pdf and tem_csv and tem_url,
    }


def _proximo_ciclo_texto() -> str:
    agora = datetime.now()
    for hora in HORARIOS_AGENDADOS:
        candidato = agora.replace(hour=hora, minute=0, second=0, microsecond=0)
        if candidato > agora:
            return f"hoje às **{hora:02d}:00**"
    amanha = agora + timedelta(days=1)
    return f"amanhã ({amanha.strftime('%d/%m')}) às **{HORARIOS_AGENDADOS[0]:02d}:00**"


def renderizar_onboarding(mostrar_mesmo_completo: bool = False) -> bool:
    env_atual = _ler_env()
    onboarding_confirmado = env_atual.get("ONBOARDING_CONCLUIDO", "0") == "1"

    if onboarding_confirmado and not mostrar_mesmo_completo:
        return True

    ok_linkedin = _checar_login_linkedin()
    ok_ia = _checar_ia_configurada()
    status_p = _status_perfil()
    ok_perfil = status_p["completo"]
    tudo_pronto = ok_linkedin and ok_ia and ok_perfil

    concluidos = sum([ok_linkedin, ok_ia, ok_perfil])
    total = 3

    st.markdown(f"### 🚀 Guia de Configuração Inicial ({concluidos}/{total} etapas concluídas)")
    st.progress(concluidos / total)

    # --- ETAPA 1: LINKEDIN ---
    with st.expander(f"{'✅' if ok_linkedin else '⬜'} 1. Login no LinkedIn", expanded=not ok_linkedin):
        st.write("Conecte sua conta do LinkedIn para permitir a busca de vagas e o networking.")
        if st.button("🔑 Abrir LinkedIn para Login", key="btn_onb_linkedin"):
            chrome_dir = BASE_DIR / "chrome_profile"
            chrome_dir.mkdir(exist_ok=True)
            try:
                subprocess.Popen(
                    [sys.executable, "-c", (
                        "from playwright.sync_api import sync_playwright; "
                        "p = sync_playwright().start(); "
                        f"ctx = p.chromium.launch_persistent_context(r'{chrome_dir}', headless=False); "
                        "page = ctx.pages[0] if ctx.pages else ctx.new_page(); "
                        "page.goto('https://www.linkedin.com/login'); "
                        "input('Faca login no LinkedIn e feche o navegador...')"
                    )],
                    cwd=str(BASE_DIR),
                )
                st.success("Navegador iniciado! Faça login/2FA e feche a janela ao terminar.")
            except Exception as e:
                st.error(f"Não foi possível abrir o navegador automaticamente: {e}")

        st.divider()
        url_input_1 = st.text_input(
            "Link do seu perfil no LinkedIn (será usado na etapa 3):",
            value=status_p["linkedin_url"],
            placeholder="https://www.linkedin.com/in/seu-usuario/",
            key="txt_onb_linkedin_url_1",
        )
        if st.button("💾 Salvar link do LinkedIn", key="btn_onb_save_url_1"):
            if "linkedin.com/in/" in url_input_1.lower():
                _salvar_env_chave("LINKEDIN_PROFILE_URL", url_input_1.strip())
                st.success("Link do perfil salvo e pronto para a etapa 3!")
                st.rerun()
            else:
                st.warning("Informe uma URL válida contendo 'linkedin.com/in/'.")

    # --- ETAPA 2: IA ---
    with st.expander(f"{'✅' if ok_ia else '⬜'} 2. Configurar Inteligência Artificial", expanded=ok_linkedin and not ok_ia):
        provedor = st.selectbox("Escolha o provedor de IA:", list(PROVEDORES_IA.keys()), key="sel_onb_ia")
        env_key, req_file = PROVEDORES_IA[provedor]
        valor_padrao = env_atual.get(env_key, "http://localhost:11434" if env_key == "OLLAMA_BASE_URL" else "")
        novo_valor = st.text_input(
            f"Informe {env_key}:",
            value=valor_padrao,
            type="default" if env_key == "OLLAMA_BASE_URL" else "password",
            key="txt_onb_ia_key",
        )

        col1, col2 = st.columns(2)
        with col1:
            if st.button("💾 Salvar chave da IA", key="btn_onb_save_ia"):
                if novo_valor.strip():
                    _salvar_env_chave(env_key, novo_valor.strip())
                    st.success(f"{env_key} salva no .env!")
                    st.rerun()
                else:
                    st.warning("Informe um valor válido antes de salvar.")
        with col2:
            if st.button(f"📦 Instalar biblioteca ({req_file})", key="btn_onb_pip_ia"):
                req_path = BASE_DIR / "requirements_ai" / req_file
                if not req_path.exists():
                    st.error(f"Arquivo não encontrado: {req_path}")
                else:
                    with st.spinner(f"Instalando dependências de {provedor}..."):
                        res = subprocess.run(
                            [sys.executable, "-m", "pip", "install", "-r", str(req_path)],
                            capture_output=True,
                            text=True,
                        )
                    if res.returncode == 0:
                        st.success(f"Dependências de {provedor} instaladas com sucesso!")
                    else:
                        st.error(f"Erro ao instalar:\n{res.stderr[:400]}")

    # --- ETAPA 3: PERFIL (3 FONTES) ---
    with st.expander(f"{'✅' if ok_perfil else '⬜'} 3. Carregar Perfil Consolidado (3 fontes)", expanded=ok_linkedin and ok_ia and not ok_perfil):
        st.write("Envie as **3 fontes** necessárias para montar o `perfil_consolidado.txt`:")

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**{'✅' if status_p['pdf'] else '⬜'} 1) Currículo em PDF (`curriculo.pdf`)**")
            arq_pdf = st.file_uploader("Enviar curriculo.pdf", type=["pdf"], key="upl_onb_pdf")
            if arq_pdf is not None and st.button("📤 Salvar curriculo.pdf", key="btn_onb_save_pdf"):
                (BASE_DIR / "curriculo.pdf").write_bytes(arq_pdf.getvalue())
                st.success("curriculo.pdf salvo!")
                st.rerun()

        with col_b:
            st.markdown(f"**{'✅' if status_p['csv'] else '⬜'} 2) Exportação LinkedIn (`Profile.csv`)**")
            arq_csv = st.file_uploader("Enviar Profile.csv", type=["csv"], key="upl_onb_csv")
            if arq_csv is not None and st.button("📤 Salvar Profile.csv", key="btn_onb_save_csv"):
                (BASE_DIR / "Profile.csv").write_bytes(arq_csv.getvalue())
                st.success("Profile.csv salvo!")
                st.rerun()

        st.markdown(f"**{'✅' if status_p['url'] else '⬜'} 3) Link do Perfil no LinkedIn**")
        url_input_3 = st.text_input(
            "URL do perfil (preenchida automaticamente se você salvou na etapa 1):",
            value=status_p["linkedin_url"],
            placeholder="https://www.linkedin.com/in/seu-usuario/",
            key="txt_onb_linkedin_url_3",
        )
        if st.button("💾 Atualizar link do LinkedIn", key="btn_onb_save_url_3"):
            if "linkedin.com/in/" in url_input_3.lower():
                _salvar_env_chave("LINKEDIN_PROFILE_URL", url_input_3.strip())
                st.success("Link do perfil salvo!")
                st.rerun()
            else:
                st.warning("Informe uma URL válida contendo 'linkedin.com/in/'.")

        if status_p["completo"]:
            st.divider()
            loader_path = BASE_DIR / "profile_loader.py"
            if loader_path.exists():
                if st.button("⚡ Gerar Perfil Consolidado Agora", key="btn_onb_gerar_perfil"):
                    with st.spinner("Gerando perfil_consolidado.txt..."):
                        res = subprocess.run(
                            [sys.executable, str(loader_path)],
                            cwd=str(BASE_DIR),
                            capture_output=True,
                            text=True,
                        )
                    if res.returncode == 0:
                        st.success("perfil_consolidado.txt gerado com sucesso!")
                        st.rerun()
                    else:
                        st.error(f"Erro ao gerar perfil:\n{res.stderr[:400]}")
            if status_p["consolidado"]:
                st.info("✅ `perfil_consolidado.txt` já está criado e pronto para uso pela IA.")

    # --- TELA FINAL: RESUMO, AGENDAMENTO E CONFIRMAÇÃO ---
    st.divider()
    st.markdown("### 📋 Status Final & Próximo Ciclo Automático")

    c1, c2, c3 = st.columns(3)
    c1.metric("1. LinkedIn", "OK ✅" if ok_linkedin else "Pendente ⬜")
    c2.metric("2. IA", "OK ✅" if ok_ia else "Pendente ⬜")
    c3.metric("3. Perfil (3 fontes)", "OK ✅" if ok_perfil else "Pendente ⬜")

    if tudo_pronto:
        st.success(
            f"Tudo pronto! O próximo ciclo automático do CRM está agendado para {_proximo_ciclo_texto()}. "
            "Na próxima vez que você abrir o portal, já verá as empresas sugeridas, vagas, status e logs em produção."
        )
        if not onboarding_confirmado:
            if st.button("✅ Confirmar sucesso e ir para o CRM em produção", type="primary", key="btn_onb_confirmar"):
                _salvar_env_chave("ONBOARDING_CONCLUIDO", "1")
                st.balloons()
                st.success("Onboarding concluído! O CRM está oficialmente em produção.")
                st.rerun()
        else:
            st.info("Onboarding já confirmado. O sistema está operando em modo produção.")
    else:
        st.warning(
            "Conclua as 3 etapas acima para liberar a confirmação final e iniciar os ciclos automáticos "
            f"(horários diários: 08:00, 11:00, 14:00, 17:00 e 20:00 — próximo: {_proximo_ciclo_texto()})."
        )


    return onboarding_confirmado

if __name__ == "__main__":
    st.set_page_config(page_title="Onboarding - CRM Vagas", layout="centered")
    st.title("CRM Vagas & Networking LinkedIn")
    renderizar_onboarding(mostrar_mesmo_completo=False)

