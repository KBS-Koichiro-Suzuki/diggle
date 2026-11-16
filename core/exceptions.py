"""業務自動化で使用する共通例外。"""


class AutomationError(RuntimeError):
    """自動化処理の基底例外。"""


class AuthenticationError(AutomationError):
    """認証に失敗した場合の例外。"""


class PageOperationError(AutomationError):
    """画面操作に失敗した場合の例外。"""


class DataSourceNotFoundError(PageOperationError):
    """対象のデータソースが見つからない場合の例外。"""


class DownloadError(AutomationError):
    """CSV取得または保存に失敗した場合の例外。"""


class FileSelectionError(AutomationError):
    """対象ファイルを一意に選択できない場合の例外。"""