"""別プロセスで実行状況ウィンドウを表示する。"""

from __future__ import annotations

import logging
import multiprocessing as mp
import queue
import tkinter as tk
from dataclasses import dataclass
from enum import StrEnum
from tkinter import ttk
from typing import Final

_POLL_INTERVAL_MS: Final = 100


class StatusEventType(StrEnum):
    """実行状況ウィンドウへ送信するイベント種別。"""

    UPDATE = "update"
    COMPLETE = "complete"
    FAIL = "fail"


@dataclass(frozen=True, slots=True)
class StatusEvent:
    """実行状況ウィンドウへ送信するイベント。"""

    event_type: StatusEventType
    message: str


class StatusLogHandler(logging.Handler):
    """INFOレベルのログだけを実行状況ウィンドウへ転送する。"""

    def __init__(self, controller: ExecutionStatusController) -> None:
        """転送先コントローラーを設定する。"""
        super().__init__(level=logging.NOTSET)
        self._controller = controller

    def emit(self, record: logging.LogRecord) -> None:
        """ログメッセージを実行状況として転送する。"""
        try:
            if record.levelno != logging.INFO:
                return

            message = self.format(record).strip()
            if message:
                self._controller.update(message)
        except Exception:  # noqa: BLE001
            self.handleError(record)


class ExecutionStatusController:
    """実行状況ウィンドウの起動とメッセージ送信を管理する。"""

    def __init__(self) -> None:
        """プロセス間キューと状態を初期化する。"""
        self._queue: mp.Queue[StatusEvent] | None = None
        self._process: mp.Process | None = None
        self._log_handler: StatusLogHandler | None = None

    @property
    def is_started(self) -> bool:
        """実行状況ウィンドウが起動済みかを返す。"""
        return self._process is not None and self._process.is_alive()

    def start(self, initial_message: str) -> None:
        """実行状況ウィンドウを別プロセスで起動する。"""
        if self.is_started:
            self.update(initial_message)
            return

        context = mp.get_context("spawn")
        self._queue = context.Queue()
        self._process = context.Process(
            target=_run_status_window,
            args=(self._queue, initial_message),
            name="diggle-execution-status",
            daemon=False,
        )
        self._process.start()

    def update(self, message: str) -> None:
        """実行中のメッセージを更新する。"""
        self._send(StatusEventType.UPDATE, message)

    def complete(self, message: str) -> None:
        """正常終了を通知する。"""
        self._send(StatusEventType.COMPLETE, message)

    def fail(self, message: str) -> None:
        """異常終了を通知する。"""
        self._send(StatusEventType.FAIL, message)

    def attach_logger(self, target_logger: logging.Logger) -> None:
        """ロガーへ実行状況転送ハンドラーを追加する。"""
        if self._log_handler is not None:
            return

        handler = StatusLogHandler(self)
        handler.setFormatter(logging.Formatter("%(message)s"))
        target_logger.addHandler(handler)
        self._log_handler = handler

    def detach_logger(self, target_logger: logging.Logger) -> None:
        """ロガーから実行状況転送ハンドラーを取り外す。"""
        if self._log_handler is None:
            return

        target_logger.removeHandler(self._log_handler)
        self._log_handler.close()
        self._log_handler = None

    def _send(self, event_type: StatusEventType, message: str) -> None:
        """ウィンドウ起動中に限りイベントを送信する。"""
        if not self.is_started or self._queue is None:
            return

        normalized = message.strip()
        if normalized:
            self._queue.put(StatusEvent(event_type, normalized))


execution_status = ExecutionStatusController()


def _run_status_window(
    event_queue: mp.Queue[StatusEvent],
    initial_message: str,
) -> None:
    """Tkinterの実行状況ウィンドウを表示する。"""
    root = tk.Tk()
    root.title("DIGGLE月次業務")
    root.resizable(False, False)

    state_value = tk.StringVar(value="実行中")
    message_value = tk.StringVar(value=initial_message)
    detail_value = tk.StringVar(value="処理が完了するまでお待ちください。")

    frame = ttk.Frame(root, padding=20)
    frame.grid(row=0, column=0, sticky="nsew")

    ttk.Label(
        frame,
        textvariable=state_value,
        font=("Yu Gothic UI", 14, "bold"),
    ).grid(row=0, column=0, sticky="w")

    progress = ttk.Progressbar(frame, mode="indeterminate", length=420)
    progress.grid(row=1, column=0, sticky="ew", pady=(12, 14))
    progress.start(10)

    ttk.Label(
        frame,
        textvariable=message_value,
        wraplength=420,
        justify="left",
    ).grid(row=2, column=0, sticky="w")

    ttk.Label(
        frame,
        textvariable=detail_value,
        foreground="#666666",
        wraplength=420,
        justify="left",
    ).grid(row=3, column=0, sticky="w", pady=(10, 0))

    close_button = ttk.Button(
        frame,
        text="閉じる",
        command=root.destroy,
        state="disabled",
    )
    close_button.grid(row=4, column=0, sticky="e", pady=(18, 0))

    terminal = False

    def handle_close() -> None:
        """実行中の誤操作による終了を防ぐ。"""
        if terminal:
            root.destroy()
        else:
            root.bell()

    def poll_events() -> None:
        """キューを定期確認して表示を更新する。"""
        nonlocal terminal

        try:
            while True:
                event = event_queue.get_nowait()
                message_value.set(event.message)

                if event.event_type is StatusEventType.UPDATE:
                    continue

                terminal = True
                progress.stop()
                progress.configure(mode="determinate", value=100)
                close_button.configure(state="normal")

                if event.event_type is StatusEventType.COMPLETE:
                    state_value.set("完了")
                    detail_value.set("［閉じる］を押して画面を終了してください。")
                else:
                    state_value.set("エラー")
                    detail_value.set(
                        "詳細はlogsフォルダーのログを確認してください。"
                    )
        except queue.Empty:
            pass

        if root.winfo_exists():
            root.after(_POLL_INTERVAL_MS, poll_events)

    root.protocol("WM_DELETE_WINDOW", handle_close)
    root.after(_POLL_INTERVAL_MS, poll_events)
    root.lift()
    root.attributes("-topmost", True)
    root.after(500, lambda: root.attributes("-topmost", False))
    root.mainloop()
