"""趋势图 — 自适应柱状图."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCharts import (
    QChart,
    QChartView,
    QBarSeries,
    QBarSet,
    QBarCategoryAxis,
    QValueAxis,
)
from PySide6.QtCore import Qt, QMargins
from PySide6.QtGui import QColor, QFont, QBrush, QPainter

from .store import DataStore
from .themes import Theme, NIGHT


def _fmt_val(v: float) -> str:
    """自动格式化数值：<1 保留两位小数，>=1K 加 K/M 后缀."""
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if v >= 1_000:
        return f"{v / 1_000:.1f}K"
    return f"{v:.2f}"


def _nice_step(mx: float, target_ticks: int = 5) -> tuple[float, int]:
    """计算合适的刻度步长，使得范围 [0, mx] 被约 target_ticks 个刻度覆盖."""
    if mx <= 0:
        return 0.1, 2
    # 候选步长
    candidates = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0]
    for step in candidates:
        if step * (target_ticks - 1) >= mx:
            return step, target_ticks
    return 100.0, target_ticks


class TrendChart(QChartView):
    """自适应柱状图 — 跨天显示日柱，当天显示小时柱."""

    def __init__(self, store: DataStore, parent=None):
        self._store = store
        self._th: Theme = NIGHT
        self._chart = QChart()
        self._chart.setMargins(QMargins(4, 4, 4, 4))
        self._chart.legend().setVisible(False)
        self._chart.setAnimationOptions(QChart.SeriesAnimations)

        super().__init__(self._chart, parent)
        self.setRenderHint(QPainter.Antialiasing)
        self.setStyleSheet("background: transparent; border: none;")

        self._barset = QBarSet("消耗")
        self._barset.setBorderColor(Qt.transparent)
        self._series = QBarSeries()
        self._series.append(self._barset)
        self._series.setBarWidth(0.6)

        self._axis_x = QBarCategoryAxis()
        self._axis_x.setLabelsFont(QFont("Segoe UI", 8))
        self._axis_x.setGridLineVisible(False)

        self._axis_y = QValueAxis()
        self._axis_y.setLabelsFont(QFont("Segoe UI", 7))
        self._axis_y.setGridLineVisible(True)

        self._chart.addSeries(self._series)
        self._chart.addAxis(self._axis_x, Qt.AlignBottom)
        self._chart.addAxis(self._axis_y, Qt.AlignLeft)
        self._series.attachAxis(self._axis_x)
        self._series.attachAxis(self._axis_y)

        self.apply_theme(NIGHT)

    def apply_theme(self, th: Theme):
        self._th = th
        self._chart.setBackgroundBrush(QColor(th.chart_bg))
        self._barset.setColor(QColor(th.accent))
        self._barset.setBorderColor(Qt.transparent)
        self._axis_x.setLabelsColor(QColor(th.chart_label))
        self._axis_x.setGridLineColor(QColor(th.chart_grid))
        self._axis_y.setLabelsColor(QColor(th.chart_label))
        self._axis_y.setGridLineColor(QColor(th.chart_grid))
        self.refresh()

    def refresh(self):
        today = date.today()
        cats: list[str] = []
        vals: list[float] = []
        mx = 0.0
        self._total = 0.0

        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            ds = d.isoformat()
            total = sum(
                e.amount
                for e in self._store._events
                if e.timestamp and e.timestamp.startswith(ds)
            )
            cats.append(d.strftime("%m/%d"))
            vals.append(round(total, 2))
            mx = max(mx, total)
            self._total += total

        self._total = round(self._total, 2)

        # 复用 barset，只更新数据
        old_count = self._barset.count()
        if old_count > 0:
            self._barset.remove(0, old_count)
        self._barset.append(vals)
        self._barset.setColor(QColor(self._th.accent))
        self._barset.setBorderColor(Qt.transparent)

        # X 轴：完整显示 7 个日期，倾斜 45 度
        self._axis_x.clear()
        self._axis_x.append(cats)
        self._axis_x.setLabelsFont(QFont("Segoe UI", 6))

        # Y 轴：去掉 ¥ 符号
        top = mx * 1.3 if mx > 0 else 1
        step, ticks = _nice_step(top, 5)
        nice_max = step * (ticks - 1)
        self._axis_y.setRange(0, nice_max)
        self._axis_y.setTickCount(ticks)
        self._axis_y.setLabelFormat("%.2f")

        # Y 轴标签字号
        self._axis_y.setLabelsFont(QFont("Segoe UI", 7))

    @property
    def total(self) -> float:
        return getattr(self, "_total", 0.0)
