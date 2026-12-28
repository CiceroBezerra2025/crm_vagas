param(
    [string]$InstallDir = "C:\crm_vagas"
)

$ErrorActionPreference = "Stop"
Write-Host "=== INSTALADOR AUTOMATICO CRM VAGAS ===" -ForegroundColor Cyan

# Cria pasta padrao e copia arquivos se estiver rodando de outro diretorio
if ($PSScriptRoot -ne $InstallDir) {
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    Copy-Item "$PSScriptRoot\*" $InstallDir -Recurse -Force
}
Set-Location $InstallDir

# Cria venv se nao existir
if (-not (Test-Path "$InstallDir\venv")) {
    Write-Host "[1/5] Criando ambiente virtual Python..." -ForegroundColor Yellow
    python -m venv venv
}

$py = "$InstallDir\venv\Scripts\python.exe"
$pip = "$InstallDir\venv\Scripts\pip.exe"

Write-Host "[2/5] Instalando dependencias base..." -ForegroundColor Yellow
& $pip install --upgrade pip
& $pip install -r requirements.txt

Write-Host "[3/5] Instalando Chromium do Playwright..." -ForegroundColor Yellow
& $py -m playwright install chromium

# Copia .env.example -> .env se nao existir
if (-not (Test-Path "$InstallDir\.env") -and (Test-Path "$InstallDir\.env.example")) {
    Copy-Item "$InstallDir\.env.example" "$InstallDir\.env"
}

Write-Host "[4/5] Inicializando banco de dados (crm_vagas.db)..." -ForegroundColor Yellow
if (Test-Path "$InstallDir\database.py") {
    & $py "$InstallDir\database.py"
}

Write-Host "[5/5] Configurando Agendador de Tarefas (CRM_Vagas_LinkedIn)..." -ForegroundColor Yellow
$action = New-ScheduledTaskAction -Execute "$InstallDir\rodar_tudo_auto.bat" -WorkingDirectory $InstallDir
$trigger = New-ScheduledTaskTrigger -Daily -At 08:00
$trigger.Repetition = (New-ScheduledTaskTrigger -Once -At 08:00 -RepetitionInterval (New-TimeSpan -Hours 3) -RepetitionDuration (New-TimeSpan -Hours 12)).Repetition
Register-ScheduledTask -TaskName "CRM_Vagas_LinkedIn" -Action $action -Trigger $trigger -Description "Ciclo automatico do CRM Vagas LinkedIn (08:00 as 20:00)" -Force | Out-Null

Write-Host ""
Write-Host "[OK] Instalacao concluida em $InstallDir!" -ForegroundColor Green
Write-Host "Proximo passo: execute abrir_painel.bat para iniciar a configuracao guiada no navegador." -ForegroundColor Cyan
