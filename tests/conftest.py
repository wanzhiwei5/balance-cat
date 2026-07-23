"""pytest 公共 fixtures."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timedelta

import pytest


@pytest.fixture
def temp_dir():
    """返回一个临时目录，测试后自动清理."""
    with tempfile.TemporaryDirectory(prefix="dsw_test_") as d:
        yield Path(d)


@pytest.fixture
def store(temp_dir):
    """创建一个指向临时目录的 DataStore，内容为空."""
    # 动态导入：避免在未设置 QT_QPA_PLATFORM 时加载 Qt
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from store import DataStore
    ds = DataStore(data_dir=temp_dir)
    # 清空所有数据
    ds._snapshots = []
    ds._events = []
    ds._model_usage = {}
    return ds


@pytest.fixture
def store_with_data(store):
    """预填充数据的 DataStore（余额递减产生事件）."""
    store.add_snapshot(100.0, "CNY")
    store.add_snapshot(95.0, "CNY")
    store.add_snapshot(90.0, "CNY")
    store.add_snapshot(85.0, "CNY")
    store.add_snapshot(80.0, "CNY")
    # 给事件打上不同日期标记以便测试每日统计
    from src.store import ConsumptionEvent
    from datetime import timedelta
    now = datetime.now()
    if len(store._events) >= 2:
        store._events[-1].timestamp = (now - timedelta(days=1)).isoformat()
        store._events[-2].timestamp = (now - timedelta(days=2)).isoformat()
    return store


@pytest.fixture
def isolate_config(temp_dir):
    """将配置隔离到临时目录."""
    from importlib import reload
    import src.config_dialog as cfg
    # 备份原 CONFIG_FILE
    orig = cfg.CONFIG_FILE
    cfg.CONFIG_FILE = temp_dir / "config.json"
    yield cfg
    cfg.CONFIG_FILE = orig


@pytest.fixture
def mock_keyring(mocker):
    """模拟 keyring 以避免依赖系统凭据存储."""
    fake_store: dict[str, str] = {}

    def mock_get_password(service, username):
        return fake_store.get(f"{service}:{username}")

    def mock_set_password(service, username, password):
        fake_store[f"{service}:{username}"] = password

    def mock_delete_password(service, username):
        fake_store.pop(f"{service}:{username}", None)

    mocker.patch("keyring.get_password", side_effect=mock_get_password)
    mocker.patch("keyring.set_password", side_effect=mock_set_password)
    mocker.patch("keyring.delete_password", side_effect=mock_delete_password)
    return fake_store
