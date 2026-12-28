import json
import re
import sqlite3
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
TASK_NAME = "CRM_Vagas_LinkedIn"
CHROME_PROFILE_DIR = BASE_DIR / "chrome_profile"

ROBOS_ESPERADOS = [
    ("profile_loader.py", "Carregador e consolidador de perfil (3 fontes)"),
    ("job_finder.py", "Buscador de vagas e triagem inicial"),
    ("ai_matcher.py", "Match de vagas com IA"),
    ("ai_router.py", "Roteador multi-LLM com fallback"),
    ("network_bot.py", "Bot de networking e conexões no LinkedIn"),
    ("followup_bot.py", "Bot de follow-up de mensagens"),
    ("rodar_tudo_auto.bat", "Orquestrador principal do ciclo automático"),
]

PADROES_ERRO = re.compile(
    r"(ERROR|ERRO|TRACEBACK|EXCEPTION|TARGETCLOSEDERROR|FAILED|FALHA|CRITICAL|404\s|429\s|TIMEOUT)",
    re.IGNORECASE,
)


def _executar_cmd(cmd, timeout=25):
    try:
        res = subprocess.run(
            cmd,
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=isinstance(cmd, str),
        )
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except Exception as e:
        return -1, "", str(e)


def _encerrar_chromes_crm():
    """Encerra qualquer processo do Chrome/Chromium preso no chrome_profile."""
    ps_cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'chrome' -and $_.CommandLine -match 'chrome_profile' } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    _executar_cmd(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=15)


def _obter_executavel_chromium():
    """Descobre automaticamente o caminho do Chromium instalado pelo Playwright."""
    script = (
        "from playwright.sync_api import sync_playwright\n"
        "with sync_playwright() as p:\n"
        "    print(p.chromium.executable_path)\n"
    )
    code, out, _ = _executar_cmd([sys.executable, "-c", script], timeout=20)
    if code == 0 and out and Path(out.strip()).exists():
        return out.strip()
    return None


def _abrir_login_linkedin():
    """Libera o perfil e abre o Chromium visível direto na tela de login do LinkedIn."""
    _encerrar_chromes_crm()
    exe = _obter_executavel_chromium()
    if not exe:
        return False, "Executável do Chromium do Playwright não encontrado. Rode `playwright install chromium`."

    CHROME_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.Popen(
            [
                exe,
                f"--user-data-dir={CHROME_PROFILE_DIR}",
                "https://www.linkedin.com/login",
            ],
            cwd=str(BASE_DIR),
        )
        return True, "Janela do Chrome aberta! Faça o login/2FA, aguarde o feed carregar, feche a janela e clique em **Testar Login do LinkedIn Agora**."
    except Exception as e:
        return False, f"Erro ao abrir o navegador: {e}"


def _obter_status_tarefa():
    ps_cmd = (
        f"$t = Get-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue; "
        f"if ($t) {{ "
        f"$i = Get-ScheduledTaskInfo -TaskName '{TASK_NAME}'; "
        f"[PSCustomObject]@{{ "
        f"State=$t.State.ToString(); "
        f"LastRun=$i.LastRunTime.ToString('dd/MM/yyyy HH:mm:ss'); "
        f"NextRun=$i.NextRunTime.ToString('dd/MM/yyyy HH:mm:ss'); "
        f"LastResult=$i.LastTaskResult "
        f"}} | ConvertTo-Json -Compress "
        f"}} else {{ 'NAO_ENCONTRADA' }}"
    )
    code, out, err = _executar_cmd(["powershell", "-NoProfile", "-Command", ps_cmd])
    if code != 0 or not out:
        return {"encontrada": False, "erro": err or "Sem retorno do PowerShell"}
    if "NAO_ENCONTRADA" in out:
        return {"encontrada": False, "erro": f"Tarefa '{TASK_NAME}' não encontrada no Agendador."}
    try:
        dados = json.loads(out)
        dados["encontrada"] = True
        return dados
    except Exception as e:
        return {"encontrada": False, "erro": f"Erro ao ler JSON da tarefa: {e}"}


