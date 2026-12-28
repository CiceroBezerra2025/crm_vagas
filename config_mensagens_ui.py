# -*- coding: utf-8 -*-
"""
config_mensagens_ui.py (v2)
Interface Streamlit para visualizar, editar manualmente ou gerar com IA
as mensagens usadas nas conexões com recrutadores e perfis compatíveis,
e no follow-up pós-aceite (recrutadores e pares/gestores).
Inclui:
  - Textos padrão exatamente iguais aos originais de network_bot.py e followup_bot.py
  - Visualização e edição do prompt enviado para a IA em cada seção
"""

import streamlit as st
from ai_router import load_config, save_config, generate_text

LIMITE_NOTA_CONEXAO = 200
LIMITE_MENSAGEM_COMPATIVEL = 200
LIMITE_FOLLOWUP = 1000

# Textos originais de network_bot.py
MSG_RECRUTADOR_PADRAO = (
    "Olá, {primeiro_nome}! Acompanho a {empresa} e gostaria de me conectar. "
    "+20 anos liderando Operações de TI, Cloud e Sustentação 24x7. Será um prazer ampliar a rede!"
)
MSG_COMPATIVEL_PADRAO = (
    "Olá, {primeiro_nome}! Atuo com liderança de Infraestrutura, Cloud e Sustentação 24x7 "
    "com foco em observabilidade e IA. Ótimo nos conectarmos para trocar experiências!"
)

# Textos originais de followup_bot.py
MSG_FOLLOWUP_RECRUTADOR_PADRAO = (
    "Olá, {primeiro_nome}! Muito obrigado por aceitar a conexão.\n\n"
    "Acompanho o trabalho da {empresa} e achei importante estarmos conectados por aqui. "
    "Atuo há +20 anos liderando Operações de TI, Cloud, Data Center e Sustentação em missão crítica "
    "(Meios de Pagamento e Tech), com foco em governança, observabilidade e automação com IA.\n\n"
    "Fico à disposição caso surjam oportunidades de liderança ou projetos aderentes ao meu perfil. "
    "Será um prazer manter contato!"
)
MSG_FOLLOWUP_COMPATIVEL_PADRAO = (
    "Olá, {primeiro_nome}! Muito obrigado por aceitar o convite.\n\n"
    "Trabalho com liderança de Infraestrutura, Cloud Operations, Data Center e Sustentação 24x7, "
    "unindo governança, observabilidade e automação com IA. "
    "Acompanho a atuação da {empresa} e seria ótimo trocarmos experiências sobre tecnologia "
    "e desafios da área por aqui. Um abraço!"
)

# Prompts padrão editáveis pelo usuário
PROMPT_RECRUTADOR_PADRAO = (
    "Escreva uma nota curta e profissional de conexão no LinkedIn em português para um recrutador de TI. "
    "Mantenha obrigatoriamente os placeholders {primeiro_nome} e {empresa}. "
    "Tom cordial e direto, sem parecer spam. Limite estrito de {limite} caracteres. "
    "Perfil do candidato: {resumo}. Retorne apenas o texto da mensagem, sem aspas."
)
PROMPT_COMPATIVEL_PADRAO = (
    "Escreva uma nota curta e natural de conexão no LinkedIn em português para um profissional de área compatível "
    "(networking entre pares/gestores). Mantenha obrigatoriamente o placeholder {primeiro_nome}. "
    "Limite estrito de {limite} caracteres. "
    "Perfil do candidato: {resumo}. Retorne apenas o texto da mensagem, sem aspas."
)
PROMPT_FOLLOWUP_RECRUTADOR_PADRAO = (
    "Escreva uma mensagem profissional de agradecimento/follow-up no LinkedIn em português para um recrutador "
    "que acabou de aceitar a conexão. Mantenha obrigatoriamente os placeholders {primeiro_nome} e {empresa}. "
    "Destaque experiência em liderança de TI, Cloud, Data Center e Sustentação. Limite estrito de {limite} caracteres. "
    "Perfil do candidato: {resumo}. Retorne apenas o texto da mensagem, sem aspas."
)
PROMPT_FOLLOWUP_COMPATIVEL_PADRAO = (
    "Escreva uma mensagem profissional de agradecimento/follow-up no LinkedIn em português para um par ou gestor "
    "que acabou de aceitar a conexão. Mantenha obrigatoriamente os placeholders {primeiro_nome} e {empresa}. "
    "Foque em troca de experiências sobre tecnologia e liderança. Limite estrito de {limite} caracteres. "
    "Perfil do candidato: {resumo}. Retorne apenas o texto da mensagem, sem aspas."
)


