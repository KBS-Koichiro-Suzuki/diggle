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
    """プロジェクトルートを返す。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parent.parent


BASE_DIR = _app_dir()
CONFIG_FILE = BASE_DIR / "config.yaml"
ENV_FILE = BASE_DIR / ".env"


def _abs(value: Path) -> Path:
    """相対パスをプロジェクトルート基準の絶対パスへ変換する。"""
    if value.is_absolute():
        return value

    return (BASE_DIR / value).resolve()


class Frozen(BaseModel):
    """変更不可の設定モデル基底クラス。"""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class DiggleConfig(Frozen):
    """DIGGLEの接続設定。"""

    base_url: str

    # Playwrightの通常操作タイムアウト
    timeout_ms: float = 30_000

    # ページ遷移のタイムアウト
    navigation_timeout_ms: float = 60_000

    # 認証状態を判定するまでのタイムアウト
    authentication_detection_timeout_ms: float = 30_000

    # 実行者による手動サインインの待機時間
    manual_sign_in_timeout_ms: float = 600_000

    # ファイルのダウンロードや保存を待機するタイムアウト
    file_timeout_ms: float = 60_000

    # 既存の.envとの後方互換性のために保持する。
    # 現在の起動モードはmain.pyが認証状態に応じて制御する。
    headless: bool = False


class BrowserConfig(Frozen):
    """ブラウザー起動設定。"""

    channel: str = "chrome"
    executable_path: Path | None = None
    user_data_dir: Path = Path("user_data")
    slow_mo_ms: int = 0
    headless: bool = False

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


class PathsConfig(Frozen):
    """業務データのパス設定。"""

    shared_folder: str = ""


class Settings(BaseSettings):
    """YAML、.env、OS環境変数を統合したアプリケーション設定。"""

    model_config = SettingsConfigDict(
        # .env
        env_file=ENV_FILE,
        env_file_encoding="utf-8",

        # DIGGLE__BASE_URL のような階層表現を有効にする
        env_nested_delimiter="__",

        # 空文字を設定値として採用せず、YAMLまたは既定値を使用する
        env_ignore_empty=True,

        # 大文字・小文字を区別しない
        case_sensitive=False,

        # YAML
        yaml_file=CONFIG_FILE,
        yaml_file_encoding="utf-8",

        # 設定オブジェクトを変更不可にする
        frozen=True,

        # .envに認証情報など別用途の項目があってもエラーにしない
        extra="ignore",
    )

    diggle: DiggleConfig
    browser: BrowserConfig = BrowserConfig()
    logging: LoggingConfig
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
        """
        設定ソースの優先順位を定義する。

        優先順位:
        1. Settings(...) の初期化引数
        2. OS環境変数
        3. .env
        4. config.yaml
        5. 各モデルの既定値
        """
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