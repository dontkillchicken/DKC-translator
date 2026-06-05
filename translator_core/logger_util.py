from datetime import datetime
from .config import LOG_FILE

class AppLogger:
    def __init__(self, callback=None):
        self.lines = []
        self.callback = callback

    def log(self, text: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{now}] {text}"
        self.lines.append(line)
        if self.callback:
            self.callback(line)
        print(line)

    def save(self):
        LOG_FILE.write_text("\n".join(self.lines), encoding="utf-8")

    def clear(self):
        self.lines = []
        LOG_FILE.write_text("", encoding="utf-8")