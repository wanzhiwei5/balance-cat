"""测试所有模块能否正常导入."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# 确保 src 在 sys.path 中
SRC = str(Path(__file__).resolve().parent.parent / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

# Qt 需要 offscreen 平台
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# 预先创建 QApplication 供所有 GUI 测试共享
from PySide6.QtWidgets import QApplication
_app = QApplication.instance() or QApplication(sys.argv)


def test_import_themes():
    import src.themes as m
    assert m.NIGHT.label == "🌙"
    assert m.DAY.label == "☀️"


def test_import_api():
    import src.api as m
    assert m.BASE_URL == "https://api.deepseek.com"
    assert hasattr(m, "TOPUP_URL")
    assert m.PRICING
    bi = m.BalanceInfo.from_json({
        "balance_infos": [{"total_balance": "100", "granted_balance": "50",
                           "topped_up_balance": "50", "currency": "CNY"}],
        "is_available": True,
    })
    assert bi.total_balance == 100.0


def test_import_store():
    import src.store as m
    from dataclasses import asdict
    snap = m.BalanceSnapshot(timestamp="2024-01-01", total_balance=50.0)
    assert asdict(snap)["total_balance"] == 50.0


def test_import_dialogs():
    import src.dialogs as m
    assert callable(m.msg_warning)
    assert callable(m.msg_info)
    assert callable(m.msg_critical)
    assert callable(m.msg_ask)


def test_import_config_dialog():
    import src.config_dialog as m
    assert callable(m.load_api_key)
    assert callable(m.save_api_key)
    assert callable(m.list_api_keys)
    assert callable(m.add_api_key)
    assert callable(m.remove_api_key)
    assert callable(m.get_active_key_id)


def test_import_chart():
    import src.chart as m
    from src.store import DataStore
    with tempfile.TemporaryDirectory() as d:
        ds = DataStore(data_dir=Path(d))
        chart = m.TrendChart(ds)
        assert chart is not None
        assert hasattr(chart, "total")


def test_import_main():
    import src.main as m
    assert callable(m.main)
    assert hasattr(m, "DeepSeekWatcher")


def test_import_panel():
    import src.panel as m
    from src.store import DataStore
    with tempfile.TemporaryDirectory() as d:
        ds = DataStore(data_dir=Path(d))
        panel = m.DataPanel(ds)
        assert panel is not None
