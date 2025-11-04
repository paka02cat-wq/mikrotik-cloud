import json
import logging
from datetime import datetime, timezone

class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if isinstance(record.args, dict):
            base.update(record.args)
        return json.dumps(base, ensure_ascii=False)


def setup_logging(level: str = "INFO"):
    logger = logging.getLogger()
    logger.setLevel(level)
    # Clear existing handlers
    logger.handlers = []
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(JsonFormatter())
    logger.addHandler(ch)
