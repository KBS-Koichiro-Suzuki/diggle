"""
アプリ全体の設定を読み込み、変更不可のオブジェクトとして公開する。

優先順位（上ほど強い）:
    1. OSの環境変数
    2. .env
    3. config.yaml

使い方:
    from config.config import settings
    settings.diggle.base_url
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)


def _app_dir() -> Path:
    """プロジェクトルート（exeとして実行中はexeのあるフォルダ）を返す。"""
    if getattr(sys, "frozen", False):  # PyInstallerでビルドしたexe
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent  # 開発時: diggle/config/config.py → diggle/


BASE_DIR: Path = _app_dir()
CONFIG_FILE: Path = BASE_DIR / "config.yaml"
ENV_FILE: Path = BASE_DIR / ".env"


def _to_abs(v: Path) -> Path:
    """相対パスを BASE_DIR 基準の絶対パスに変換する。"""
    return v if v.is_absolute() else BASE_DIR / v


# ---------------------------------------------------------------------------
# 入れ子の設定セクション（それぞれ frozen にする）
# ---------------------------------------------------------------------------
class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DiggleConfig(_FrozenModel):
    base_url: str
    user: str                    # .env から読む（DIGGLE__USER）
    password: SecretStr          # .env から読む（DIGGLE__PASSWORD、print してもマスクされる）
    headless: bool = False
    timeout_ms: float = 30_000
    file_timeout_ms: float = 60_000


class GoogleConfig(_FrozenModel):
    spreadsheet_id: str | None = None
    credentials_file: Path | None = None
    target_sheets: tuple[str, ...] = ()  # list ではなく tuple にして変更不可にする

    @field_validator("credentials_file")
    @classmethod
    def _abs_credentials(cls, v: Path | None) -> Path | None:
        return None if v is None else _to_abs(v)

    @property
    def enabled(self) -> bool:
        """Google連携に必要な設定が揃っているか。"""
        return self.spreadsheet_id is not None and self.credentials_file is not None


class PathsConfig(_FrozenModel):
    shared_folder: str


class LoggingConfig(_FrozenModel):
    path: Path
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("level", mode="before")
    @classmethod
    def _upper(cls, v: object) -> object:
        return v.upper() if isinstance(v, str) else v  # debug → DEBUG

    @field_validator("path")
    @classmethod
    def _abs_path(cls, v: Path) -> Path:
        return _to_abs(v)


# ---------------------------------------------------------------------------
# ルート設定
# ---------------------------------------------------------------------------
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_nested_delimiter="__",  # DIGGLE__PASSWORD → diggle.password
        yaml_file=CONFIG_FILE,
        yaml_file_encoding="utf-8",
        frozen=True,
        extra="ignore",
    )

    env: Literal["dev", "stg", "prod"] = "dev"
    base_dir: Path = BASE_DIR
    diggle: DiggleConfig
    google: GoogleConfig = GoogleConfig()  # 省略可（YAMLに google: がなくてもよい）
    paths: PathsConfig
    logging: LoggingConfig                 # 必須（YAMLに必ず書く）

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """設定ソースの優先順位を決める（左ほど優先）。

        file_secret_settings（secrets_dir 用）は使わないので除外する。
        引数名は pydantic-settings からキーワードで渡されるため、変更や削除はしない。
        """
        return (
            init_settings,                           # Settings(...) に直接渡した値（テスト用）
            env_settings,                            # OS の環境変数
            dotenv_settings,                         # .env
            YamlConfigSettingsSource(settings_cls),  # config.yaml（ベース設定）
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """設定を1回だけ読み込み、同じインスタンスを返す。"""
    if not CONFIG_FILE.exists():
        raise FileNotFoundError(f"設定ファイルが見つかりません: {CONFIG_FILE}")
    return Settings()


# 通常はこれを import して使う
settings: Settings = get_settings()