def _listar_processos_crm():
    ps_cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { ($_.Name -match 'python|chrome') -and ($_.CommandLine -match 'crm_vagas|chrome_profile') } | "
        "Select-Object ProcessId, Name, CreationDate | ConvertTo-Json -Compress"
    )
    code, out, _ = _executar_cmd(["powershell", "-NoProfile", "-Command", ps_cmd])
    if code != 0 or not out:
        return []
    try:
        dados = json.loads(out)
        return dados if isinstance(dados, list) else [dados]
    except Exception:
        return []


def _checar_sessao_linkedin_local():
    """Checagem rápida e segura (sem abrir o navegador) da presença de sessão do LinkedIn no chrome_profile."""
    if not CHROME_PROFILE_DIR.exists():
        return {"ok": False, "status": "sem_perfil", "detalhe": "Pasta `chrome_profile` não encontrada."}

    possiveis = [
        CHROME_PROFILE_DIR / "Default" / "Network" / "Cookies",
        CHROME_PROFILE_DIR / "Default" / "Cookies",
    ]
    cookie_db = next((p for p in possiveis if p.exists()), None)
    if not cookie_db:
        return {"ok": False, "status": "sem_cookies", "detalhe": "Arquivo de cookies do Chrome ainda não existe (faça login uma vez)."}

    dt_mod = datetime.fromtimestamp(cookie_db.stat().st_mtime).strftime("%d/%m/%Y %H:%M")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
            tmp_path = Path(tmp.name)
        shutil.copy2(cookie_db, tmp_path)

        conn = sqlite3.connect(str(tmp_path))
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM cookies WHERE host_key LIKE '%linkedin.com%' AND name = 'li_at'"
        )
        qtd_li_at = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM cookies WHERE host_key LIKE '%linkedin.com%'")
        qtd_total = cur.fetchone()[0]
        conn.close()

        if qtd_li_at > 0:
            return {
                "ok": True,
                "status": "cookie_presente",
                "detalhe": f"Cookie de sessão `li_at` encontrado ({qtd_total} cookies do LinkedIn | atualizado em {dt_mod}).",
            }
        return {
            "ok": False,
            "status": "sem_li_at",
            "detalhe": f"Cookie `li_at` não encontrado ({qtd_total} cookies do LinkedIn | atualizado em {dt_mod}). Pode ser necessário refazer o login.",
        }
    except Exception as e:
        return {
            "ok": False,
            "status": "erro_leitura",
            "detalhe": f"Não foi possível inspecionar os cookies (talvez o Chrome esteja usando o arquivo): {e}",
        }
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


def _testar_conexao_linkedin_ao_vivo():
    """Abre o LinkedIn via Playwright em headless usando chrome_profile e verifica se cai no feed ou no login."""
    if not CHROME_PROFILE_DIR.exists():
        return False, "Pasta `chrome_profile` não encontrada."

    script_teste = (
        "import sys\n"
        "from playwright.sync_api import sync_playwright\n"
        f"user_data = r'{CHROME_PROFILE_DIR}'\n"
        "try:\n"
        "    with sync_playwright() as p:\n"
        "        ctx = p.chromium.launch_persistent_context(user_data, headless=True, args=['--disable-blink-features=AutomationControlled'])\n"
        "        page = ctx.pages[0] if ctx.pages else ctx.new_page()\n"
        "        page.goto('https://www.linkedin.com/feed/', wait_until='domcontentloaded', timeout=30000)\n"
        "        page.wait_for_timeout(2500)\n"
        "        url = page.url\n"
        "        titulo = page.title()\n"
        "        ctx.close()\n"
        "        print(f'URL::{url}')\n"
        "        print(f'TITULO::{titulo}')\n"
        "except Exception as e:\n"
        "    print(f'ERRO::{e}')\n"
        "    sys.exit(1)\n"
    )
    code, out, err = _executar_cmd([sys.executable, "-c", script_teste], timeout=60)
    if code != 0 or "ERRO::" in out:
        return False, f"Falha ao testar via Playwright: {out or err}"

    url = ""
    titulo = ""
    for linha in out.splitlines():
        if linha.startswith("URL::"):
            url = linha.replace("URL::", "").strip()
        elif linha.startswith("TITULO::"):
            titulo = linha.replace("TITULO::", "").strip()

    url_lower = url.lower()
    if "/feed" in url_lower:
        return True, f"Sessão **ATIVA**! LinkedIn carregou o feed normalmente (`{titulo}`)."
    if "/checkpoint" in url_lower or "/challenge" in url_lower:
        return False, f"LinkedIn pediu **verificação/2FA** (`{url}`). Clique em **Renovar Login no LinkedIn** e conclua a verificação."
    if "/login" in url_lower or "/uas/" in url_lower or "authwall" in url_lower:
        return False, f"Sessão **EXPIRADA** (redirecionado para login: `{url}`). Clique em **Renovar Login no LinkedIn**."
    return False, f"Estado indefinido. URL retornada: `{url}` | Título: `{titulo}`."


