import logging
import logging.handlers
import sys
import json
from datetime import datetime, timezone
from pathlib import Path


class JsonFormatter(logging.Formatter):
    """Форматтер, который превращает запись лога в JSON-строку."""

    def format(self, record: logging.LogRecord) -> str:
        log_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "body": record.getMessage(),
            "file": record.pathname,
            "line": record.lineno,
            "function": record.funcName,
        }

        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)

        reserved = {
            "name", "msg", "args", "levelname", "levelno", "pathname",
            "filename", "module", "exc_info", "exc_text", "stack_info",
            "lineno", "funcName", "created", "msecs", "relativeCreated",
            "thread", "threadName", "processName", "process", "message",
            "asctime", "taskName",
        }
        for key, value in record.__dict__.items():
            if key not in reserved and not key.startswith("_"):
                log_record[key] = value

        return json.dumps(log_record, ensure_ascii=False, default=str)


def setup_logging(log_file: str = "logs/app.log", level: int = logging.INFO) -> None:
    """
    Настраивает корневой логгер:
      - JSON в stdout (терминал / docker logs)
      - JSON в файл с ротацией (локальная отладка)

    Вызывать ОДИН раз при старте приложения (в app/main.py).
    """
    root = logging.getLogger()

    if getattr(root, "_configured", False):
        return

    root.setLevel(level)

    formatter = JsonFormatter()

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    root.addHandler(stdout_handler)

    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_path,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    root._configured = True