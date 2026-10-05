import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from config.config import settings

LOG_DIR = settings.logging.path
LOG_LEVEL = settings.logging.level

LOG_DIR.mkdir(parents=True, exist_ok=True)

# 日本時間
now = datetime.now(ZoneInfo("Asia/Tokyo"))

log_file = LOG_DIR / f"diggle_{now:%Y%m%d}.log"

logger = logging.getLogger("diggle")
level = getattr(logging, LOG_LEVEL.upper(), logging.WARNING)
logger.setLevel(level)

formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s"
)

# ファイル出力
file_handler = logging.FileHandler(
    log_file,
    encoding="utf-8"
)

file_handler.setFormatter(formatter)

# 画面出力
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

logger.addHandler(file_handler)
logger.addHandler(console_handler)