def _listar_arquivos_log():
    candidatos = []
    for padrao in ["*.log", "log*.txt", "*erro*.txt", "logs/*.log", "logs/*.txt"]:
        candidatos.extend(BASE_DIR.glob(padrao))
    unicos = {}
    for p in candidatos:
        if p.is_file() and p.name.lower() != "perfil_consolidado.txt":
            unicos[str(p)] = p
    return sorted(unicos.values(), key=lambda x: x.stat().st_mtime, reverse=True)


def _analisar_log(caminho: Path, max_linhas=250):
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    linhas = texto.splitlines()
    ultimas = linhas[-max_linhas:]
    erros = [l for l in ultimas if PADROES_ERRO.search(l)]
    return ultimas, erros, len(linhas)


def render_monitor_robos():
    st.subheader("📡 Monitor de Robôs & Saúde do Sistema")

    col_top1, col_top2, col_top3 = st.columns([2, 1, 1])
    with col_top1:
        st.caption(f"Monitorando pasta: `{BASE_DIR}` | Atualizado em {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    with col_top2:
        if st.button("🔄 Atualizar Status", use_container_width=True):
            st.rerun()
    with col_top3:
        if st.button("▶️ Rodar Tarefa Agora", use_container_width=True):
            code, _, err = _executar_cmd(["schtasks", "/Run", "/TN", TASK_NAME])
            if code == 0:
                st.success("Disparo manual enviado para o Agendador!")
            else:
                st.error(f"Não foi possível disparar: {err}")

    st.markdown("---")

    # --- 1. Conexão com o LinkedIn ---
    st.markdown("#### 1. Conexão & Sessão do LinkedIn (`chrome_profile`)")
    info_li = _checar_sessao_linkedin_local()
    if info_li["ok"]:
        st.success(f"Checagem local: {info_li['detalhe']}")
    else:
        st.warning(f"Checagem local: {info_li['detalhe']}")

    col_li1, col_li2, col_li3 = st.columns([1.2, 1.2, 1.6])
    with col_li1:
        if st.button("🌐 Testar Login do LinkedIn Agora", use_container_width=True):
            with st.spinner("Testando sessão via Playwright (headless)..."):
                ok_live, msg_live = _testar_conexao_linkedin_ao_vivo()
            if ok_live:
                st.success(msg_live)
            else:
                st.error(msg_live)
    with col_li2:
        if st.button("🔑 Renovar Login no LinkedIn", use_container_width=True, type="primary"):
            with st.spinner("Liberando perfil e abrindo o navegador..."):
                ok_open, msg_open = _abrir_login_linkedin()
            if ok_open:
                st.info(msg_open)
            else:
                st.error(msg_open)
    with col_li3:
        st.caption(
            "Ao renovar o login, aguarde o feed carregar, **feche totalmente a janela do Chrome** "
            "para salvar o cookie `li_at` e clique em **Testar Login**."
        )

    st.markdown("---")

    # --- 2. Tarefa Agendada ---
    st.markdown("#### 2. Agendador de Tarefas do Windows (`CRM_Vagas_LinkedIn`)")
    info_task = _obter_status_tarefa()
    if info_task.get("encontrada"):
        c1, c2, c3, c4 = st.columns(4)
        estado = info_task.get("State", "?")
        ultimo_cod = info_task.get("LastResult", -1)

        c1.metric("Estado", estado)
        c2.metric("Última Execução", info_task.get("LastRun", "-"))
        c3.metric("Próxima Execução", info_task.get("NextRun", "-"))
        c4.metric("Código de Retorno", str(ultimo_cod))

        if ultimo_cod == 0:
            st.success("Última execução da tarefa agendada finalizou sem erros (código 0).")
        elif ultimo_cod in (267009, 267011):
            st.info("A tarefa está em execução no momento ou ainda não foi executada.")
        else:
            st.warning(f"Atenção: último código de retorno foi `{ultimo_cod}`. Verifique os logs abaixo.")
    else:
        st.error(info_task.get("erro", "Tarefa agendada não encontrada."))

    st.markdown("---")

    # --- 3. Processos Ativos ---
    st.markdown("#### 3. Processos em Execução (Python / Chrome do CRM)")
    procs = _listar_processos_crm()
    if procs:
        st.info(f"Existem **{len(procs)}** processo(s) ativo(s) ligado(s) ao `crm_vagas`:")
        for p in procs:
            st.write(f"- PID **{p.get('ProcessId')}** | `{p.get('Name')}`")
    else:
        st.success("Nenhum processo travado de Chrome ou Python em segundo plano.")

    st.markdown("---")

    # --- 4. Status dos Scripts / Robôs ---
    st.markdown("#### 4. Arquivos e Integridade dos Robôs")
    linhas_tabela = []
    for nome_arq, descricao in ROBOS_ESPERADOS:
        p = BASE_DIR / nome_arq
        if p.exists():
            dt = datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
            status = "✅ Presente"
        else:
            dt = "-"
            status = "⚠️ Não encontrado"
        linhas_tabela.append({
            "Arquivo": nome_arq,
            "Função": descricao,
            "Status": status,
            "Última Modificação": dt,
        })
    st.dataframe(linhas_tabela, use_container_width=True, hide_index=True)

    if st.button("🧪 Validar Sintaxe de Todos os Robôs (.py)"):
        falhas = []
        validados = 0
        for p in sorted(BASE_DIR.glob("*.py")):
            code, _, err = _executar_cmd([sys.executable, "-m", "py_compile", str(p)])
            if code == 0:
                validados += 1
            else:
                falhas.append((p.name, err))
        if not falhas:
            st.success(f"Todos os {validados} arquivos Python estão com sintaxe válida!")
        else:
            st.error(f"Encontrados erros de sintaxe em {len(falhas)} arquivo(s):")
            for nome, err in falhas:
                st.code(f"[{nome}]\n{err}")

    st.markdown("---")

    # --- 5. Logs e Erros Recentes ---
    st.markdown("#### 5. Logs & Detecção de Erros")
    logs = _listar_arquivos_log()
    if not logs:
        st.info("Nenhum arquivo `.log` ou `log*.txt` encontrado ainda na pasta `C:\\crm_vagas`.")
    else:
        nomes_logs = [f"{p.name} ({datetime.fromtimestamp(p.stat().st_mtime).strftime('%d/%m %H:%M')})" for p in logs]
        idx = st.selectbox("Selecione o arquivo de log:", range(len(logs)), format_func=lambda i: nomes_logs[i])
        log_sel = logs[idx]
        somente_erros = st.checkbox("Mostrar apenas linhas com erro/alerta", value=False)

        ultimas, erros, total = _analisar_log(log_sel)
        m1, m2, m3 = st.columns(3)
        m1.metric("Total de linhas", total)
        m2.metric("Alertas/Erros (últimas 250 linhas)", len(erros))
        m3.metric("Tamanho", f"{log_sel.stat().st_size / 1024:.1f} KB")

        if erros:
            st.warning(f"Foram encontrados **{len(erros)}** registros de erro/alerta neste log.")
        else:
            st.success("Nenhum erro ou exceção encontrado nas últimas 250 linhas.")

        exibir = erros if somente_erros else ultimas
        if exibir:
            st.code("\n".join(exibir), language="text")
        else:
            st.info("Nenhuma linha encontrada com o filtro selecionado.")


# Aliases de compatibilidade
render = render_monitor_robos
render_monitor_robos_ui = render_monitor_robos

if __name__ == "__main__":
    render_monitor_robos()
