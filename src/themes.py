"""两套主题 — 深色冷调 / 深色暖调."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Theme:
    name: str
    label: str
    bg0: str          # 背景渐变起始
    bg1: str          # 背景渐变终止
    card: str         # 卡片背景
    border: str       # 卡片边框
    text: str         # 主文字
    sec: str          # 辅助文字
    light: str        # 浅色文字
    accent: str       # 强调色（余额、按钮、高亮）
    accent2: str      # 强调色渐变终点（图表用）
    normal: str       # 状态正常
    low: str          # 状态偏低
    emerg: str        # 状态紧急
    chart_bg: str     # 图表背景
    chart_grid: str   # 图表网格
    chart_label: str  # 图表标签文字


NIGHT = Theme(
    name="night",
    label="🌙",
    bg0="#121212",
    bg1="#1A1A1A",
    card="rgba(255,255,255,0.06)",
    border="rgba(255,255,255,0.06)",
    text="#E0E0E0",
    sec="#888888",
    light="#666666",
    accent="#2979FF",
    accent2="#82B1FF",
    normal="#00E676",
    low="#FFAB00",
    emerg="#FF5252",
    chart_bg="rgba(255,255,255,0.04)",
    chart_grid="rgba(255,255,255,0.08)",
    chart_label="#888888",
)

DAY = Theme(
    name="day",
    label="☀️",
    bg0="#F5F6F8",
    bg1="#F5F6F8",
    card="#FFFFFF",
    border="#E8E8EF",
    text="#1A1A2E",
    sec="#2D2D3A",
    light="#8E8EA0",
    accent="#4A6CF7",
    accent2="#8BA4FF",
    normal="#10B981",
    low="#F59E0B",
    emerg="#EF4444",
    chart_bg="#FFFFFF",
    chart_grid="#E8E8EF",
    chart_label="#8E8EA0",
)
