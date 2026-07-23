"""主数据面板 — 双主题（暗色冷调 / 深色暖调）+ 设置页."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import qtawesome as qta
import keyring

from PySide6.QtCore import Qt, Signal, QPoint, QRectF, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter, QPainterPath, QLinearGradient, QBrush, QPen, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget, QGraphicsDropShadowEffect,
    QScrollArea, QApplication,
)

from .store import DataStore
from .themes import NIGHT, DAY, Theme
from .dialogs import msg_warning, msg_info, msg_critical, msg_ask

SERVICE_NAME = "deepseek-watcher"
CONFIG_FILE = Path.home() / ".deepseek-watcher" / "config.json"


def _glow(r=12, c="#00000040") -> QGraphicsDropShadowEffect:
    s = QGraphicsDropShadowEffect()
    s.setBlurRadius(r)
    s.setOffset(0, 2)
    s.setColor(QColor(c))
    return s


def _load_theme_name() -> str:
    try:
        cfg = json.loads(CONFIG_FILE.read_text("utf-8"))
        return cfg.get("theme", "night")
    except Exception:
        return "night"


def _save_theme_name(name: str):
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(CONFIG_FILE.read_text("utf-8")) if CONFIG_FILE.exists() else {}
        cfg["theme"] = name
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2), "utf-8")
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════
#  MiniBar
# ═══════════════════════════════════════════════════════════════════

class MiniBar(QFrame):
    def __init__(self, color: str, pct: float = 0.0, parent=None):
        super().__init__(parent)
        self._color = color
        self._pct = max(0, min(1, pct))
        self.setFixedHeight(6)

    def set_pct(self, v: float):
        self._pct = max(0, min(1, v))
        self.update()

    def set_color(self, c: str):
        self._color = c
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF20"))
        p.drawRoundedRect(r, 3, 3)
        if self._pct > 0:
            f = QRectF(r.x(), r.y(), r.width() * self._pct, r.height())
            p.setBrush(QColor(self._color))
            p.drawRoundedRect(f, 3, 3)
        p.end()


# ═══════════════════════════════════════════════════════════════════
#  SettingsPage
# ═══════════════════════════════════════════════════════════════════

class SettingsPage(QFrame):
    back_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._th: Theme = NIGHT
        self.setStyleSheet("background: transparent;")
        self._build()

    def set_theme(self, th: Theme):
        self._th = th
        self._apply_theme()

    def _apply_theme(self):
        th = self._th
        self._auto_cb.setStyleSheet(
            f"QCheckBox {{ font-size: 13px; color: {th.text}; spacing: 10px; }}"
            f"QCheckBox::indicator {{ width: 42px; height: 22px; border-radius: 11px; "
            f"background: #555; }}"
            f"QCheckBox::indicator:checked {{ background: {th.accent}; }}"
            f"QCheckBox::indicator:checked:hover {{ background: {th.accent}cc; }}"
            f"QCheckBox::indicator:unchecked:hover {{ background: #666; }}"
        )
        self._key_combo.setStyleSheet(
            f"QComboBox {{ font-size: 12px; padding: 6px 10px; border-radius: 6px; "
            f"background: {th.bg0}; color: {th.text}; border: 1px solid {th.border}; }}"
            "QComboBox::drop-down {{ border: none; padding-right: 4px; }}"
            "QComboBox::down-arrow {{ image: none; }}"
            f"QComboBox QAbstractItemView {{ background: {th.bg0}; "
            f"color: {th.text}; selection-background-color: {th.accent}33; "
            f"selection-color: {th.text}; border: 1px solid {th.border}; "
            f"outline: none; }}"
            f"QComboBox QAbstractItemView::item {{ padding: 4px 8px; "
            f"color: {th.text}; background: {th.bg0}; }}"
            f"QComboBox QAbstractItemView::item:selected {{ "
            f"background: {th.accent}44; color: {th.text}; }}"
            f"QComboBox QAbstractItemView::item:hover {{ "
            f"background: {th.accent}22; color: {th.text}; }}"
        )

    def _build(self):
        lo = QVBoxLayout(self)
        lo.setContentsMargins(16, 12, 16, 12)
        lo.setSpacing(14)

        # 顶栏
        top = QHBoxLayout()
        back_btn = QPushButton("←")
        back_btn.setFixedSize(32, 32)
        back_btn.setStyleSheet("QPushButton { border: none; font-size: 18px; color: #E0E0E0; background: transparent; border-radius: 16px; } QPushButton:hover { background: rgba(255,255,255,0.1); }")
        back_btn.clicked.connect(self.back_clicked.emit)
        top.addWidget(back_btn)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        sub = QLabel("余额小猫")
        sub.setStyleSheet("font-size: 11px; color: #888; border: none;")
        titles.addWidget(sub)
        main_t = QLabel("设置")
        main_t.setStyleSheet("font-size: 18px; font-weight: 700; color: #E0E0E0; border: none;")
        titles.addWidget(main_t)
        top.addLayout(titles)
        top.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(32, 32)
        close_btn.setStyleSheet(back_btn.styleSheet())
        close_btn.clicked.connect(self.back_clicked.emit)
        top.addWidget(close_btn)
        lo.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; } QScrollBar:vertical { width: 0; }")
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        cl = QVBoxLayout(content)
        cl.setSpacing(14)

        # API Key
        cl.addWidget(self._section_title("🔑  API Key"))
        cl.addWidget(self._desc("管理多个 DeepSeek API Key，切换活跃 Key。"))

        key_row = QHBoxLayout()
        self._key_combo = QComboBox()
        self._key_combo.setStyleSheet(
            "QComboBox { font-size: 12px; padding: 4px 8px; border-radius: 6px; "
            f"background: #121212; color: #E0E0E0; border: 1px solid rgba(255,255,255,0.06);; }}"
            "QComboBox::drop-down { border: none; }"
            "QComboBox::down-arrow { image: none; }"
        )
        self._key_combo.currentIndexChanged.connect(self._on_key_combo_changed)
        key_row.addWidget(self._key_combo, 1)

        set_active_btn = QPushButton("设为活跃")
        set_active_btn.setStyleSheet("QPushButton { padding: 4px 10px; background: #2979FF; color: white; border: none; border-radius: 6px; font-size: 11px; }")
        set_active_btn.clicked.connect(self._on_set_active_key)
        key_row.addWidget(set_active_btn)
        cl.addLayout(key_row)

        self._active_label = QLabel()
        self._active_label.setStyleSheet("font-size: 11px; color: #00E676; border: none;")
        cl.addWidget(self._active_label)

        add_btn = QPushButton("+ 添加 Key")
        add_btn.setStyleSheet("QPushButton { padding: 4px 12px; background: transparent; color: #2979FF; border: 1px solid #2979FF; border-radius: 6px; font-size: 11px; } QPushButton:hover { background: rgba(41,121,255,0.1); }")
        add_btn.clicked.connect(self._on_add_key)
        del_btn = QPushButton("删除 Key")
        del_btn.setStyleSheet("QPushButton { padding: 4px 12px; background: transparent; color: #EF4444; border: 1px solid #EF4444; border-radius: 6px; font-size: 11px; } QPushButton:hover { background: rgba(239,68,68,0.1); }")
        del_btn.clicked.connect(self._on_delete_key)
        key_btn_row = QHBoxLayout()
        key_btn_row.addWidget(add_btn)
        key_btn_row.addWidget(del_btn)
        key_btn_row.addStretch()
        cl.addLayout(key_btn_row)

        # 刷新 Key 列表
        self._refresh_key_list()

        # 开机自启
        cl.addWidget(self._section_title("🚀  开机自启"))
        cl.addWidget(self._desc("开启后每次登录 Windows 时自动启动。"))
        auto_row = QHBoxLayout()
        self._auto_cb = QCheckBox("登录时自动启动")
        self._auto_cb.setStyleSheet(
            f"QCheckBox {{ font-size: 13px; color: #E0E0E0; spacing: 10px; }}"
            f"QCheckBox::indicator {{ width: 42px; height: 22px; border-radius: 11px; background: #555; }}"
            f"QCheckBox::indicator:checked {{ background: #2979FF; }}"
            f"QCheckBox::indicator:checked:hover {{ background: #2979FFcc; }}"
            f"QCheckBox::indicator:unchecked:hover {{ background: #666; }}"
        )
        try:
            import winreg
            rkey = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                R"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_QUERY_VALUE
            )
            try:
                winreg.QueryValueEx(rkey, "DeepSeekWatcher")
                self._auto_cb.setChecked(True)
            except FileNotFoundError:
                self._auto_cb.setChecked(False)
            winreg.CloseKey(rkey)
        except Exception:
            pass
        self._auto_cb.stateChanged.connect(self._on_autostart_toggle)
        auto_row.addWidget(self._auto_cb)
        auto_row.addStretch()
        cl.addLayout(auto_row)

        cl.addStretch()
        scroll.setWidget(content)
        lo.addWidget(scroll)

    def _section_title(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setStyleSheet("font-size: 15px; font-weight: 700; color: #E0E0E0; border: none;")
        return l

    def _desc(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setWordWrap(True)
        l.setStyleSheet("font-size: 11px; color: #888; border: none;")
        return l

    def _refresh_key_list(self):
        from .config_dialog import list_api_keys, get_active_key_id
        self._key_combo.blockSignals(True)
        self._key_combo.clear()
        self._key_ids = []
        keys = list_api_keys()
        active = get_active_key_id()
        for k in keys:
            self._key_combo.addItem(k["name"])
            self._key_ids.append(k["id"])
        # 选中活跃 key
        for i, kid in enumerate(self._key_ids):
            if kid == active:
                self._key_combo.setCurrentIndex(i)
                break
        self._key_combo.blockSignals(False)
        self._update_active_label()

    def _update_active_label(self):
        from .config_dialog import get_active_key_id, list_api_keys
        active = get_active_key_id()
        keys = list_api_keys()
        name = next((k["name"] for k in keys if k["id"] == active), active)
        self._active_label.setText(f"● 当前活跃: {name}")

    def _on_key_combo_changed(self, idx: int):
        pass  # 只是展示，不自动切换

    def _on_set_active_key(self):
        from .config_dialog import set_active_key_id
        idx = self._key_combo.currentIndex()
        if 0 <= idx < len(self._key_ids):
            set_active_key_id(self._key_ids[idx])
            self._update_active_label()
            msg_info(self, "已切换", f"活跃 Key 已切换至: {self._key_combo.currentText()}")

    def _on_add_key(self):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QHBoxLayout, QPushButton
        from .config_dialog import add_api_key
        dlg = QDialog(self)
        dlg.setWindowTitle("添加 API Key")
        dlg.setFixedSize(400, 200)
        dlg.setStyleSheet("QDialog { background: #1E1E1E; color: #E0E0E0; }")
        lo = QVBoxLayout(dlg)
        lo.setSpacing(10)
        name_inp = QLineEdit()
        name_inp.setPlaceholderText("Key 名称 (如: 主账号)")
        name_inp.setStyleSheet("QLineEdit { padding: 6px 10px; background: #121212; color: #E0E0E0; border: 1px solid rgba(255,255,255,0.06); border-radius: 6px; }")
        lo.addWidget(QLabel("名称:"))
        lo.addWidget(name_inp)
        key_inp = QLineEdit()
        key_inp.setPlaceholderText("sk-...")
        key_inp.setEchoMode(QLineEdit.Password)
        key_inp.setStyleSheet("QLineEdit { padding: 6px 10px; background: #121212; color: #E0E0E0; border: 1px solid rgba(255,255,255,0.06); border-radius: 6px; }")
        lo.addWidget(QLabel("API Key:"))
        lo.addWidget(key_inp)
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton { padding: 6px 16px; border: 1px solid #333; border-radius: 6px; color: #888; }")
        cancel_btn.clicked.connect(dlg.reject)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet("QPushButton { padding: 6px 16px; background: #2979FF; color: white; border: none; border-radius: 6px; }")
        ok_btn.clicked.connect(dlg.accept)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        lo.addLayout(btn_row)
        if dlg.exec() == QDialog.Accepted:
            name = name_inp.text().strip()
            key = key_inp.text().strip()
            if not name or not key:
                msg_warning(self, "提示", "名称和 Key 不能为空")
                return
            key_id = name.lower().replace(" ", "_")
            add_api_key(key_id, name, key)
            self._refresh_key_list()
            msg_info(self, "成功", f'Key "{name}" 已添加')

    def _on_delete_key(self):
        from .config_dialog import remove_api_key, list_api_keys
        idx = self._key_combo.currentIndex()
        if idx < 0 or idx >= len(self._key_ids):
            return
        key_id = self._key_ids[idx]
        name = self._key_combo.currentText()
        keys = list_api_keys()
        if len(keys) <= 1:
            msg_warning(self, "提示", "至少保留一个 Key")
            return
        confirm = msg_ask(self, "确认删除", f'确定要删除 Key "{name}" 吗？')
        if confirm:
            remove_api_key(key_id)
            self._refresh_key_list()
            msg_info(self, "已删除", f'Key "{name}" 已删除')

    def _on_autostart_toggle(self, checked: int):
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                R"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE
            )
            if checked:
                venv_pw = str(Path(__file__).resolve().parent.parent / ".venv" / "Scripts" / "pythonw.exe")
                script = str(Path(__file__).resolve().parent.parent / "run.pyw")
                winreg.SetValueEx(key, "DeepSeekWatcher", 0, winreg.REG_SZ, f'"{venv_pw}" "{script}"')
            else:
                try:
                    winreg.DeleteValue(key, "DeepSeekWatcher")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            msg_warning(self, "提示", f"设置开机自启失败: {e}")


# ═══════════════════════════════════════════════════════════════════
#  DataPanel
# ═══════════════════════════════════════════════════════════════════

class DataPanel(QFrame):

    refresh_clicked = Signal()
    theme_changed = Signal(str)

    def __init__(self, store: DataStore, parent=None):
        super().__init__(parent)
        self._store = store
        self._drag_pos: QPoint | None = None
        self._title_bar: QFrame | None = None

        # 加载保存的主题
        theme_name = _load_theme_name()
        self._th: Theme = DAY if theme_name == "day" else NIGHT

        self.setWindowTitle("余额小猫")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(380, 480)
        self.setGraphicsEffect(_glow(28, "#00000060"))

        QApplication.instance().focusChanged.connect(self._on_focus_changed)

        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background: transparent;")

        self._main_page = QWidget()
        self._main_page.setStyleSheet("background: transparent;")
        self._build_main()
        self._stack.addWidget(self._main_page)

        self._settings_page = SettingsPage()
        self._settings_page.back_clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._stack.addWidget(self._settings_page)

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self._stack)

        # 应用初始主题
        self._apply_theme(self._th)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path.addRoundedRect(rect, 20, 20)
        g = QLinearGradient(0, 0, rect.width(), rect.height())
        g.setColorAt(0, QColor(self._th.bg0))
        g.setColorAt(1, QColor(self._th.bg1))
        p.fillPath(path, QBrush(g))
        p.setPen(QPen(QColor(self._th.border), 1))
        p.drawPath(path)
        p.end()

    def _card_style(self) -> str:
        t = self._th
        return f"background: {t.card}; border-radius: 16px; border: 1px solid {t.border};"

    # ── 主题 ──────────────────────────────────────────────────

    def _toggle_theme(self):
        th = DAY if self._th.name == "night" else NIGHT
        self._apply_theme(th)
        self._settings_page.set_theme(th)
        _save_theme_name(th.name)
        self.theme_changed.emit(th.name)

    def _apply_theme(self, th: Theme):
        self._th = th

        # 标题栏
        self._title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {th.text}; border: none;")
        # 标题栏按钮
        icon_color = th.accent if th.name == "day" else th.sec
        self._theme_btn.setIcon(qta.icon("fa5s.sun" if th.name == "night" else "fa5s.moon", color=icon_color))

        # 状态卡
        self._bal_num.setStyleSheet(f"font-size: 32px; font-weight: 700; color: {th.accent}; border: none;")
        self._bal_tag.setStyleSheet(f"font-size: 11px; color: {th.normal}; border: none;")
        for w in [self._bal_card, self._chart_card]:
            w.setStyleSheet(self._card_style())

        # 今日/本月
        for w in self.findChildren(QFrame):
            if w.property("role") == "mini_stat":
                w.setStyleSheet(f"background: rgba(255,255,255,0.04); border-radius: 10px; border: none;")
        for w in self.findChildren(QLabel):
            role = w.property("role")
            if role == "stat_val":
                w.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {th.text}; border: none;")
            elif role == "stat_label":
                w.setStyleSheet(f"font-size: 10px; color: {th.light}; border: none;")

        # 章节标题
        for w in self.findChildren(QLabel, "st"):
            w.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {th.sec}; "
                             "letter-spacing: 0.5px; border: none; margin-top: 2px;")

        # 图表容器
        self._chart_box.setStyleSheet("background: transparent; border: none;")

        # 底部栏
        self._combo.setStyleSheet(
            f"QComboBox {{ font-size: 10px; padding: 2px 6px; border-radius: 4px; "
            f"background: {th.bg0}; color: {th.sec}; border: 1px solid {th.border}; }}"
        )
        self._lastupd.setStyleSheet(f"font-size: 10px; color: {th.light}; border: none;")

        self._rerender_events()
        self.update()

    def _rerender_events(self):
        th = self._th
        evts = self._store.get_recent_events(30)
        if not evts:
            self._elabel.setText(
                f'<div style="color:{th.light};font-size:11px;text-align:center;'
                f'padding:30px 0;">暂无消耗记录</div>'
            )
            return
        h = '<div style="padding:4px 10px;"><table style="width:100%;border-collapse:collapse;">'
        for e in evts:
            try:
                ts = datetime.fromisoformat(e.timestamp).strftime("%H:%M")
            except Exception:
                ts = "--:--"
            h += (f'<tr><td style="color:{th.light};font-size:11px;font-weight:600;'
                  f'padding:4px 0;width:46px;">{ts}</td>'
                  f'<td style="color:{th.sec};font-size:11px;padding:4px 0;">API 调用</td>'
                  f'<td style="color:{th.accent};font-size:12px;font-weight:700;'
                  f'text-align:right;padding:4px 0;width:64px;">¥{e.amount:.2f}</td></tr>')
        h += "</table></div>"
        self._elabel.setText(h)

    # ── 构建主页面 ────────────────────────────────────────────

    def _build_main(self):
        root = QVBoxLayout(self._main_page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 标题栏
        self._title_bar = QFrame()
        self._title_bar.setFixedHeight(40)
        self._title_bar.setStyleSheet("background: transparent; border: none;")
        self._title_bar.mousePressEvent = self._title_mouse_press
        self._title_bar.mouseMoveEvent = self._title_mouse_move
        self._title_bar.mouseReleaseEvent = self._title_mouse_release

        tl = QHBoxLayout(self._title_bar)
        tl.setContentsMargins(16, 0, 8, 0)
        self._title = QLabel("余额小猫")
        self._title.setStyleSheet("font-size: 15px; font-weight: 700; color: #E0E0E0; border: none;")
        tl.addWidget(self._title)
        tl.addStretch()

        # 刷新按钮（点击变色反馈）
        self._refresh_btn = QPushButton()
        self._refresh_btn.setIcon(qta.icon("fa5s.sync-alt", color="#888"))
        self._refresh_btn.setFixedSize(32, 32)
        self._refresh_btn.setToolTip("刷新数据")
        self._refresh_btn.setStyleSheet(
            "QPushButton { border: none; border-radius: 16px; background: transparent; }"
            "QPushButton:hover { background: rgba(255,255,255,0.15); }"
            "QPushButton:pressed { background: rgba(59,130,246,0.3); }"
        )
        self._refresh_btn.clicked.connect(self._on_refresh_click)
        tl.addWidget(self._refresh_btn)

        # 充值跳转按钮
        self._topup_btn = QPushButton()
        self._topup_btn.setIcon(qta.icon("fa5s.shopping-cart", color="#888"))
        self._topup_btn.setFixedSize(32, 32)
        self._topup_btn.setToolTip("前往充值")
        self._topup_btn.setStyleSheet(
            "QPushButton { border: none; border-radius: 16px; background: transparent; }"
            "QPushButton:hover { background: rgba(255,255,255,0.1); }"
        )
        self._topup_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://platform.deepseek.com/top_up"))
        )
        tl.addWidget(self._topup_btn)

        # 主题切换按钮
        self._theme_btn = QPushButton()
        self._theme_btn.setIcon(qta.icon("fa5s.sun", color="#888"))
        self._theme_btn.setFixedSize(32, 32)
        self._theme_btn.setToolTip("切换主题")
        self._theme_btn.setStyleSheet(
            "QPushButton { border: none; border-radius: 16px; background: transparent; }"
            "QPushButton:hover { background: rgba(255,255,255,0.1); }"
        )
        self._theme_btn.clicked.connect(self._toggle_theme)
        tl.addWidget(self._theme_btn)

        # 导出数据按钮
        self._export_btn = QPushButton()
        self._export_btn.setIcon(qta.icon("fa5s.download", color="#888"))
        self._export_btn.setFixedSize(32, 32)
        self._export_btn.setToolTip("导出数据")
        self._export_btn.setStyleSheet(
            "QPushButton { border: none; border-radius: 16px; background: transparent; }"
            "QPushButton:hover { background: rgba(255,255,255,0.1); }"
        )
        self._export_btn.clicked.connect(self._on_export)
        tl.addWidget(self._export_btn)

        for icon_name, tip, cb in [
            ("fa5s.cog", "设置", self._show_settings),
            ("fa5s.times", "关闭", self.hide),
        ]:
            btn = QPushButton()
            btn.setIcon(qta.icon(icon_name, color="#888"))
            btn.setFixedSize(32, 32)
            btn.setToolTip(tip)
            btn.setStyleSheet(
                "QPushButton { border: none; border-radius: 16px; background: transparent; }"
                "QPushButton:hover { background: rgba(255,255,255,0.1); }"
            )
            btn.clicked.connect(cb)
            tl.addWidget(btn)
        root.addWidget(self._title_bar)

        # 滚动内容
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }"
                             "QScrollBar:vertical { width: 4px; background: transparent; }"
                             "QScrollBar::handle:vertical { background: #333; border-radius: 2px; }"
                             "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }")
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(16, 2, 16, 6)
        bl.setSpacing(8)

        # 余额卡片
        self._bal_card = QFrame()
        self._bal_card.setObjectName("balCard")
        self._bal_card.setStyleSheet(self._card_style())
        bcl = QVBoxLayout(self._bal_card)
        bcl.setContentsMargins(20, 12, 20, 12)
        bcl.setSpacing(4)
        self._bal_num = QLabel("¥--")
        self._bal_num.setStyleSheet("font-size: 32px; font-weight: 700; color: #2979FF; border: none;")
        bcl.addWidget(self._bal_num)
        bal_info = QHBoxLayout()
        bal_info.addWidget(QLabel("账户余额"))
        self._bal_tag = QLabel("● 可用")
        self._bal_tag.setStyleSheet("font-size: 11px; color: #00E676; border: none;")
        bal_info.addWidget(self._bal_tag)
        bal_info.addStretch()
        bcl.addLayout(bal_info)

        two = QHBoxLayout()
        two.setSpacing(10)
        self._today_box = self._mini_stat("", "当日消耗")
        self._month_box = self._mini_stat("", "本月消费")
        two.addWidget(self._today_box)
        two.addWidget(self._month_box)
        bcl.addLayout(two)
        bl.addWidget(self._bal_card)

        # 最近消耗
        st = QLabel("最近消耗")
        st.setObjectName("st")
        st.setStyleSheet("font-size: 11px; font-weight: 700; letter-spacing: 0.5px; border: none; margin-top: 2px;")
        bl.addWidget(st)

        self._scroll_events = QScrollArea()
        self._scroll_events.setObjectName("es")
        self._scroll_events.setWidgetResizable(True)
        self._scroll_events.setFixedHeight(80)
        self._scroll_events.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll_events.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll_events.setStyleSheet(
            f"QScrollArea#es {{ background: rgba(255,255,255,0.04); border-radius: 10px; "
            f"border: 1px solid rgba(255,255,255,0.05); }}"
            f"QScrollArea#es > QWidget {{ background: transparent; }}"
            f"QScrollBar:vertical {{ width: 4px; background: transparent; }}"
            f"QScrollBar::handle:vertical {{ background: #555; border-radius: 2px; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}"
        )
        self._elabel = QLabel()
        self._elabel.setTextFormat(Qt.RichText)
        self._elabel.setWordWrap(False)
        self._elabel.setStyleSheet("border: none; background: transparent;")
        self._scroll_events.setWidget(self._elabel)
        bl.addWidget(self._scroll_events)

        # 消耗趋势
        st2 = QLabel("消耗趋势")
        st2.setObjectName("st")
        st2.setStyleSheet("font-size: 11px; font-weight: 700; letter-spacing: 0.5px; border: none; margin-top: 2px;")
        bl.addWidget(st2)

        self._chart_card = QFrame()
        self._chart_card.setObjectName("chartCard")
        self._chart_card.setStyleSheet(self._card_style())
        ccl = QVBoxLayout(self._chart_card)
        ccl.setContentsMargins(12, 8, 12, 8)
        ccl.setSpacing(4)

        chart_header = QHBoxLayout()
        ct = QLabel("消耗趋势")
        ct.setStyleSheet("font-size: 12px; font-weight: 700; color: #E0E0E0; border: none;")
        chart_header.addWidget(ct)
        chart_header.addStretch()
        self._chart_total = QLabel("合计 --")
        self._chart_total.setStyleSheet("font-size: 10px; color: #888; border: none;")
        chart_header.addWidget(self._chart_total)
        ccl.addLayout(chart_header)

        self._chart_box = QFrame()
        self._chart_box.setMinimumHeight(170)
        self._chart_box.setStyleSheet("background: transparent; border: none;")
        ccl.addWidget(self._chart_box)
        bl.addWidget(self._chart_card)

        bl.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        # 底部栏（左对齐卡片，右对齐时间）
        footer = QFrame()
        footer.setFixedHeight(30)
        footer.setStyleSheet("background: rgba(255,255,255,0.03); border: none;")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(16, 0, 16, 0)
        fl.setSpacing(4)
        self._combo = QComboBox()
        self._combo.addItems(["1 分钟", "5 分钟", "15 分钟"])
        self._combo.setStyleSheet(
            f"QComboBox {{ font-size: 10px; padding: 2px 6px; border-radius: 4px; "
            f"background: #121212; color: #888; border: 1px solid rgba(255,255,255,0.06); }}"
        )
        fl.addWidget(self._combo)
        fl.addStretch()
        self._lastupd = QLabel("等待刷新")
        self._lastupd.setStyleSheet("font-size: 9px; color: #555; border: none;")
        fl.addWidget(self._lastupd)
        root.addWidget(footer)

    # ── 辅助构建 ──────────────────────────────────────────────

    def _mini_stat(self, icon: str, label: str) -> QFrame:
        c = QFrame()
        c.setProperty("role", "mini_stat")
        c.setStyleSheet("background: rgba(255,255,255,0.04); border-radius: 10px; border: none;")
        lo = QHBoxLayout(c)
        lo.setContentsMargins(10, 6, 10, 6)
        lo.setSpacing(6)
        if icon:
            ic = QLabel(icon)
            ic.setStyleSheet("font-size: 14px; border: none;")
            lo.addWidget(ic)
        vbox = QVBoxLayout()
        vbox.setSpacing(0)
        v = QLabel("¥--")
        v.setProperty("role", "stat_val")
        v.setStyleSheet("font-size: 14px; font-weight: 700; color: #E0E0E0; border: none;")
        vbox.addWidget(v)
        l = QLabel(label)
        l.setProperty("role", "stat_label")
        l.setStyleSheet("font-size: 9px; color: #666; border: none;")
        vbox.addWidget(l)
        lo.addLayout(vbox)
        return c

    # ── 窗口拖动 ──────────────────────────────────────────────

    def _title_mouse_press(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint()

    def _title_mouse_move(self, e):
        if self._drag_pos is not None:
            self.move(self.pos() + e.globalPosition().toPoint() - self._drag_pos)
            self._drag_pos = e.globalPosition().toPoint()

    def _title_mouse_release(self, e):
        self._drag_pos = None

    def _on_refresh_click(self):
        self._refresh_btn.setIcon(qta.icon("fa5s.sync-alt", color="#3B82F6"))
        QTimer.singleShot(500, lambda: self._refresh_btn.setIcon(
            qta.icon("fa5s.sync-alt", color="#888")))
        self.refresh_clicked.emit()

    def close(self):
        self.hide()

    def _on_focus_changed(self, old, new):
        if not self.isVisible():
            return
        if new is None:
            return
        w = new
        while w:
            if w is self:
                return
            w = w.parent()
        self.hide()

    def _show_settings(self):
        self._settings_page.set_theme(self._th)
        self._stack.setCurrentIndex(1)

    # ── 数据更新 ──────────────────────────────────────────────

    def _on_export(self):
        """导出消耗数据到 CSV."""
        path, _ = QFileDialog.getSaveFileName(
            self, "导出数据", "余额小猫_导出.csv", "CSV 文件 (*.csv)"
        )
        if path:
            self._store.export_to_csv(path)
            from .dialogs import msg_info
            msg_info(self, "导出成功", f"数据已导出到:\n{path}")

    def update_display(self, balance: float, currency: str, is_available: bool,
                       error_msg: str = ""):
        th = self._th
        self._bal_num.setText(f"¥{balance:.2f}")
        tag_color = th.normal if is_available else th.emerg
        self._bal_tag.setText("● 可用" if is_available else "⚠ 不足")
        self._bal_tag.setStyleSheet(f"font-size: 11px; color: {tag_color}; border: none;")

        tc = self._store.get_today_total()
        mc = sum(e.amount for e in self._store.get_recent_events(9999)
                 if datetime.fromisoformat(e.timestamp).month == datetime.now().month)
        for w in self._today_box.findChildren(QLabel):
            if w.property("role") == "stat_val":
                w.setText(f"¥{tc:.2f}")
        for w in self._month_box.findChildren(QLabel):
            if w.property("role") == "stat_val":
                w.setText(f"¥{mc:.2f}")

        self._rerender_events()

    def update_last_refresh(self, iso: str):
        try:
            t = datetime.fromisoformat(iso)
            self._lastupd.setText(f"上次 {t.strftime('%H:%M:%S')}")
        except Exception:
            self._lastupd.setText(f"上次 {iso}")

    def set_chart_widget(self, widget: QWidget):
        lo = self._chart_box.layout()
        if lo is None:
            lo = QVBoxLayout(self._chart_box)
            lo.setContentsMargins(0, 0, 0, 0)
        for i in range(lo.count()):
            item = lo.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()
        lo.addWidget(widget)

    def get_refresh_interval_sec(self) -> int:
        t = self._combo.currentText()
        if "1" in t:
            return 60
        elif "5" in t:
            return 300
        return 900
