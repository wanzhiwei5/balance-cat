"""DeepSeek API 客户端 — 余额查询 & 定价常量."""

from __future__ import annotations

import httpx

BASE_URL = "https://api.deepseek.com"
TOPUP_URL = "https://platform.deepseek.com/top_up"

# ── 模型定价（每 1M tokens，单位 USD） ──────────────────────────────
PRICING = {
    "deepseek-v4-flash": {
        "input_cache_hit": 0.0028,
        "input_cache_miss": 0.14,
        "output": 0.28,
    },
    "deepseek-v4-pro": {
        "input_cache_hit": 0.003625,
        "input_cache_miss": 0.435,
        "output": 0.87,
    },
}


class BalanceInfo:
    """余额查询返回."""

    def __init__(self, *, total_balance: float, granted_balance: float,
                 topped_up_balance: float, currency: str, is_available: bool):
        self.total_balance = total_balance
        self.granted_balance = granted_balance
        self.topped_up_balance = topped_up_balance
        self.currency = currency
        self.is_available = is_available

    @classmethod
    def from_json(cls, data: dict) -> BalanceInfo:
        bi = data["balance_infos"][0]
        return cls(
            total_balance=float(bi["total_balance"]),
            granted_balance=float(bi["granted_balance"]),
            topped_up_balance=float(bi["topped_up_balance"]),
            currency=bi["currency"],
            is_available=data["is_available"],
        )


class ApiError(Exception):
    """API 调用异常，含状态码与消息."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"[{status_code}] {message}")


class ApiClient:
    """DeepSeek API 客户端."""

    def __init__(self, api_key: str, timeout: float = 10.0):
        self._api_key = api_key
        self._client = httpx.Client(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    def fetch_balance(self) -> BalanceInfo:
        """GET /user/balance → 返回账户余额信息."""
        resp = self._client.get("/user/balance")
        if resp.status_code != 200:
            raise ApiError(resp.status_code, resp.text)
        return BalanceInfo.from_json(resp.json())

    def close(self):
        self._client.close()
