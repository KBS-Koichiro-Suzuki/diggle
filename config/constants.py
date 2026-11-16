"""固定値。"""

from enum import IntEnum

TARGET_MONTH_FORMAT = "%Y-%m"
INPUT_FILE_PREFIX = "原価"
OUTPUT_FILE_PREFIX = "100-2"
TARGET_SHEET_NAME = "新02"
START_ROW = 4
START_COLUMN = 2
END_COLUMN = 31
OUTPUT_ENCODING = "cp932"


class ExitCode(IntEnum):
    """アプリケーション終了コード。"""

    SUCCESS = 0
    CONFIGURATION_ERROR = 2
    AUTHENTICATION_ERROR = 3
    PAGE_OPERATION_ERROR = 4
    DOWNLOAD_ERROR = 5
    UNEXPECTED_ERROR = 10


CSV_CONTENT_TYPES = (
    "text/csv",
    "application/csv",
    "application/octet-stream",
    "text/plain",
)
DEFAULT_LOG_FORMAT = (
    "%(asctime)s %(levelname)s %(name)s "
    "[%(filename)s:%(lineno)d] %(message)s"
)
TARGET_MONTH_FORMAT = "%Y-%m"
