# -*- coding: utf-8 -*-
"""
config_ia_ui.py (v2)
Interface Streamlit para:
  - Instalar/verificar bibliotecas opcionais das IAs (openai, anthropic, google-genai) direto pela tela
  - Adicionar ou remover chaves API (Gemini, OpenAI, Anthropic, DeepSeek e Ollama local)
  - Exibir passo a passo de cadastro e obtenção da chave para cada provedor
  - Escolher entre usar somente uma IA ou múltiplas IAs com proposta de roteamento automático
"""

import importlib.util
import subprocess
import sys
import streamlit as st
from ai_router import load_config, save_config, load_env_dict, get_available_providers, ENV_PATH

PROVIDERS_INFO = {
    "gemini": {
        "nome": "Google Gemini",
        "env_key": "GEMINI_API_KEY",
        "uso_ideal": "Triagem em massa, classificação rápida e extração de dados.",
        "passos": """
1. Acesse o **Google AI Studio**: https://aistudio.google.com/
2. Faça login com sua conta Google.
3. No menu lateral, clique em **Get API key** (ou **API keys**).
4. Clique em **Create API key**, escolha um projeto (ou crie um novo) e copie a chave gerada (`AIza...`).
5. Cole a chave no campo abaixo e clique em **Salvar**.
""",
    },
    "openai": {
        "nome": "OpenAI (GPT / API)",
        "env_key": "OPENAI_API_KEY",
        "uso_ideal": "Mensagens persuasivas, respostas de formulários e fallback confiável.",
        "passos": """
1. Acesse a plataforma da OpenAI: https://platform.openai.com/
2. Crie sua conta (ou faça login) e adicione créditos em **Settings → Billing**.
3. Acesse **API keys** no menu lateral e clique em **Create new secret key**.
4. Dê um nome (ex.: `CRM-Vagas`), copie a chave (`sk-...`) imediatamente (ela não aparece de novo).
5. Cole no campo abaixo e clique em **Salvar**.
""",
    },
    "anthropic": {
        "nome": "Anthropic (Claude / API)",
        "env_key": "ANTHROPIC_API_KEY",
        "uso_ideal": "Análise crítica de aderência em vagas estratégicas e textos muito naturais.",
        "passos": """
1. Acesse o console da Anthropic: https://console.anthropic.com/
2. Crie sua conta e configure o método de pagamento/créditos em **Billing**.
3. Vá em **API Keys** e clique em **Create Key**.
4. Nomeie a chave (ex.: `CRM-Vagas`), copie (`sk-ant-...`).
5. Cole no campo abaixo e clique em **Salvar**.
""",
    },
    "deepseek": {
        "nome": "DeepSeek (compatível com OpenAI)",
        "env_key": "DEEPSEEK_API_KEY",
        "uso_ideal": "Alto volume de descrições de vagas com custo muito baixo por token.",
        "passos": """
1. Acesse a plataforma da DeepSeek: https://platform.deepseek.com/
2. Crie sua conta e faça login.
3. Acesse **API keys** no menu lateral e clique em **Create new API key**.
4. Copie a chave (`sk-...`), cole no campo abaixo e clique em **Salvar**.
*(O CRM já aponta automaticamente para a `base_url` oficial da DeepSeek.)*
""",
    },
}

PACOTES_OPCIONAIS = {
    "openai": {
        "label": "OpenAI / DeepSeek (biblioteca `openai`)",
        "modulo": "openai",
        "pip_pkg": "openai",
        "desc": "Necessária para usar **OpenAI (GPT)** e **DeepSeek**.",
    },
    "anthropic": {
        "label": "Anthropic Claude (biblioteca `anthropic`)",
        "modulo": "anthropic",
        "pip_pkg": "anthropic",
        "desc": "Necessária para usar **Anthropic (Claude)**.",
    },
    "google-genai": {
        "label": "Google Gemini (biblioteca `google-genai`)",
        "modulo": "google.genai",
        "pip_pkg": "google-genai",
        "desc": "Biblioteca oficial do **Google Gemini**.",
    },
}


def _pacote_instalado(nome_modulo: str) -> bool:
    try:
        return importlib.util.find_spec(nome_modulo) is not None
    except Exception:
        return False


def _instalar_pacotes(lista_pip: list):
    cmd = [sys.executable, "-m", "pip", "install", *lista_pip]
    return subprocess.run(cmd, capture_output=True, text=True)


