"""DeepSeek Watcher — 主入口."""

from __future__ import annotations

import sys
import logging
from datetime import datetime
from typing import Optional

from PySide6.QtCore import QCoreApplication, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .api import ApiClient, ApiError
from .chart import TrendChart
from .config_dialog import ConfigDialog, load_api_key
from .panel import DataPanel
from .resources import icon_normal
from .store import DataStore
from .themes import NIGHT, DAY
from .tray_icon import TrayIcon

logger = logging.getLogger("deepseek-watcher")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


class DeepSeekWatcher:

    def __init__(self, app: QApplication):
        self._app = app
        self._api: Optional[ApiClient] = None
        self._store = DataStore()
        self._panel_shown = False

        self._tray = TrayIcon()
        self._panel = DataPanel(self._store)
        self._chart = TrendChart(self._store)
        self._panel.set_chart_widget(self._chart)

        self._timer = QTimer()
        self._timer.timeout.connect(self._on_timer_tick)

        # 信号
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show_action.triggered.connect(lambda: self._on_tray_activated(QSystemTrayIcon.Trigger))
        self._tray.settings_action.triggered.connect(self._open_settings)
        self._tray.refresh_action.triggered.connect(self._force_refresh)
        self._tray.export_action.triggered.connect(self._on_export_data)
        self._tray.topup_action.triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://platform.deepseek.com/top_up"))
        )
        self._tray.quit_action.triggered.connect(self._quit)
        self._panel.refresh_clicked.connect(self._force_refresh)
        self._panel.theme_changed.connect(self._on_theme_changed)

    def run(self):
        api_key = load_api_key()
        if not api_key:
            if not self._open_settings():
                self._tray.set_error_state("未配置 API Key")
                self._tray.show()
                return
        self._init_api()
        self._timer.start(300_000)
        self._tray.show()
        self._tray.set_balance_status(True)
        # 启动后自动弹出面板并刷新
        self._panel_shown = True
        self._panel.show()
        self._panel.raise_()
        self._panel.activateWindow()
        self._force_refresh()
        logger.info("DeepSeek Watcher 已启动")

    def _init_api(self):
        key = load_api_key()
        if key:
            try:
                self._api = ApiClient(key)
            except Exception as e:
                logger.error(f"API 初始化失败: {e}")

    def _refresh_data(self):
        if not self._api:
            self._panel._err_label.setText("⚠ 未配置 API Key")
            return
        try:
            bal = self._api.fetch_balance()
            now = datetime.now().isoformat()
            self._store.add_snapshot(bal.total_balance, bal.currency)
            if self._panel_shown:
                self._panel.update_display(bal.total_balance, bal.currency, bal.is_available)
                self._chart.refresh()
                self._panel._chart_total.setText(f"合计 ¥{self._chart.total:.2f}")
                self._panel.update_last_refresh(now)
            today_used = self._store.get_today_total()
            self._tray.set_balance_status(bal.is_available, bal.total_balance, today_used)
            if bal.is_available and bal.total_balance < 5:
                self._tray.showMessage("余额小猫", f"余额低于 ¥5（当前 ¥{bal.total_balance:.2f}），请及时充值", QSystemTrayIcon.Warning, 5000)
            logger.info(f"刷新 — ¥{bal.total_balance:.2f} (当日: ¥{today_used:.2f})")
        except ApiError as e:
            logger.error(f"API [{e.status_code}]: {e.message}")
            self._tray.set_error_state("API 请求失败")
            if self._panel_shown:
                self._chart.refresh()
                self._panel._chart_total.setText(f"合计 ¥{self._chart.total:.2f}")
                self._panel.update_display(
                    self._store.get_last_balance(), "CNY", False,
                    error_msg=f"API 请求失败 ({e.status_code})"
                )
        except Exception as e:
            logger.error(f"刷新失败: {e}", exc_info=True)
            self._tray.set_error_state("网络异常")
            if self._panel_shown:
                self._chart.refresh()
                self._panel._chart_total.setText(f"合计 ¥{self._chart.total:.2f}")
                self._panel.update_display(
                    self._store.get_last_balance(), "CNY", False,
                    error_msg="网络异常，数据可能延迟"
                )

    def _on_timer_tick(self):
        self._refresh_data()

    def _force_refresh(self):
        self._refresh_data()

    def _on_tray_activated(self, reason: int):
        if reason == QSystemTrayIcon.Trigger:
            if self._panel_shown:
                self._panel.hide()
                self._panel_shown = False
            else:
                self._panel_shown = True
                self._panel.show()
                self._panel.raise_()
                self._panel.activateWindow()
                if self._api:
                    self._refresh_data()

    def _open_settings(self) -> bool:
        dialog = ConfigDialog()
        if dialog.exec() == ConfigDialog.Accepted:
            key = dialog.get_api_key()
            if key:
                self._store = DataStore()
                self._init_api()
                self._force_refresh()
                if not self._timer.isActive():
                    self._timer.start(self._panel.get_refresh_interval_sec() * 1000)
                return True
        return False

    def _on_theme_changed(self, name: str):
        th = NIGHT if name == "night" else DAY
        self._chart.apply_theme(th)
        logger.info(f"主题: {th.label}")

    def _on_export_data(self):
        from PySide6.QtWidgets import QFileDialog
        from .dialogs import msg_info
        path, _ = QFileDialog.getSaveFileName(
            None, "导出数据", "余额小猫_导出.csv", "CSV 文件 (*.csv)"
        )
        if path:
            self._store.export_to_csv(path)
            msg_info(None, "导出成功", f"数据已导出到:\n{path}")

    def _quit(self):
        if self._api:
            self._api.close()
        self._app.quit()


def main():
    QCoreApplication.setOrganizationName("DeepSeekWatcher")
    QCoreApplication.setApplicationName("DeepSeek Watcher")
    QCoreApplication.setApplicationVersion("0.1.0")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(icon_normal())
    DeepSeekWatcher(app).run()
    sys.exit(app.exec())
