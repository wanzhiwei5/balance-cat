"""配置管理模块测试 — 多 API Key 管理."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def setup_keys(isolate_config, mock_keyring):
    """每测试前重置配置."""
    cfg = isolate_config
    # 写入默认配置
    cfg._write_config({"api_keys": [{"id": "main", "name": "主账号"}], "active_key": "main"})
    cfg.add_api_key("main", "主账号", "sk-main-key")
    yield


class TestListKeys:
    def test_list_default(self, isolate_config):
        keys = isolate_config.list_api_keys()
        assert len(keys) == 1
        assert keys[0]["name"] == "主账号"

    def test_list_after_add(self, isolate_config):
        isolate_config.add_api_key("backup", "备用", "sk-backup-key")
        keys = isolate_config.list_api_keys()
        assert len(keys) == 2
        names = [k["name"] for k in keys]
        assert "主账号" in names
        assert "备用" in names


class TestActiveKey:
    def test_default_active(self, isolate_config):
        assert isolate_config.get_active_key_id() == "main"

    def test_set_active(self, isolate_config):
        isolate_config.add_api_key("backup", "备用", "sk-backup-key")
        isolate_config.set_active_key_id("backup")
        assert isolate_config.get_active_key_id() == "backup"

    def test_active_falls_back_to_first(self, isolate_config):
        isolate_config.set_active_key_id("nonexistent")
        # 不存在则回退到第一个
        assert isolate_config.get_active_key_id() == "main"


class TestAddKey:
    def test_add_and_load(self, isolate_config, mock_keyring):
        isolate_config.add_api_key("dev", "开发环境", "sk-dev-123")
        # keyring 中应有
        assert mock_keyring.get("deepseek-watcher:dev") == "sk-dev-123"
        # load 应返回
        assert isolate_config.load_api_key("dev") == "sk-dev-123"

    def test_add_overwrite(self, isolate_config, mock_keyring):
        isolate_config.add_api_key("main", "主账号(新)", "sk-new-key")
        keys = isolate_config.list_api_keys()
        main = [k for k in keys if k["id"] == "main"][0]
        assert main["name"] == "主账号(新)"
        assert mock_keyring.get("deepseek-watcher:main") == "sk-new-key"


class TestRemoveKey:
    def test_remove_key(self, isolate_config, mock_keyring):
        isolate_config.add_api_key("backup", "备用", "sk-backup")
        isolate_config.remove_api_key("backup")
        keys = isolate_config.list_api_keys()
        assert len(keys) == 1
        assert keys[0]["id"] == "main"
        assert "deepseek-watcher:backup" not in mock_keyring

    def test_remove_active_switches(self, isolate_config):
        isolate_config.add_api_key("backup", "备用", "sk-backup")
        isolate_config.set_active_key_id("backup")
        isolate_config.remove_api_key("backup")
        assert isolate_config.get_active_key_id() == "main"


class TestLoadSaveApiKey:
    def test_load_active_by_default(self, isolate_config, mock_keyring):
        assert isolate_config.load_api_key() == "sk-main-key"

    def test_load_specific(self, isolate_config, mock_keyring):
        isolate_config.add_api_key("alt", "备用", "sk-alt-key")
        assert isolate_config.load_api_key("alt") == "sk-alt-key"

    def test_save_compat(self, isolate_config, mock_keyring):
        # 兼容旧版：无 id 参数
        isolate_config.save_api_key("sk-compat")
        assert isolate_config.load_api_key("default") == "sk-compat"


class TestConfigPersistence:
    def test_persist_to_disk(self, isolate_config, mock_keyring):
        cfg = isolate_config
        cfg.add_api_key("dev", "开发", "sk-dev-key")
        cfg.set_active_key_id("dev")

        # 直接从文件读取验证持久化
        raw = json.loads(cfg.CONFIG_FILE.read_text("utf-8"))
        assert raw["active_key"] == "dev"
        assert len(raw["api_keys"]) == 2
        # 验证 keyring 也持久化了
        assert mock_keyring.get("deepseek-watcher:dev") == "sk-dev-key"
