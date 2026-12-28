@echo off
chcp 65001 >nul
cd /d "C:\crm_vagas"

set "PY=C:\Users\Cicero\AppData\Local\Python\pythoncore-3.15-64\python.exe"

REM === TRAVA DE HORARIO COMERCIAL (08:00 as 19:59) ===
set "HORA="
for /f %%h in ('powershell -NoProfile -Command "(Get-Date).Hour"') do set "HORA=%%h"
if "%HORA%"=="" (
    echo [%date% %time%] ERRO: Nao foi possivel obter a hora do sistema. >> logs_agendador.txt
    exit /b 1
)
if %HORA% LSS 8 (
    echo [%date% %time%] Fora do horario comercial - %HORA%h. Ciclo ignorado. >> logs_agendador.txt
    exit /b 0
)
if %HORA% GEQ 20 (
    echo [%date% %time%] Fora do horario comercial - %HORA%h. Ciclo ignorado. >> logs_agendador.txt
    exit /b 0
)

echo [%date% %time%] === INICIANDO CICLO COMPLETO === >> logs_agendador.txt

REM === GARANTE QUE O CHROME_PROFILE ESTA LIVRE ANTES DE INICIAR ===
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'chrome' -and $_.CommandLine -match 'chrome_profile' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1

"%PY%" job_finder.py >> logs_agendador.txt 2>&1
if exist job_recomendadas_finder.py "%PY%" job_recomendadas_finder.py >> logs_agendador.txt 2>&1
"%PY%" -c "import ai_matcher; ai_matcher.avaliar_vagas_novas()" >> logs_agendador.txt 2>&1
"%PY%" job_apply_bot.py >> logs_agendador.txt 2>&1
if exist company_finder.py "%PY%" company_finder.py >> logs_agendador.txt 2>&1
"%PY%" -c "import ai_matcher; ai_matcher.avaliar_empresas_novas()" >> logs_agendador.txt 2>&1
if exist network_bot.py "%PY%" network_bot.py >> logs_agendador.txt 2>&1
if exist network_sugestoes_bot.py "%PY%" network_sugestoes_bot.py >> logs_agendador.txt 2>&1
if exist followup_bot.py "%PY%" followup_bot.py >> logs_agendador.txt 2>&1

echo [%date% %time%] === CICLO FINALIZADO === >> logs_agendador.txt
exit /b 0
