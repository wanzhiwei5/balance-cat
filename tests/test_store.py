"""Store 模块全面测试."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest


class TestBalanceSnapshot:
    """BalanceSnapshot 数据类."""

    def test_create(self):
        from src.store import BalanceSnapshot
        s = BalanceSnapshot(timestamp="2024-06-01T12:00:00", total_balance=100.0)
        assert s.total_balance == 100.0
        assert s.currency == "CNY"

    def test_default_currency(self):
        from src.store import BalanceSnapshot
        s = BalanceSnapshot(timestamp="2024-01-01", total_balance=50.0)
        assert s.currency == "CNY"


class TestConsumptionEvent:
    """ConsumptionEvent 数据类."""

    def test_create(self):
        from src.store import ConsumptionEvent
        e = ConsumptionEvent(timestamp="2024-06-01T12:00:00", amount=5.0, balance_after=95.0)
        assert e.amount == 5.0


class TestDataStoreBasics:
    """DataStore 基本操作."""

    def test_empty_store(self, store):
        assert store.get_last_balance() == 0.0
        assert store.get_recent_events(10) == []
        assert store.get_today_total() == 0.0

    def test_add_snapshot_first(self, store):
        store.add_snapshot(100.0)
        assert store.get_last_balance() == 100.0
        assert len(store._snapshots) == 1
        assert len(store._events) == 0  # 第一个快照不产生事件

    def test_add_snapshot_with_consumption(self, store):
        store.add_snapshot(100.0)
        store.add_snapshot(95.0)  # 消耗 5
        assert store.get_last_balance() == 95.0
        assert len(store._events) == 1
        assert store._events[0].amount == 5.0

    def test_add_snapshot_no_event_on_increase(self, store):
        """余额增加（充值）不应产生消耗事件."""
        store.add_snapshot(50.0)
        store.add_snapshot(100.0)  # 充值
        assert len(store._events) == 0

    def test_add_snapshot_ignores_large_drop(self, store):
        """大于50的下降视为数据断层，不产生事件."""
        store.add_snapshot(100.0)
        store.add_snapshot(30.0)  # 下降 70 > 50
        assert len(store._events) == 0

    def test_today_total(self, store):
        store.add_snapshot(100.0)
        store.add_snapshot(98.0)  # 今日消耗 2
        assert store.get_today_total() == 2.0

    def test_get_recent_events_order(self, store):
        store.add_snapshot(100.0)
        store.add_snapshot(90.0)  # event 1: 10
        store.add_snapshot(85.0)  # event 2: 5
        recent = store.get_recent_events(5)
        assert len(recent) == 2
        assert recent[0].amount == 5.0   # 最新的在前
        assert recent[1].amount == 10.0


class TestDataStoreDailyStats:
    """每日统计."""

    def test_daily_stats_empty(self, store):
        stats = store._daily_stats(7)
        assert len(stats) == 7
        assert all(v[1] == 0.0 for v in stats)

    def test_daily_stats_aggregates(self, store):
        """近7天每天应有聚合值."""
        now = datetime.now()
        # 一天内两次消耗
        store._snapshots = []  # 清空
        store._events = []
        # 手工添加事件
        from src.store import ConsumptionEvent
        for i in range(7):
            ts = (now - timedelta(days=i)).isoformat()
            store._events.append(ConsumptionEvent(
                timestamp=ts, amount=float(i + 1), balance_after=100 - i - 1))
        stats = store._daily_stats(7)
        assert len(stats) == 7
        # 第0天（最远）应该是 7，第6天（今天）应该是 1
        assert stats[0][1] == 7.0  # 7 天前
        assert stats[6][1] == 1.0  # 今天


class TestDataStoreEstimatedDays:
    """预估天数."""

    def test_no_data(self, store):
        d_avg, d_peak = store.get_estimated_days()
        assert d_avg == 0.0
        assert d_peak == 0.0

    def test_with_data(self, store_with_data):
        d_avg, d_peak = store_with_data.get_estimated_days()
        assert d_avg > 0
        assert d_peak > 0


class TestDataStoreBalanceStatus:
    """余额状态标签."""

    def test_empty(self, store):
        tag, color, bal = store.get_balance_status()
        assert tag == "紧急"
        assert bal == 0.0

    def test_normal(self, store_with_data):
        tag, _, bal = store_with_data.get_balance_status()
        assert tag != "紧急"  # 不应该显示"紧急"
        assert bal > 0


class TestDataStoreExport:
    """CSV 导出."""

    def test_export_empty(self, store, temp_dir):
        path = temp_dir / "export.csv"
        store.export_to_csv(path)
        assert path.exists()
        content = path.read_text(encoding="utf-8-sig")
        assert "余额小猫" in content
        assert "暂无消耗记录" in content

    def test_export_with_data(self, store_with_data, temp_dir):
        path = temp_dir / "export.csv"
        store_with_data.export_to_csv(path)
        content = path.read_text(encoding="utf-8-sig")
        assert "消耗记录" in content
        assert "余额快照" in content
        assert "¥" in content


class TestDataStorePersistence:
    """持久化."""

    def test_save_and_load(self, temp_dir):
        from src.store import DataStore
        # 写入
        ds1 = DataStore(data_dir=temp_dir)
        ds1.add_snapshot(100.0)
        ds1.add_snapshot(95.0)
        # 新实例读取
        ds2 = DataStore(data_dir=temp_dir)
        assert ds2.get_last_balance() == 95.0
        assert len(ds2._events) == 1
        assert ds2._events[0].amount == 5.0
