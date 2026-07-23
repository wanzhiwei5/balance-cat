"""API 客户端测试 — 模拟 HTTP 请求."""

from __future__ import annotations

import pytest


class TestBalanceInfo:
    def test_from_json(self):
        from src.api import BalanceInfo
        data = {
            "balance_infos": [{
                "total_balance": "100.50",
                "granted_balance": "50.25",
                "topped_up_balance": "50.25",
                "currency": "CNY",
            }],
            "is_available": True,
        }
        bi = BalanceInfo.from_json(data)
        assert bi.total_balance == 100.50
        assert bi.granted_balance == 50.25
        assert bi.topped_up_balance == 50.25
        assert bi.currency == "CNY"
        assert bi.is_available is True


class TestApiError:
    def test_create(self):
        from src.api import ApiError
        err = ApiError(401, "Invalid API Key")
        assert err.status_code == 401
        assert err.message == "Invalid API Key"

    def test_str(self):
        from src.api import ApiError
        err = ApiError(403, "Forbidden")
        assert "[403]" in str(err)


class TestApiClient:
    def test_fetch_balance_success(self, mocker):
        from src.api import ApiClient
        # Mock httpx.Client at the class level so it never makes real requests
        mock_httpx = mocker.patch("src.api.httpx.Client")
        mock_instance = mock_httpx.return_value
        mock_response = mocker.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "balance_infos": [{
                "total_balance": "200.00",
                "granted_balance": "100.00",
                "topped_up_balance": "100.00",
                "currency": "CNY",
            }],
            "is_available": True,
        }
        mock_instance.get.return_value = mock_response

        client = ApiClient("sk-test-key")
        bal = client.fetch_balance()
        assert bal.total_balance == 200.0
        assert bal.is_available is True

    def test_fetch_balance_http_error(self, mocker):
        from src.api import ApiClient, ApiError
        mock_httpx = mocker.patch("src.api.httpx.Client")
        mock_instance = mock_httpx.return_value
        mock_response = mocker.MagicMock()
        mock_response.status_code = 401
        mock_response.text = "invalid key"
        mock_instance.get.return_value = mock_response

        client = ApiClient("sk-bad-key")
        with pytest.raises(ApiError) as exc:
            client.fetch_balance()
        assert exc.value.status_code == 401

    def test_close(self, mocker):
        from src.api import ApiClient
        mock_httpx = mocker.patch("src.api.httpx.Client")
        mock_instance = mock_httpx.return_value
        client = ApiClient("sk-test-key")
        client.close()
        mock_instance.close.assert_called_once()


class TestPricingConstants:
    def test_pricing_structure(self):
        from src.api import PRICING
        assert "deepseek-v4-flash" in PRICING
        assert "deepseek-v4-pro" in PRICING
        flash = PRICING["deepseek-v4-flash"]
        assert flash["input_cache_hit"] == 0.0028
        assert flash["output"] == 0.28
