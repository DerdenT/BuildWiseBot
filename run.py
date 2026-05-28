# run.py
import subprocess
import sys
import time
import signal
import threading
import os
from datetime import datetime

processes = []
threads = []

def timestamp():
    return datetime.now().strftime("%H:%M:%S")

def reader_thread(proc, name, color_code):
    """Читает stdout процесса построчно и выводит с префиксом."""
    try:
        for line in iter(proc.stdout.readline, ''):
            if line:
                print(f"{color_code}[{timestamp()} {name}]{' ' * (12 - len(name))}{line.strip()}\033[0m")
    except Exception:
        pass
    finally:
        proc.stdout.close()

def terminate_all(signum=None, frame=None):
    """Корректное завершение всех процессов."""
    print("\n\033[93mЗавершение всех компонентов...\033[0m")
    for proc in processes:
        if proc and proc.poll() is None:
            proc.terminate()
    for t in threads:
        if t.is_alive():
            t.join(timeout=2)
    sys.exit(0)

signal.signal(signal.SIGINT, terminate_all)
signal.signal(signal.SIGTERM, terminate_all)

def run_command(cmd, name, color):
    """Запускает команду, создаёт поток для чтения логов."""
    try:
        proc = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        processes.append(proc)
        t = threading.Thread(target=reader_thread, args=(proc, name, color), daemon=True)
        t.start()
        threads.append(t)
        print(f"\033[92m[✓] {name} запущен (PID {proc.pid})\033[0m")
        return proc
    except Exception as e:
        print(f"\033[91m[✗] {name} ошибка: {e}\033[0m")
        return None

if __name__ == "__main__":
    print("\033[96m=== Build Wise — запуск всех компонентов ===\033[0m\n")

    # Цвета для логов
    C_UVICORN = "\033[94m"   # синий
    C_TUNA    = "\033[95m"   # пурпурный
    C_BOT     = "\033[92m"   # зелёный

    # 1. Веб-сервер
    uvicorn_cmd = f"{sys.executable} -m uvicorn webapp:app --host 0.0.0.0 --port 8000 --reload"
    run_command(uvicorn_cmd, "Uvicorn", C_UVICORN)
    time.sleep(3)

    # 2. Туннель (замените субдомен на свой)
    tuna_cmd = "tuna http 8000 --subdomain=buildwise"
    run_command(tuna_cmd, "Tuna", C_TUNA)
    time.sleep(5)

    # 3. Бот
    bot_cmd = f"{sys.executable} bot.py"
    run_command(bot_cmd, "Bot", C_BOT)

    print("\n\033[92mВсе компоненты запущены. Для остановки нажмите Ctrl+C.\033[0m\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        terminate_all()