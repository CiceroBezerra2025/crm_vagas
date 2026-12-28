# CRM Vagas

Sistema completo para gestão, triagem e acompanhamento de candidaturas de emprego, construído em Python com **Streamlit** e **SQLite**.

O projeto conta com um fluxo de **onboarding automático (out-of-the-box)**: ao clonar o repositório e executar a aplicação pela primeira vez, o usuário é guiado pela configuração inicial sem precisar criar tabelas ou editar arquivos manualmente.

---

## Principais Funcionalidades

- **Onboarding guiado (3 etapas):** Configuração inicial direto na interface web antes de liberar o painel principal.
- **Painel de controle (CRM):** Acompanhamento centralizado do status das vagas e candidaturas.
- **Revisão manual de vagas:** Interface dedicada para validar, aprovar ou descartar oportunidades coletadas.
- **Gestão de vagas externas:** Cadastro e acompanhamento de vagas fora do fluxo automático.
- **Inicialização segura:** O sistema inicia normalmente mesmo com o banco de dados zerado ou ainda inexistente, sem erros de execução.
- **Privacidade por padrão:** Dados sensíveis, credenciais e arquivos pessoais ficam isolados localmente e protegidos pelo `.gitignore`.

---

## Pré-requisitos

- **Python 3.10+** instalado
- **Git** instalado
- **Google Chrome** (utilizado para automação/perfil de navegação)

---

## Instalação Passo a Passo

### 1. Clone o repositório

```bash
git clone https://github.com/CiceroBezerra2025/crm_vagas.git
cd crm_vagas
```

### 2. Crie e ative o ambiente virtual

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Inicie a aplicação

```bash
streamlit run app_crm.py
```

O sistema será aberto automaticamente no navegador em `http://localhost:8501`.

> **Dica:** Caso a porta `8501` já esteja em uso, especifique outra porta:
> ```bash
> streamlit run app_crm.py --server.port 8510
> ```

---

## Fluxo de Onboarding (Primeiro Uso)

Na primeira execução (quando `ONBOARDING_CONCLUIDO` não está definido como `1` no arquivo `.env`), o sistema exibe automaticamente o **Guia de Configuração Inicial**:

1. **Login no LinkedIn:** Conexão e salvamento do perfil local do navegador (`chrome_profile/`).
2. **Configuração da IA:** Definição das chaves e parâmetros no arquivo `.env`.
3. **Consolidação do Perfil:** Envio e integração das fontes de dados profissionais (ex.: currículo em PDF e exportação `Profile.csv`).

Ao concluir as 3 etapas e clicar em **Confirmar**, a página é recarregada automaticamente e o usuário é redirecionado para o painel principal do CRM, pronto para o primeiro ciclo de coleta.

---

## Segurança e Arquivos Locais

Os arquivos abaixo **não** são versionados no GitHub (estão listados no `.gitignore`):

- `.env` (chaves de API e estado do onboarding)
- `crm_vagas.db` (banco de dados local SQLite)
- `curriculo.pdf`, `Profile.csv` e `perfil_consolidado.txt` (dados pessoais)
- `chrome_profile/` (sessão local do navegador)

---

## Estrutura Básica do Projeto

```text
crm_vagas/
|-- app_crm.py          # Aplicação principal (Streamlit) e roteamento do CRM
|-- onboarding_ui.py    # Interface e controle do fluxo de onboarding
|-- .env.example        # Modelo de variáveis de ambiente
|-- requirements.txt    # Dependências Python do projeto
|-- .gitignore          # Proteção contra versionamento de dados sensíveis
`-- README.md           # Documentação do repositório
```