def _update_env_key(key, value):
    linhas = []
    encontrado = False
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith(f"{key}="):
                if value is not None:
                    linhas.append(f"{key}={value}")
                encontrado = True
            else:
                linhas.append(line)
    if value is not None and not encontrado:
        linhas.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _propor_roteamento(disponiveis):
    """Monta uma proposta inteligente de roteamento com base apenas nas IAs cadastradas."""
    def pick(preferencia):
        for p in preferencia:
            if p in disponiveis:
                return p
        return disponiveis[0]

    return {
        "triagem": pick(["gemini", "deepseek", "ollama", "openai", "anthropic"]),
        "estrategico": pick(["anthropic", "openai", "gemini", "deepseek", "ollama"]),
        "mensagens": pick(["anthropic", "openai", "gemini", "deepseek", "ollama"]),
        "local": pick(["ollama", "gemini", "deepseek", "openai", "anthropic"]),
    }


def render_config_ia():
    st.title("🤖 Configurações de IA & Roteamento")
    st.caption("Instale requisitos opcionais, gerencie suas chaves de API e defina como o CRM deve rotear as tarefas.")

    # ================= SEÇÃO 1: BIBLIOTECAS OPCIONAIS =================
    st.markdown("### 1. Requisitos e Bibliotecas Opcionais")
    st.write("Selecione as bibliotecas das IAs que você deseja usar e clique no botão abaixo para o próprio CRM instalar:")

    cols_req = st.columns(len(PACOTES_OPCIONAIS))
    selecionados = []
    for idx, (key, info) in enumerate(PACOTES_OPCIONAIS.items()):
        instalado = _pacote_instalado(info["modulo"])
        status_txt = "✅ Instalada" if instalado else "⚪ Não instalada"
        with cols_req[idx]:
            with st.container(border=True):
                st.markdown(f"**{info['label']}**")
                st.caption(info["desc"])
                st.markdown(f"Status: **{status_txt}**")
                marcado = st.checkbox(
                    f"Instalar `{info['pip_pkg']}`",
                    value=not instalado and key in ("openai", "anthropic"),
                    key=f"chk_pkg_{key}",
                    disabled=instalado,
                )
                if marcado and not instalado:
                    selecionados.append(info["pip_pkg"])

    if selecionados:
        if st.button(f"📦 Instalar Bibliotecas Selecionadas ({', '.join(selecionados)})", type="primary"):
            with st.spinner(f"Instalando {', '.join(selecionados)} via pip..."):
                proc = _instalar_pacotes(selecionados)
            if proc.returncode == 0:
                st.success(f"Instalação concluída com sucesso: {', '.join(selecionados)}!")
                st.rerun()
            else:
                st.error("Ocorreu um erro durante a instalação.")
                with st.expander("Ver detalhes do erro"):
                    st.code(proc.stderr or proc.stdout)
    else:
        st.caption("Todas as bibliotecas selecionáveis já estão instaladas (ou nenhuma pendente foi marcada).")

    st.divider()

    # ================= SEÇÃO 2: CHAVES API =================
    env = load_env_dict()
    cfg = load_config()

    st.markdown("### 2. Provedores e Chaves de API")
    for prov_id, info in PROVIDERS_INFO.items():
        chave_atual = env.get(info["env_key"], "")
        status_badge = "✅ Configurada" if chave_atual else "⚪ Não configurada"

        with st.expander(f"{info['nome']} — {status_badge}", expanded=not bool(chave_atual) and prov_id == "gemini"):
            st.markdown(f"**Melhor uso no CRM:** {info['uso_ideal']}")
            st.markdown("**Passo a passo para criar a conta e pegar a chave:**")
            st.markdown(info["passos"])

            c1, c2, c3 = st.columns([4, 1, 1])
            nova_chave = c1.text_input(
                f"Chave {info['env_key']}",
                value=chave_atual,
                type="password",
                key=f"input_{prov_id}",
                placeholder="Cole sua API Key aqui...",
            )
            if c2.button("Salvar", key=f"save_{prov_id}", use_container_width=True):
                if nova_chave.strip():
                    _update_env_key(info["env_key"], nova_chave.strip())
                    st.success(f"Chave do {info['nome']} salva no .env!")
                    st.rerun()
                else:
                    st.warning("Informe uma chave válida antes de salvar.")
            if c3.button("Remover", key=f"del_{prov_id}", use_container_width=True, disabled=not bool(chave_atual)):
                _update_env_key(info["env_key"], None)
                st.info(f"Chave do {info['nome']} removida.")
                st.rerun()

    # Ollama Local
    ollama_ativo = bool(cfg.get("ollama_enabled"))
    with st.expander(f"Ollama (Modelos Locais: Llama / Qwen / Gemma) — {'✅ Ativo' if ollama_ativo else '⚪ Inativo'}"):
        st.markdown("**Melhor uso no CRM:** tarefas locais repetitivas com custo zero e privacidade total.")
        st.markdown(
            """
**Passo a passo para instalar e rodar localmente:**
1. Baixe e instale o **Ollama** em: https://ollama.com/download
2. No Prompt de Comando, baixe um modelo (ex.: `ollama pull llama3` ou `ollama pull qwen2.5` ou `ollama pull gemma2`).
3. Deixe o serviço rodando (`http://localhost:11434`).
4. Marque a opção abaixo, informe o nome do modelo e clique em **Salvar Ollama**.
"""
        )
        o_enabled = st.checkbox("Ativar Ollama local", value=ollama_ativo)
        o_url = st.text_input("URL do Ollama", value=cfg.get("ollama_url", "http://localhost:11434"))
        o_model = st.text_input("Modelo local", value=cfg.get("ollama_model", "llama3"))
        if st.button("Salvar Ollama"):
            cfg["ollama_enabled"] = o_enabled
            cfg["ollama_url"] = o_url.strip()
            cfg["ollama_model"] = o_model.strip()
            save_config(cfg)
            st.success("Configuração do Ollama salva!")
            st.rerun()

    # ================= SEÇÃO 3: MODO DE USO E ROTEAMENTO =================
    st.divider()
    st.markdown("### 3. Modo de Uso e Roteamento Inteligente")
    disponiveis = get_available_providers()

    if not disponiveis:
        st.warning("Adicione pelo menos uma chave de API acima para escolher o modo de operação.")
        return

    st.info(f"IAs disponíveis atualmente: **{', '.join(d.upper() for d in disponiveis)}**")

    opcoes_modo = ["Usar somente uma IA"]
    if len(disponiveis) >= 2:
        opcoes_modo.append("Usar múltiplas IAs (Roteamento + Fallback)")

    idx_atual = 1 if (cfg.get("ia_mode") == "multi" and len(disponiveis) >= 2) else 0
    escolha_modo = st.radio("Como o CRM deve utilizar as IAs?", opcoes_modo, index=idx_atual)

    if escolha_modo == "Usar somente uma IA":
        primary = st.selectbox(
            "IA principal",
            options=disponiveis,
            index=disponiveis.index(cfg["ia_primary"]) if cfg.get("ia_primary") in disponiveis else 0,
        )
        if st.button("Salvar modo único", type="primary"):
            cfg["ia_mode"] = "single"
            cfg["ia_primary"] = primary
            save_config(cfg)
            st.success(f"CRM configurado para usar somente **{primary.upper()}**.")
    else:
        proposta = _propor_roteamento(disponiveis)
        st.markdown("**Proposta automática de roteamento com base nas suas IAs cadastradas:**")
        st.table([
            {"Tarefa": "Triagem em massa (vagas novas)", "Sugestão": proposta["triagem"].upper()},
            {"Tarefa": "Análise estratégica (match profundo)", "Sugestão": proposta["estrategico"].upper()},
            {"Tarefa": "Mensagens de conexão / follow-up", "Sugestão": proposta["mensagens"].upper()},
            {"Tarefa": "Classificações simples / locais", "Sugestão": proposta["local"].upper()},
        ])

        routing_atual = cfg.get("ia_routing", proposta)
        c1, c2 = st.columns(2)
        r_tri = c1.selectbox("Triagem em massa", disponiveis, index=disponiveis.index(routing_atual.get("triagem", proposta["triagem"])) if routing_atual.get("triagem") in disponiveis else 0)
        r_est = c2.selectbox("Análise estratégica", disponiveis, index=disponiveis.index(routing_atual.get("estrategico", proposta["estrategico"])) if routing_atual.get("estrategico") in disponiveis else 0)
        r_msg = c1.selectbox("Mensagens de conexão / follow-up", disponiveis, index=disponiveis.index(routing_atual.get("mensagens", proposta["mensagens"])) if routing_atual.get("mensagens") in disponiveis else 0)
        r_loc = c2.selectbox("Classificações simples / locais", disponiveis, index=disponiveis.index(routing_atual.get("local", proposta["local"])) if routing_atual.get("local") in disponiveis else 0)

        usar_fallback = st.checkbox(
            "Ativar fallback automático (se a IA principal falhar ou atingir cota, tenta a próxima disponível)",
            value=cfg.get("ia_fallback", True),
        )

        if st.button("Salvar roteamento multi-IA", type="primary"):
            cfg["ia_mode"] = "multi"
            cfg["ia_routing"] = {
                "triagem": r_tri,
                "estrategico": r_est,
                "mensagens": r_msg,
                "local": r_loc,
            }
            cfg["ia_fallback"] = usar_fallback
            save_config(cfg)
            st.success("Roteamento multi-IA salvo com sucesso!")
