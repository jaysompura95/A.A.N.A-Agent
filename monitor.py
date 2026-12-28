import socket
from datetime import datetime
import psutil

def is_online() -> bool:
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=1.2).close()
        return True
    except OSError:
        return False

def get_metrics(include_net: bool = False) -> dict:
    bat = psutil.sensors_battery()
    now = datetime.now()
    data = {
        "cpu": psutil.cpu_percent(interval=None),
        "ram": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage("/").percent,
        "battery": round(bat.percent, 1) if bat else None,
        "date": now.strftime("%a, %d %b %Y"),
        "time": now.strftime("%I:%M:%S %p"),
    }
    if include_net:
        data["online"] = is_online()
    return data
