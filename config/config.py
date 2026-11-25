"""アプリケーション設定をYAML、.env、OS環境変数から読み込む。"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)


def _app_dir() -> Path:
    """アプリケーションの実行基準ディレクトリを返す。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parent.parent


def _resource_dir() -> Path:
    """config.yamlなどの内包リソース基準ディレクトリを返す。"""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)

    return Path(__file__).resolve().parent.parent


BASE_DIR = _app_dir()
RESOURCE_DIR = _resource_dir()

CONFIG_FILE = RESOURCE_DIR / "config.yaml"
ENV_FILE = BASE_DIR / ".env"


def _abs(value: Path) -> Path:
    """相対パスをアプリケーション実行基準の絶対パスへ変換する。"""
    if value.is_absolute():
        return value

    return (BASE_DIR / value).resolve()


class Frozen(BaseModel):
    """変更不可の設定モデル基底クラス。"""

    model_config = ConfigDict(frozen=True, extra="forbid")


class DiggleConfig(Frozen):
    """DIGGLEの接続設定。"""

    base_url: str
    timeout_ms: float = 30_000
    navigation_timeout_ms: float = 60_000
    authentication_detection_timeout_ms: float = 30_000
    manual_sign_in_timeout_ms: float = 600_000
    file_timeout_ms: float = 60_000


class GoogleConfig(Frozen):
    """Google Workspaceへの接続・認証確認設定。"""

    docs_url: str = "https://docs.google.com/"
    authentication_detection_timeout_ms: float = 30_000
    manual_sign_in_timeout_ms: float = 600_000

    @field_validator("docs_url")
    @classmethod
    def validate_docs_url(cls, value: str) -> str:
        """Google Docs URLであることを検証する。"""
        normalized = value.strip()

        if not normalized.startswith("https://docs.google.com/"):
            raise ValueError(
                "google.docs_urlにはhttps://docs.google.com/を指定してください。"
            )

        return normalized


class BrowserConfig(Frozen):
    """ブラウザー起動設定。"""

    channel: str = "chrome"
    headless: bool = False
    executable_path: Path | None = None
    user_data_dir: Path = Path("user_data")
    slow_mo_ms: int = 0

    @field_validator("executable_path", "user_data_dir")
    @classmethod
    def paths(cls, value: Path | None) -> Path | None:
        """ブラウザー関連のパスを絶対パスへ変換する。"""
        return None if value is None else _abs(value)


class LoggingConfig(Frozen):
    """ログ出力設定。"""

    path: Path
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("path")
    @classmethod
    def path_abs(cls, value: Path) -> Path:
        """ログ出力先を絶対パスへ変換する。"""
        return _abs(value)

    @field_validator("level", mode="before")
    @classmethod
    def upper(cls, value: object) -> object:
        """ログレベルを大文字へ正規化する。"""
        return value.upper() if isinstance(value, str) else value


class ExcelConfig(Frozen):
    """Excelの設定。"""

    visible: bool = False
    recalculate: bool = True


class PathsConfig(Frozen):
    """業務データのパス設定。"""

    input: str = ""
    output: str = ""
    shared_folder: str = ""


class Settings(BaseSettings):
    """YAML、.env、OS環境変数を統合したアプリケーション設定。"""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        env_ignore_empty=True,
        case_sensitive=False,
        yaml_file=CONFIG_FILE,
        yaml_file_encoding="utf-8",
        frozen=True,
        extra="ignore",
    )

    diggle: DiggleConfig
    google: GoogleConfig = GoogleConfig()
    browser: BrowserConfig = BrowserConfig()
    logging: LoggingConfig
    excel: ExcelConfig
    paths: PathsConfig = PathsConfig()

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """設定ソースの優先順位を定義する。"""
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlConfigSettingsSource(settings_cls),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """設定ファイルを読み込み、検証済み設定を返す。"""
    if not CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"設定ファイルが見つかりません: {CONFIG_FILE}"
        )

    return Settings()


settings = get_settings()