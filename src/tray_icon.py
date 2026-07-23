"""系统托盘图标管理."""

from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .resources import icon_normal, icon_warn, icon_error


class TrayIcon(QSystemTrayIcon):
    """系统托盘图标，左键面板，右键菜单."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setIcon(icon_normal())
        self.setToolTip("余额小猫")

        menu = QMenu()

        # 余额信息行（不可点击）
        self._info_action = QAction("余额: ¥--  状态: --")
        self._info_action.setEnabled(False)
        menu.addAction(self._info_action)

        menu.addSeparator()

        self.show_action = QAction("显示面板")
        menu.addAction(self.show_action)

        self.refresh_action = QAction("立即刷新")
        menu.addAction(self.refresh_action)

        menu.addSeparator()

        self.settings_action = QAction("设置")
        menu.addAction(self.settings_action)

        self.export_action = QAction("📥 导出数据")
        menu.addAction(self.export_action)

        self.topup_action = QAction("💰 前往充值")
        menu.addAction(self.topup_action)

        menu.addSeparator()

        self.quit_action = QAction("退出")
        menu.addAction(self.quit_action)

        self.setContextMenu(menu)

    def set_balance_status(self, is_available: bool, balance: float | None = None,
                           today_consumption: float | None = None):
        """切换图标 & 更新 tooltip & 菜单信息."""
        if not is_available:
            self.setIcon(icon_warn())
            status = "余额不足"
        elif balance is not None and balance < 5:
            self.setIcon(icon_warn())
            status = "余额偏低"
        else:
            self.setIcon(icon_normal())
            status = "一切正常"

        bal_str = f"¥{balance:.2f}" if balance is not None else "--"
        today_str = f"¥{today_consumption:.2f}" if today_consumption is not None else "--"

        # 工具提示
        self.setToolTip(
            f"余额小猫\n"
            f"余额: {bal_str}\n"
            f"今日消耗: {today_str}\n"
            f"状态: {status}"
        )

        # 菜单信息行
        self._info_action.setText(f"余额 {bal_str} ─ {status}")

    def set_error_state(self, reason: str = "连接错误"):
        """API 不可用 / 未配置."""
        self.setIcon(icon_error())
        self.setToolTip(f"余额小猫\n状态: {reason}")
        self._info_action.setText(reason)
