<div align="center">

# CRM Vagas

**Gestão, triagem inteligente e acompanhamento de candidaturas — com onboarding automático out-of-the-box.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Interface_Web-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Local_DB-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Privacy](https://img.shields.io/badge/Privacy-100%25_Local-10B981?style=for-the-badge&logo=shield&logoColor=white)](#-privacidade-e-segurança-por-padrão)

[Arquitetura](#-arquitetura-e-fluxo-do-sistema) • [Onboarding](#-onboarding-automático-em-3-etapas) • [Instalação](#-instalação-rápida) • [Segurança](#-privacidade-e-segurança-por-padrão)

</div>

---

## Sobre o Projeto

O **CRM Vagas** é uma aplicação local em **Python** construída com **Streamlit** e **SQLite** para centralizar toda a sua jornada de busca por emprego.

Diferente de projetos que exigem edição manual de código ou criação prévia de bancos de dados, ele funciona no modelo **out-of-the-box**: ao clonar e executar pela primeira vez, um **assistente de onboarding automático** guia você em 3 etapas rápidas antes de liberar o painel principal.

---

## Arquitetura e Fluxo do Sistema

Ao iniciar a aplicação, o controlador verifica automaticamente o estado do arquivo `.env`. Se o ambiente ainda não estiver configurado, o usuário é direcionado ao assistente; caso contrário, o painel principal do CRM é liberado imediatamente.

![Fluxo de Inicialização e Arquitetura do CRM Vagas](docs/arquitetura_crm_vagas.jpeg)

> **Proteção Nativa:** mesmo com o banco de dados SQLite zerado ou ainda inexistente, o sistema inicia normalmente sem erros de execução.

---

## Onboarding Automático em 3 Etapas

Na primeira execução (`ONBOARDING_CONCLUIDO != 1`), o módulo `onboarding_ui.py` conduz toda a preparação do ambiente direto pela interface web:

![Onboarding Automático em 3 Etapas](docs/onboarding_3_etapas.jpeg)

1. **Login no LinkedIn:** Autenticação e salvamento seguro da sessão local em `chrome_profile/` (sem salvar senhas na nuvem).
2. **Chave de IA:** Configuração das credenciais de API (OpenAI ou Gemini) isoladas no arquivo `.env`.
3. **Consolidação do Perfil:** Envio do `curriculo.pdf` e do `Profile.csv` para integração e triagem inteligente de oportunidades.

---

## Principais Funcionalidades

| Recurso | Descrição |
| :--- | :--- |
| **Onboarding Guiado** | Fluxo visual em 3 etapas que prepara todo o ambiente na primeira execução. |
| **Painel Principal (CRM)** | Acompanhamento centralizado do funil e do status de cada candidatura. |
| **Revisão Manual de Vagas** | Interface dedicada para validar, aprovar ou descartar oportunidades coletadas. |
| **Vagas Externas (Manual)** | Cadastro e controle de oportunidades encontradas fora do fluxo automático. |
| **Inicialização Segura** | Tratamento nativo para banco de dados vazio ou ausente, evitando quebras na interface. |
| **Privacidade por Padrão** | Credenciais, sessões e dados pessoais permanecem 100% na máquina local. |

---

## Instalação Rápida

### Pré-requisitos
- **Python 3.10+** instalado
- **Git** instalado
- **Google Chrome** (para sessão local do navegador)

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

O navegador abrirá automaticamente em `http://localhost:8501`.

> **Dica:** Caso a porta `8501` já esteja em uso, utilize outra porta:
> ```bash
> streamlit run app_crm.py --server.port 8510
> ```

---

## Privacidade e Segurança por Padrão

Seus dados nunca vão para o repositório público. Os arquivos abaixo são ignorados automaticamente pelo `.gitignore`:

- `.env` — chaves de API e estado do onboarding
- `crm_vagas.db` — banco de dados local SQLite
- `curriculo.pdf`, `Profile.csv` e `perfil_consolidado.txt` — documentos profissionais
- `chrome_profile/` — sessão local do navegador

---

## Estrutura do Projeto

```text
crm_vagas/
|-- app_crm.py          # Aplicação principal (Streamlit) e roteamento do CRM
|-- onboarding_ui.py    # Interface e controle do fluxo de onboarding
|-- docs/               # Infográficos e documentação visual
|-- .env.example        # Modelo de variáveis de ambiente
|-- requirements.txt    # Dependências Python do projeto
|-- .gitignore          # Proteção contra versionamento de dados sensíveis
`-- README.md           # Documentação oficial do repositório
```

---

<div align="center">
  Desenvolvido por <strong>Cícero Bezerra</strong>
</div>
