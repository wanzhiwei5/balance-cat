"""设置对话框 — API Key + Token + 开机自启."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QVBoxLayout,
)

import keyring
from .dialogs import msg_warning

SERVICE_NAME = "deepseek-watcher"
KEY_API_KEY = "api_key"
KEY_TOKEN = "token"


CONFIG_FILE = Path.home() / ".deepseek-watcher" / "config.json"


def _read_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text("utf-8"))
    except Exception:
        return {}


def _write_config(cfg: dict):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), "utf-8")


def list_api_keys() -> list[dict]:
    """返回 [{id, name}, ...]."""
    _migrate_old_key()
    cfg = _read_config()
    return cfg.get("api_keys", [{"id": "default", "name": "默认 Key"}])


def get_active_key_id() -> str:
    _migrate_old_key()
    cfg = _read_config()
    keys = cfg.get("api_keys", [])
    active = cfg.get("active_key", "")
    if active and any(k["id"] == active for k in keys):
        return active
    return keys[0]["id"] if keys else "default"


def set_active_key_id(key_id: str):
    cfg = _read_config()
    cfg["active_key"] = key_id
    _write_config(cfg)


def add_api_key(key_id: str, name: str, key: str):
    """添加一个 API Key 并存入 keyring."""
    cfg = _read_config()
    keys = cfg.get("api_keys", [])
    # 替换同 id 或追加
    for i, k in enumerate(keys):
        if k["id"] == key_id:
            keys[i]["name"] = name
            break
    else:
        keys.append({"id": key_id, "name": name})
    cfg["api_keys"] = keys
    _write_config(cfg)
    keyring.set_password(SERVICE_NAME, key_id, key)


def remove_api_key(key_id: str):
    """删除指定 API Key."""
    cfg = _read_config()
    keys = cfg.get("api_keys", [])
    cfg["api_keys"] = [k for k in keys if k["id"] != key_id]
    # 如果删除了活跃 key，切到第一个
    if cfg.get("active_key") == key_id:
        remaining = cfg["api_keys"]
        cfg["active_key"] = remaining[0]["id"] if remaining else ""
    _write_config(cfg)
    try:
        keyring.delete_password(SERVICE_NAME, key_id)
    except Exception:
        pass


def _migrate_old_key():
    """将旧版单 key (api_key) 迁移到新版多 key 系统."""
    try:
        old_key = keyring.get_password(SERVICE_NAME, "api_key")
    except Exception:
        old_key = None
    if not old_key:
        return
    cfg = _read_config()
    keys = cfg.get("api_keys", [])
    if any(k["id"] == "default" for k in keys):
        return
    try:
        existing = keyring.get_password(SERVICE_NAME, "default")
    except Exception:
        existing = None
    if existing:
        return
    if not keys:
        cfg["api_keys"] = [{"id": "default", "name": "默认 Key"}]
        cfg["active_key"] = "default"
        _write_config(cfg)
    keyring.set_password(SERVICE_NAME, "default", old_key)
    try:
        keyring.delete_password(SERVICE_NAME, "api_key")
    except Exception:
        pass


def load_api_key(key_id: str | None = None) -> str:
    """加载指定 Key 的密钥；不指定则加载当前活跃 Key."""
    _migrate_old_key()
    if key_id is None:
        key_id = get_active_key_id()
    try:
        return keyring.get_password(SERVICE_NAME, key_id) or ""
    except Exception:
        return ""


def save_api_key(key: str, key_id: str | None = None, name: str | None = None):
    """保存 API Key（兼容旧版单 key 调用）."""
    if key_id is None:
        key_id = "default"
    if name is None:
        name = "默认 Key"
    add_api_key(key_id, name, key)


def load_token() -> str:
    try:
        return keyring.get_password(SERVICE_NAME, KEY_TOKEN) or ""
    except Exception:
        return ""


def save_token(tok: str):
    if tok:
        keyring.set_password(SERVICE_NAME, KEY_TOKEN, tok)
    else:
        try:
            keyring.delete_password(SERVICE_NAME, KEY_TOKEN)
        except Exception:
            pass


def is_autostart_enabled() -> bool:
    """检查开机自启 .bat 是否存在."""
    bat = Path(os.environ["APPDATA"]) / R"Microsoft\Windows\Start Menu\Programs\Startup\DeepSeekWatcher.bat"
    return bat.exists()


def set_autostart(enabled: bool):
    """创建/删除启动文件夹中的 .bat."""
    startup = Path(os.environ["APPDATA"]) / R"Microsoft\Windows\Start Menu\Programs\Startup"
    bat_path = startup / "DeepSeekWatcher.bat"
    if enabled:
        venv_pw = Path(sys.executable).parent / "pythonw.exe"
        wdir = Path(__file__).resolve().parent.parent
        content = (
            f'@echo off\n'
            f'cd /d "{wdir}"\n'
            f'start /b "" "{venv_pw}" -m src.main\n'
        )
        bat_path.write_text(content, encoding="utf-8")
    else:
        if bat_path.exists():
            bat_path.unlink()


class ConfigDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("DeepSeek 监控 — 设置")
        self.setFixedSize(440, 340)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._api_key = load_api_key()
        self._token = load_token()

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 16, 20, 16)

        title = QLabel("⚙ DeepSeek 用量监控 — 设置")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #1A1A2E;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(8)

        # API Key
        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("sk-...")
        self.key_edit.setEchoMode(QLineEdit.Password)
        if self._api_key:
            self.key_edit.setText(self._api_key)
        self.key_edit.setStyleSheet("font-size: 13px; padding: 6px 10px; border: 1px solid #CCC; border-radius: 4px;")
        form.addRow("API Key:", self.key_edit)

        self.show_btn = QPushButton("👁")
        self.show_btn.setFixedSize(30, 28)
        self.show_btn.setCheckable(True)
        self.show_btn.clicked.connect(lambda c: self.key_edit.setEchoMode(QLineEdit.Normal if c else QLineEdit.Password))
        form.addRow("", self.show_btn)

        # Token（用于同步用量数据）
        self.token_edit = QLineEdit()
        self.token_edit.setPlaceholderText("（可选）DeepSeek 查询 Token")
        self.token_edit.setEchoMode(QLineEdit.Password)
        if self._token:
            self.token_edit.setText(self._token)
        self.token_edit.setStyleSheet("font-size: 13px; padding: 6px 10px; border: 1px solid #CCC; border-radius: 4px;")
        form.addRow("Token:", self.token_edit)

        self.show_token_btn = QPushButton("👁")
        self.show_token_btn.setFixedSize(30, 28)
        self.show_token_btn.setCheckable(True)
        self.show_token_btn.clicked.connect(lambda c: self.token_edit.setEchoMode(QLineEdit.Normal if c else QLineEdit.Password))
        form.addRow("", self.show_token_btn)

        # 开机自启
        self.autostart_cb = QCheckBox("开机自动启动")
        self.autostart_cb.setChecked(is_autostart_enabled())
        self.autostart_cb.setStyleSheet("font-size: 12px;")
        form.addRow("", self.autostart_cb)

        layout.addLayout(form)
        layout.addStretch()

        # 按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("padding: 6px 20px; border: 1px solid #CCC; border-radius: 4px; background: white;")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存")
        save_btn.setStyleSheet("padding: 6px 20px; border: none; border-radius: 4px; background: #4F86E0; color: white; font-weight: bold;")
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _on_save(self):
        key = self.key_edit.text().strip()
        if not key:
            msg_warning(self, "提示", "请输入 API Key")
            return
        save_api_key(key)
        save_token(self.token_edit.text().strip())
        try:
            set_autostart(self.autostart_cb.isChecked())
        except Exception as e:
            msg_warning(self, "提示", f"设置开机自启失败: {e}")
        self._api_key = key
        self.accept()

    def get_api_key(self) -> str:
        return self._api_key
