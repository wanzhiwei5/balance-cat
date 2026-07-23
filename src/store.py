"""本地数据持久化 — 余额快照 + 消耗事件 + 预估天数."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, asdict, field
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional


@dataclass
class BalanceSnapshot:
    """单次余额快照."""
    timestamp: str
    total_balance: float
    currency: str = "CNY"


@dataclass
class ConsumptionEvent:
    """单次消耗事件（由相邻快照余额下降产生）."""
    timestamp: str       # ISO-8601
    amount: float        # 本次消耗金额
    balance_after: float # 消耗后余额


@dataclass
class ModelUsage:
    """模型级累计用量."""
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    requests: int = 0


class DataStore:
    """持久化存储：余额快照 → 衍生消耗事件 + 预估天数."""

    def __init__(self, data_dir: Optional[Path] = None):
        self._dir = data_dir or Path.home() / ".deepseek-watcher"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._snapshots_path = self._dir / "snapshots.json"
        self._events_path = self._dir / "events.json"
        self._usage_path = self._dir / "usage.json"

        self._snapshots: list[BalanceSnapshot] = []
        self._events: list[ConsumptionEvent] = []
        self._model_usage: dict[str, ModelUsage] = {}
        self._load()

    # ── 快照 → 事件 ─────────────────────────────────────────────

    def add_snapshot(self, balance: float, currency: str = "CNY"):
        """追加余额快照；若比上一条减少，自动生成消耗事件."""
        now_ts = datetime.now().isoformat()
        snap = BalanceSnapshot(timestamp=now_ts, total_balance=balance, currency=currency)
        self._snapshots.append(snap)

        # 对比上一条快照，产生事件
        if len(self._snapshots) >= 2:
            prev = self._snapshots[-2].total_balance
            diff = prev - balance
            if 0 < diff <= 50:  # 合理消耗（排除充值/数据断层）
                evt = ConsumptionEvent(timestamp=now_ts, amount=round(diff, 2),
                                       balance_after=balance)
                self._events.append(evt)

        # 保留 30 天
        cutoff = date.today() - timedelta(days=30)
        self._snapshots = [
            s for s in self._snapshots
            if datetime.fromisoformat(s.timestamp).date() >= cutoff
        ]
        self._events = [
            e for e in self._events
            if datetime.fromisoformat(e.timestamp).date() >= cutoff
        ]
        self._save()

    # ── 余额状态 ───────────────────────────────────────────────

    def get_last_balance(self) -> float:
        if not self._snapshots:
            return 0.0
        return self._snapshots[-1].total_balance

    def _daily_stats(self, days: int = 7) -> list[tuple[str, float]]:
        """返回近 N 天每天的消耗额 [(date, ¥), ...]."""
        today = date.today()
        result: list[tuple[str, float]] = []
        for i in range(days - 1, -1, -1):
            d = today - timedelta(days=i)
            ds = d.isoformat()
            total = sum(
                e.amount for e in self._events
                if datetime.fromisoformat(e.timestamp).date().isoformat() == ds
            )
            result.append((ds, round(total, 2)))
        return result

    def get_balance_status(self) -> tuple[str, str, float]:
        """返回 (状态标签, 颜色hex, 余额)."""
        balance = self.get_last_balance()
        if balance <= 0:
            return "紧急", "#EF4444", balance

        # 计算日均消耗（去掉零值日）
        daily = self._daily_stats(7)
        non_zero = [v for _, v in daily if v > 0]
        avg_daily = sum(non_zero) / len(non_zero) if non_zero else 0

        if avg_daily <= 0:
            return "正常", "#34D399", balance

        days_left = balance / avg_daily
        if days_left > 30:
            return "正常", "#34D399", balance
        elif days_left > 7:
            return "偏低", "#FBBF24", balance
        else:
            return "紧急", "#EF4444", balance

    def get_estimated_days(self) -> tuple[float, float]:
        """返回 (按日均预估天数, 按峰值日预估天数).

        跳过零消耗日，只算有调用的日子.
        """
        daily = self._daily_stats(30)
        non_zero = [v for _, v in daily if v > 0]
        balance = self.get_last_balance()
        if not non_zero or balance <= 0:
            return 0.0, 0.0

        avg = sum(non_zero) / len(non_zero)
        peak = max(non_zero)
        return (round(balance / avg, 1), round(balance / peak, 1)) if avg > 0 else (0, 0)

    # ── 最近消耗事件 ───────────────────────────────────────────

    def get_recent_events(self, n: int = 10) -> list[ConsumptionEvent]:
        """返回最近 N 条消耗事件."""
        return list(reversed(self._events[-n:]))

    # ── 有效消耗日期（给趋势图） ────────────────────────────────

    def get_effective_days(self) -> list[tuple[str, float]]:
        """返回有消耗数据的日期列表 [(date, ¥), ...]，按时间升序.

        只有消耗 >0 的天才会出现，零值基线跳过.
        """
        daily = self._daily_stats(30)
        return [(d, v) for d, v in daily if v > 0]

    def get_today_total(self) -> float:
        today = date.today().isoformat()
        return round(sum(
            e.amount for e in self._events
            if datetime.fromisoformat(e.timestamp).date().isoformat() == today
        ), 2)

    # ── 模型用量 ───────────────────────────────────────────────

    def record_model_usage(self, model: str, prompt_tokens: int,
                           completion_tokens: int):
        if model not in self._model_usage:
            self._model_usage[model] = ModelUsage(model=model)
        mu = self._model_usage[model]
        mu.prompt_tokens += prompt_tokens
        mu.completion_tokens += completion_tokens
        mu.requests += 1
        self._save()

    def get_model_usage(self) -> dict[str, ModelUsage]:
        return dict(self._model_usage)

    # ── 持久化 ───────────────────────────────────────────────────

    def _load(self):
        for path in (self._snapshots_path, self._events_path, self._usage_path):
            if path.exists():
                raw = json.loads(path.read_text("utf-8"))
                if path == self._snapshots_path:
                    self._snapshots = [BalanceSnapshot(**s) for s in raw]
                elif path == self._events_path:
                    self._events = [ConsumptionEvent(**e) for e in raw]
                else:
                    self._model_usage = {k: ModelUsage(**v) for k, v in raw.items()}

    def export_to_csv(self, path: str | Path):
        """导出消耗事件和余额快照到 CSV 文件."""
        import csv
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['余额小猫 - 数据导出'])
            w.writerow(['导出时间', datetime.now().isoformat()])
            w.writerow(['当前余额', f'¥{self.get_last_balance():.2f}'])
            w.writerow([])
            w.writerow(['--- 消耗记录 ---'])
            if self._events:
                w.writerow(['时间', '消耗金额', '消耗后余额'])
                for e in reversed(self._events):
                    w.writerow([e.timestamp, f'¥{e.amount:.2f}', f'¥{e.balance_after:.2f}'])
            else:
                w.writerow(['暂无消耗记录'])
            w.writerow([])
            w.writerow(['--- 余额快照 ---'])
            if self._snapshots:
                w.writerow(['时间', '总余额', '货币'])
                for s in self._snapshots:
                    w.writerow([s.timestamp, f'¥{s.total_balance:.2f}', s.currency])
            else:
                w.writerow(['暂无快照数据'])

    def _save(self):
        self._snapshots_path.write_text(
            json.dumps([asdict(s) for s in self._snapshots], ensure_ascii=False, indent=2),
            "utf-8",
        )
        self._events_path.write_text(
            json.dumps([asdict(e) for e in self._events], ensure_ascii=False, indent=2),
            "utf-8",
        )
        self._usage_path.write_text(
            json.dumps({k: asdict(v) for k, v in self._model_usage.items()},
                       ensure_ascii=False, indent=2),
            "utf-8",
        )
