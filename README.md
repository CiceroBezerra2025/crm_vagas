# CRM Vagas

Sistema completo para gest?o, triagem e acompanhamento de candidaturas de emprego, constru?do em Python com **Streamlit** e **SQLite**.

O projeto conta com um fluxo de **onboarding autom?tico (out-of-the-box)**: ao clonar o reposit?rio e executar a aplica??o pela primeira vez, o usu?rio ? guiado pela configura??o inicial sem precisar criar tabelas ou editar arquivos manualmente.

---

## Principais Funcionalidades

- **Onboarding guiado (3 etapas):** Configura??o inicial direto na interface web antes de liberar o painel principal.
- **Painel de controle (CRM):** Acompanhamento centralizado do status das vagas e candidaturas.
- **Revis?o manual de vagas:** Interface dedicada para validar, aprovar ou descartar oportunidades coletadas.
- **Gest?o de vagas externas:** Cadastro e acompanhamento de vagas fora do fluxo autom?tico.
- **Inicializa??o segura:** O sistema inicia normalmente mesmo com o banco de dados zerado ou ainda inexistente, sem erros de execu??o.
- **Privacidade por padr?o:** Dados sens?veis, credenciais e arquivos pessoais ficam isolados localmente e protegidos pelo `.gitignore`.

---

## Pr?-requisitos

- **Python 3.10+** instalado
- **Git** instalado
- **Google Chrome** (utilizado para automa??o/perfil de navega??o)

---

## Instala??o Passo a Passo

### 1. Clone o reposit?rio

```bash
git clone [https://github.com/CiceroBezerra2025/crm_vagas.git](https://github.com/CiceroBezerra2025/crm_vagas.git)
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

### 3. Instale as depend?ncias

```bash
pip install -r requirements.txt
```

### 4. Inicie a aplica??o

```bash
streamlit run app_crm.py
```

O sistema ser? aberto automaticamente no navegador em `http://localhost:8501`.

> **Dica:** Caso a porta `8501` j? esteja em uso, especifique outra porta:
> ```bash
> streamlit run app_crm.py --server.port 8510
> ```

---

## Fluxo de Onboarding (Primeiro Uso)

Na primeira execu??o (quando `ONBOARDING_CONCLUIDO` n?o est? definido como `1` no arquivo `.env`), o sistema exibe automaticamente o **Guia de Configura??o Inicial**:

1. **Login no LinkedIn:** Conex?o e salvamento do perfil local do navegador (`chrome_profile/`).
2. **Configura??o da IA:** Defini??o das chaves e par?metros no arquivo `.env`.
3. **Consolida??o do Perfil:** Envio e integra??o das fontes de dados profissionais (ex.: curr?culo em PDF e exporta??o `Profile.csv`).

Ao concluir as 3 etapas e clicar em **Confirmar**, a p?gina ? recarregada automaticamente e o usu?rio ? redirecionado para o painel principal do CRM, pronto para o primeiro ciclo de coleta.

---

## Seguran?a e Arquivos Locais

Os arquivos abaixo **n?o** s?o versionados no GitHub (est?o listados no `.gitignore`):

- `.env` (chaves de API e estado do onboarding)
- `crm_vagas.db` (banco de dados local SQLite)
- `curriculo.pdf`, `Profile.csv` e `perfil_consolidado.txt` (dados pessoais)
- `chrome_profile/` (sess?o local do navegador)

---

## Estrutura B?sica do Projeto

```text
crm_vagas/
??? app_crm.py          # Aplica??o principal (Streamlit) e roteamento do CRM
??? onboarding_ui.py    # Interface e controle do fluxo de onboarding
??? .env.example        # Modelo de vari?veis de ambiente
??? requirements.txt    # Depend?ncias Python do projeto
??? .gitignore          # Prote??o contra versionamento de dados sens?veis
??? README.md           # Documenta??o do reposit?rio
```
