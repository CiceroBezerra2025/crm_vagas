import subprocess
import sys
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler

HORA_INICIO = 8
MINUTO_INICIO = 30
HORA_FIM = 19
MINUTO_FIM = 30


def em_horario_comercial() -> bool:
    agora = datetime.now()
    inicio = agora.replace(hour=HORA_INICIO, minute=MINUTO_INICIO, second=0, microsecond=0)
    fim = agora.replace(hour=HORA_FIM, minute=MINUTO_FIM, second=0, microsecond=0)
    return inicio <= agora <= fim


def executar_ciclo_completo():
    if not em_horario_comercial():
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Fora do horário comercial. Aguardando...")
        return

    print(f"\n=== Iniciando ciclo automático: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} ===")
    for script in ["company_finder.py", "ai_matcher.py", "network_bot.py"]:
        print(f"--> Executando {script}...")
        subprocess.run([sys.executable, script], check=False)
    print("=== Ciclo concluído ===")


if __name__ == "__main__":
    # Executa uma vez ao iniciar e depois a cada 2 horas
    executar_ciclo_completo()
    scheduler = BlockingScheduler()
    scheduler.add_job(executar_ciclo_completo, "interval", hours=2)
    print("Agendador 24x7 ativo (horário comercial 08:30 às 19:30). Pressione Ctrl+C para parar.")
    scheduler.start()
