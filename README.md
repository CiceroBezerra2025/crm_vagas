# CRM Vagas & Networking LinkedIn

Automação completa de busca de vagas, triagem com IA, networking direcionado no LinkedIn e follow-up pós-aceite, com painel web em **Streamlit** e execução agendada no Windows.

## Instalação Rápida (Windows)

1. Baixe ou clone este repositório.
2. Abra o **PowerShell** na pasta do projeto e execute:
   `powershell -ExecutionPolicy Bypass -File .\install.ps1`
3. O instalador criará a pasta padrão `C:\crm_vagas`, configurará o ambiente virtual Python, instalará o Playwright/Chromium, criará o banco `crm_vagas.db` e registrará a tarefa agendada **`CRM_Vagas_LinkedIn`** (08:00 às 20:00).

## Primeiros Passos (Configuração Guiada)

Após instalar, abra o painel executando `abrir_painel.bat` (ou acesse `http://localhost:8501`):

1. **Login no LinkedIn:** vá em **Monitor de Robôs** → clique em **Renovar Login no LinkedIn**, faça login/2FA no Chrome, feche a janela e clique em **Testar Login do LinkedIn Agora**.
2. **Inteligência Artificial:** vá em **Configurações de IA**, selecione o provedor desejado (`Gemini`, `OpenAI`, `Anthropic` ou `Ollama`), informe sua chave de API e salve.
   * Dependências extras de cada IA podem ser instaladas sob demanda em `requirements_ai/<provedor>.txt`.
3. **Perfil e Mensagens:** configure seu perfil (`curriculo.pdf` / `Profile.csv`), cargos e cidades em **Perfil** e personalize os templates em **Mensagens**.
4. **Empresas-alvo:** cadastre as empresas que deseja seguir e abordar na aba **Empresas & Follow**.

## Fluxo Automático do Ciclo (`rodar_tudo_auto.bat`)

1. `job_finder.py` — Busca novas vagas por cargo e localidade.
2. `job_recomendadas_finder.py` — Coleta vagas recomendadas pelo LinkedIn.
3. `ai_matcher.py` + `ai_router.py` — Avalia aderência com IA (com retry e fallback em erros `503`/`429`).
4. `job_apply_bot.py` — Candidatura nas vagas aprovadas.
5. `network_bot.py` — Segue empresas-alvo e convida recrutadores/gestores.
6. `network_sugestoes_bot.py` — Envia convites pelas sugestões do LinkedIn (`/mynetwork/grow/`).
7. `followup_bot.py` — Monitora aceites e envia mensagem pós-aceite.

## Segurança

Nunca envie para o GitHub os arquivos `.env`, `crm_vagas.db`, `chrome_profile/`, `curriculo.pdf`, `Profile.csv` ou logs. Todos já estão protegidos no `.gitignore`.
