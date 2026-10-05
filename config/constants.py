"""アプリケーション全体で使用する固定値。"""

from enum import IntEnum


class ExitCode(IntEnum):
    """プロセス終了コード。"""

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
    "%(asctime)s %(levelname)s "
    "%(name)s [%(filename)s:%(lineno)d] %(message)s"
)