def _montar_prompt(template, limite, resumo):
    resumo_uso = resumo or "+20 anos liderando Operações de TI, Cloud, Data Center e Sustentação 24x7."
    return (
        template
        .replace("{limite}", str(limite))
        .replace("{resumo}", resumo_uso)
    )


def render_config_mensagens():
    st.title("💬 Mensagens de Conexão & Follow-up")
    st.caption(
        "Edite manualmente os textos usados pelos robôs (`network_bot.py` e `followup_bot.py`), "
        "visualize/edite o prompt da IA e gere novas versões personalizadas."
    )

    cfg = load_config()
    msgs = cfg.get("mensagens_crm", {})
    prompts = cfg.get("prompts_ia_crm", {})
    resumo = cfg.get("resumo_perfil", "").strip()

    if not resumo:
        st.info("Dica: preencha o 'Resumo curto do seu perfil' na aba **Perfil & LinkedIn** para enriquecer ainda mais o texto gerado pela IA.")

    # ================= 1. NOTA DE CONEXÃO — RECRUTADORES =================
    st.markdown("### 1. Nota de conexão — Recrutadores (`network_bot.py`)")
    st.caption(f"Placeholders suportados: `{{primeiro_nome}}`, `{{empresa}}` | Limite gratuito do LinkedIn: **{LIMITE_NOTA_CONEXAO} caracteres**.")
    with st.expander("⚙️ Ver / Editar prompt da IA (Nota — Recrutadores)"):
        p_rec = st.text_area(
            "Prompt enviado para a IA",
            value=prompts.get("recrutador", PROMPT_RECRUTADOR_PADRAO),
            height=110,
            key="prm_rec",
        )
    if st.button("✨ Gerar com IA (Nota — Recrutadores)", key="gen_rec"):
        try:
            prompt_final = _montar_prompt(p_rec, LIMITE_NOTA_CONEXAO, resumo)
            texto, prov = generate_text(prompt_final, task="mensagens")
            msgs["recrutador"] = texto[:LIMITE_NOTA_CONEXAO]
            prompts["recrutador"] = p_rec
            cfg["mensagens_crm"] = msgs
            cfg["prompts_ia_crm"] = prompts
            save_config(cfg)
            st.success(f"Mensagem gerada com **{prov.upper()}**!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao gerar com IA: {e}")

    msg_rec = st.text_area(
        "Texto da nota para recrutadores",
        value=msgs.get("recrutador", MSG_RECRUTADOR_PADRAO),
        max_chars=LIMITE_NOTA_CONEXAO,
        height=95,
        key="txt_rec",
    )
    st.caption(f"{len(msg_rec)}/{LIMITE_NOTA_CONEXAO} caracteres")

    st.divider()

    # ================= 2. NOTA DE CONEXÃO — PERFIS COMPATÍVEIS =================
    st.markdown("### 2. Nota de conexão — Perfis compatíveis (`network_bot.py`)")
    st.caption(f"Placeholders suportados: `{{primeiro_nome}}`, `{{empresa}}` | Limite gratuito do LinkedIn: **{LIMITE_MENSAGEM_COMPATIVEL} caracteres**.")
    with st.expander("⚙️ Ver / Editar prompt da IA (Nota — Perfis compatíveis)"):
        p_comp = st.text_area(
            "Prompt enviado para a IA",
            value=prompts.get("compativel", PROMPT_COMPATIVEL_PADRAO),
            height=110,
            key="prm_comp",
        )
    if st.button("✨ Gerar com IA (Nota — Perfis compatíveis)", key="gen_comp"):
        try:
            prompt_final = _montar_prompt(p_comp, LIMITE_MENSAGEM_COMPATIVEL, resumo)
            texto, prov = generate_text(prompt_final, task="mensagens")
            msgs["compativel"] = texto[:LIMITE_MENSAGEM_COMPATIVEL]
            prompts["compativel"] = p_comp
            cfg["mensagens_crm"] = msgs
            cfg["prompts_ia_crm"] = prompts
            save_config(cfg)
            st.success(f"Mensagem gerada com **{prov.upper()}**!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao gerar com IA: {e}")

    msg_comp = st.text_area(
        "Texto da nota para perfis compatíveis",
        value=msgs.get("compativel", MSG_COMPATIVEL_PADRAO),
        max_chars=LIMITE_MENSAGEM_COMPATIVEL,
        height=95,
        key="txt_comp",
    )
    st.caption(f"{len(msg_comp)}/{LIMITE_MENSAGEM_COMPATIVEL} caracteres")

    st.divider()

    # ================= 3. FOLLOW-UP — RECRUTADORES =================
    st.markdown("### 3. Follow-up pós-aceite — Recrutadores (`followup_bot.py`)")
    st.caption(f"Placeholders suportados: `{{primeiro_nome}}`, `{{empresa}}` | Limite: **{LIMITE_FOLLOWUP} caracteres**.")
    with st.expander("⚙️ Ver / Editar prompt da IA (Follow-up — Recrutadores)"):
        p_fup_rec = st.text_area(
            "Prompt enviado para a IA",
            value=prompts.get("followup_recrutador", PROMPT_FOLLOWUP_RECRUTADOR_PADRAO),
            height=110,
            key="prm_fup_rec",
        )
    if st.button("✨ Gerar com IA (Follow-up — Recrutadores)", key="gen_fup_rec"):
        try:
            prompt_final = _montar_prompt(p_fup_rec, LIMITE_FOLLOWUP, resumo)
            texto, prov = generate_text(prompt_final, task="mensagens")
            msgs["followup_recrutador"] = texto[:LIMITE_FOLLOWUP]
            prompts["followup_recrutador"] = p_fup_rec
            cfg["mensagens_crm"] = msgs
            cfg["prompts_ia_crm"] = prompts
            save_config(cfg)
            st.success(f"Mensagem gerada com **{prov.upper()}**!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao gerar com IA: {e}")

    msg_fup_rec = st.text_area(
        "Texto de follow-up para recrutadores",
        value=msgs.get("followup_recrutador", MSG_FOLLOWUP_RECRUTADOR_PADRAO),
        max_chars=LIMITE_FOLLOWUP,
        height=150,
        key="txt_fup_rec",
    )
    st.caption(f"{len(msg_fup_rec)}/{LIMITE_FOLLOWUP} caracteres")

    st.divider()

    # ================= 4. FOLLOW-UP — PERFIS COMPATÍVEIS =================
    st.markdown("### 4. Follow-up pós-aceite — Perfis compatíveis (`followup_bot.py`)")
    st.caption(f"Placeholders suportados: `{{primeiro_nome}}`, `{{empresa}}` | Limite: **{LIMITE_FOLLOWUP} caracteres**.")
    with st.expander("⚙️ Ver / Editar prompt da IA (Follow-up — Perfis compatíveis)"):
        p_fup_comp = st.text_area(
            "Prompt enviado para a IA",
            value=prompts.get("followup_compativel", PROMPT_FOLLOWUP_COMPATIVEL_PADRAO),
            height=110,
            key="prm_fup_comp",
        )
    if st.button("✨ Gerar com IA (Follow-up — Perfis compatíveis)", key="gen_fup_comp"):
        try:
            prompt_final = _montar_prompt(p_fup_comp, LIMITE_FOLLOWUP, resumo)
            texto, prov = generate_text(prompt_final, task="mensagens")
            msgs["followup_compativel"] = texto[:LIMITE_FOLLOWUP]
            prompts["followup_compativel"] = p_fup_comp
            cfg["mensagens_crm"] = msgs
            cfg["prompts_ia_crm"] = prompts
            save_config(cfg)
            st.success(f"Mensagem gerada com **{prov.upper()}**!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao gerar com IA: {e}")

    msg_fup_comp = st.text_area(
        "Texto de follow-up para perfis compatíveis",
        value=msgs.get("followup_compativel", MSG_FOLLOWUP_COMPATIVEL_PADRAO),
        max_chars=LIMITE_FOLLOWUP,
        height=150,
        key="txt_fup_comp",
    )
    st.caption(f"{len(msg_fup_comp)}/{LIMITE_FOLLOWUP} caracteres")

    if st.button("💾 Salvar todas as mensagens e prompts", type="primary"):
        cfg["mensagens_crm"] = {
            "recrutador": msg_rec.strip(),
            "compativel": msg_comp.strip(),
            "followup_recrutador": msg_fup_rec.strip(),
            "followup_compativel": msg_fup_comp.strip(),
        }
        cfg["prompts_ia_crm"] = {
            "recrutador": p_rec.strip(),
            "compativel": p_comp.strip(),
            "followup_recrutador": p_fup_rec.strip(),
            "followup_compativel": p_fup_comp.strip(),
        }
        save_config(cfg)
        st.success("Todas as mensagens e prompts foram salvos no config_crm.json!")
