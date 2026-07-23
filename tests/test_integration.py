"""集成测试 — 数据流全链路."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

import pytest

# Qt offscreen
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class TestStoreToChartFlow:
    """Store → Chart 数据流."""

    def test_chart_reflects_store_data(self):
        """Chart 的数据应与 Store 的消耗事件一致."""
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(sys.argv)

        import tempfile
        from src.store import DataStore
        from src.chart import TrendChart

        with tempfile.TemporaryDirectory() as d:
            ds = DataStore(data_dir=Path(d))
            chart = TrendChart(ds)

            # 添加一些数据
            now = datetime.now()
            for i in range(7):
                ts = (now - timedelta(days=i)).isoformat()
                ds._events.append(
                    type("E", (), {
                        "timestamp": ts,
                        "amount": float(i + 1) * 2,
                        "balance_after": 100.0 - (i + 1) * 2
                    })()
                )

            chart.refresh()
            assert chart.total > 0
            # 7 天的总和 = 2+4+6+8+10+12+14 = 56
            assert chart.total == 56.0


class TestConfigToApiFlow:
    """Config → API Key 加载流程."""

    def test_active_key_used_by_default(self, isolate_config, mock_keyring):
        """load_api_key() 无参应返回活跃 key."""
        cfg = isolate_config
        cfg.add_api_key("dev", "开发", "sk-dev-123")
        cfg.set_active_key_id("dev")
        assert cfg.load_api_key() == "sk-dev-123"

    def test_switch_key_changes_loaded_key(self, isolate_config, mock_keyring):
        cfg = isolate_config
        cfg.add_api_key("a", "A", "sk-a-key")
        cfg.add_api_key("b", "B", "sk-b-key")

        cfg.set_active_key_id("a")
        assert cfg.load_api_key() == "sk-a-key"

        cfg.set_active_key_id("b")
        assert cfg.load_api_key() == "sk-b-key"


class TestExportDataFlow:
    """Store → CSV 导出全流程."""

    def test_export_contains_all_sections(self, store_with_data, temp_dir):
        path = temp_dir / "export.csv"
        store_with_data.export_to_csv(path)
        content = path.read_text(encoding="utf-8-sig")
        assert "余额小猫" in content
        assert "消耗记录" in content
        assert "余额快照" in content
        assert "当前余额" in content

    def test_export_roundtrip_values(self, store, temp_dir):
        """导出后再读回应匹配."""
        store.add_snapshot(100.0)
        store.add_snapshot(95.0)

        path = temp_dir / "export.csv"
        store.export_to_csv(path)

        content = path.read_text(encoding="utf-8-sig")
        # 消耗 5.0
        assert "5.00" in content


class TestSnapshotEventChain:
    """快照→事件链."""

    def test_multiple_consumptions(self, store):
        """多次消耗产生多个事件."""
        store.add_snapshot(100.0)
        assert len(store._events) == 0

        store.add_snapshot(97.0)  # -3
        assert len(store._events) == 1
        assert store._events[-1].amount == 3.0

        store.add_snapshot(94.5)  # -2.5
        assert len(store._events) == 2
        assert store._events[-1].amount == 2.5

        store.add_snapshot(99.0)  # 充值
        assert len(store._events) == 2  # 不产生事件

    def test_recharge_interleaved(self, store):
        """充值穿插在消耗中不影响后续消耗检测."""
        store.add_snapshot(100.0)
        store.add_snapshot(90.0)   # 事件1: -10
        store.add_snapshot(200.0)  # 充值
        store.add_snapshot(195.0)  # 事件2: -5

        assert len(store._events) == 2
        assert store._events[-1].amount == 5.0

    def test_30_day_retention(self, store):
        """超过 30 天的快照应被清理."""
        from datetime import date
        # 添加 40 天前的快照
        old_dt = datetime.now() - timedelta(days=40)
        store._snapshots = []
        store._events = []
        store.add_snapshot(100.0)  # 今天的

        # 手工注入一条 40 天前的
        from src.store import BalanceSnapshot
        store._snapshots.insert(0, BalanceSnapshot(
            timestamp=(datetime.now() - timedelta(days=40)).isoformat(),
            total_balance=200.0
        ))
        # 再 add_snapshot 触发裁剪
        store.add_snapshot(98.0)

        dates = [datetime.fromisoformat(s.timestamp).date()
                 for s in store._snapshots]
        from datetime import date as d
        cutoff = d.today() - timedelta(days=30)
        assert all(dt >= cutoff for dt in dates)
