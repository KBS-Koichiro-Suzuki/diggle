"""DIGGLEの実績データソース画面を操作するPage Object。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

from playwright.async_api import Locator, Page

from config.config import settings
from core.logger import logger


@dataclass(frozen=True)
class DataSourceTarget:
    """ダウンロード対象の実績データソース。"""

    prefix: str
    title: str
    year: int
    month: int


class AchievementDataSourcePage:
    """DIGGLEの実績データソース画面を非同期で操作するクラス。"""

    DATA_SOURCE_PATH = "/achievement_data_sources"
    TARGET_PREFIXES = (
        "100-1",
        "100-2",
        "110",
        "120",
        "130",
        "140",
        "150",
        "160",
    )

    # 例: 150_ロイヤリティ売上_202601-08.csv
    FILE_DATE_PATTERN = re.compile(
        r"(?P<start_year>\d{4})"
        r"(?P<start_month>\d{2})"
        r"-(?P<end_month>\d{2})",
    )

    def __init__(self, page: Page) -> None:
        """操作対象のPlaywrightページを保持する。"""
        self.page = page

    async def open(self) -> None:
        """実績データソース一覧画面を開く。"""
        data_source_url = urljoin(
            self.page.url,
            self.DATA_SOURCE_PATH,
        )
        await self.page.goto(
            data_source_url,
            wait_until="domcontentloaded",
        )
        await self._wait_for_table()

    async def download_latest_csv_files(
        self,
        save_dir: str | Path,
    ) -> list[Path]:
        """対象プレフィックスごとに最新年月のCSVをダウンロードする。

        Args:
            save_dir: CSVの保存先ディレクトリ。

        Returns:
            保存したCSVファイルのパス一覧。
        """
        destination = Path(save_dir)
        destination.mkdir(parents=True, exist_ok=True)
        self._clear_download_directory(destination)

        await self.open()
        targets = await self._collect_latest_targets()
        self._validate_targets(targets)

        saved_files: list[Path] = []

        # TARGET_PREFIXESの定義順で処理する。
        for prefix in self.TARGET_PREFIXES:
            target = targets.get(prefix)
            if target is None:
                logger.warning("対象が見つからないためスキップします: %s", prefix)
                continue

            saved_path = await self._download_target(
                target=target,
                save_dir=destination,
            )
            saved_files.append(saved_path)

        return saved_files

    @staticmethod
    def _clear_download_directory(directory: Path) -> None:
        """ダウンロード開始前に保存先フォルダ内のファイルを全て削除する。"""
        for path in directory.iterdir():
            if not path.is_file():
                continue
            try:
                path.unlink()
                logger.debug("[DELETED] %s", path.resolve())
            except OSError as exc:
                raise RuntimeError(
                    "ダウンロード保存先の既存ファイルを削除できません。"
                    f" path={path.resolve()}, error={exc}"
                ) from exc

    async def _wait_for_table(self) -> Locator:
        """データソース一覧テーブルが表示されるまで待機する。"""
        table = self.page.locator("table.ui.selectable")
        await table.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )

        # tableだけ先に表示され、行が後からReactで生成される場合に対応する。
        await table.locator("tbody tr").first.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )
        return table

    async def _collect_latest_targets(self) -> dict[str, DataSourceTarget]:
        """プレフィックスごとに最新年月の対象を取得する。"""
        table = await self._wait_for_table()
        rows = table.locator("tbody tr")
        row_count = await rows.count()
        latest_targets: dict[str, DataSourceTarget] = {}

        for row_index in range(row_count):
            row = rows.nth(row_index)

            # title属性を持つtdを対象にする。
            title_cells = row.locator("td[title]")
            cell_count = await title_cells.count()

            for cell_index in range(cell_count):
                title = await title_cells.nth(cell_index).get_attribute("title")
                if not title:
                    continue

                prefix = self._get_target_prefix(title)
                if prefix is None:
                    continue

                file_date = self._extract_file_date(title)
                if file_date is None:
                    logger.warning(
                        "ファイル名末尾から年月を取得できません: %s",
                        title,
                    )
                    continue

                year, month = file_date
                candidate = DataSourceTarget(
                    prefix=prefix,
                    title=title,
                    year=year,
                    month=month,
                )
                current = latest_targets.get(prefix)
                if current is None or (candidate.year, candidate.month) > (
                    current.year,
                    current.month,
                ):
                    latest_targets[prefix] = candidate

                # 同じ行に複数の対象titleがあっても最初の1件のみ扱う。
                break

        logger.debug("ダウンロード対象:")
        for prefix in self.TARGET_PREFIXES:
            target = latest_targets.get(prefix)
            if target is not None:
                logger.debug(
                    "  %s: %s (%d-%02d)",
                    prefix,
                    target.title,
                    target.year,
                    target.month,
                )

        return latest_targets

    def _get_target_prefix(self, title: str) -> str | None:
        """titleの先頭に一致する対象プレフィックスを取得する。"""
        # "100-1"を"100"より先に判定できるよう長い順にする。
        prefixes = sorted(
            self.TARGET_PREFIXES,
            key=len,
            reverse=True,
        )
        for prefix in prefixes:
            if title.startswith(prefix):
                return prefix
        return None

    def _extract_file_date(self, title: str) -> tuple[int, int] | None:
        """ファイル名に含まれるYYYYMM-MMから終了年月を取得する。

        例:
            150_ロイヤリティ売上_202501-12.csv -> (2025, 12)
            160_計上月時期調整_202601-07（SCM期ズレ調整.csv -> (2026, 7)
        """
        match = self.FILE_DATE_PATTERN.search(title)
        if match is None:
            return None

        year = int(match.group("start_year"))
        start_month = int(match.group("start_month"))
        end_month = int(match.group("end_month"))

        if not (1 <= start_month <= 12 and 1 <= end_month <= 12):
            return None

        return year, end_month

    def _validate_targets(
        self,
        targets: dict[str, DataSourceTarget],
    ) -> None:
        """不足している対象を警告する。"""
        missing_prefixes = [
            prefix for prefix in self.TARGET_PREFIXES if prefix not in targets
        ]
        if missing_prefixes:
            logger.warning(
                "見つからなかった対象: %s",
                ", ".join(missing_prefixes),
            )

    async def _download_target(
        self,
        target: DataSourceTarget,
        save_dir: Path,
    ) -> Path:
        """対象の詳細画面を開き、元ファイルをダウンロードして保存する。"""
        save_path = save_dir / target.title

        # 一覧画面を開く。
        await self.open()
        table = await self._wait_for_table()

        # title属性の完全一致で対象セルを取得する。
        escaped_title = self._escape_css_attribute(target.title)
        title_cell = table.locator(f'td[title="{escaped_title}"]').first
        await title_cell.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )
        row = title_cell.locator("xpath=ancestor::tr[1]")

        logger.debug("[START] %s", target.title)

        # 詳細画面へ移動する。
        await row.click()

        # 詳細画面が表示されるまで待機する。
        breadcrumb = self.page.locator("div.ui.breadcrumb")
        await breadcrumb.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )

        # 三点リーダーのドロップダウンを特定する。
        action_menu = self.page.locator(
            'div[role="listbox"].ui.button.dropdown.icon.small',
        ).filter(
            has=self.page.locator("i.ellipsis-h"),
        ).first
        await action_menu.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )

        # メニューを開く。
        await action_menu.click()

        # ドロップダウンが開かれたことを確認する。
        await self.page.locator(
            'div[role="listbox"][aria-expanded="true"]',
        ).wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )

        # クリック後にReactが生成するメニュー項目を取得する。
        download_menu = self.page.get_by_text(
            "元ファイルのダウンロード",
            exact=True,
        )
        await download_menu.wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms,
        )

        # ダウンロードイベントを待ちながらクリックする。
        async with self.page.expect_download(
            timeout=settings.diggle.timeout_ms,
        ) as download_info:
            await download_menu.click()

        download = await download_info.value

        # ダウンロード失敗の有無を確認する。
        download_error = await download.failure()
        if download_error is not None:
            raise RuntimeError(
                "CSVのダウンロードに失敗しました。"
                f" target={target.title},"
                f" error={download_error}",
            )

        # 指定フォルダへ、一覧画面のtitleをファイル名として保存する。
        await download.save_as(str(save_path))
        if not save_path.is_file():
            raise RuntimeError(
                "CSVの保存後にファイルを確認できません。"
                f" path={save_path.resolve()}",
            )

        logger.debug("[SAVED] %s", save_path.resolve())
        return save_path

    @staticmethod
    def _escape_css_attribute(value: str) -> str:
        """CSS属性セレクタで使用する文字列をエスケープする。"""
        return value.replace("\\", "\\\\").replace('"', '\\"')
