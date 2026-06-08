"""图标加载 — 优先读外部 .ico 文件，无则用内嵌 SVG."""

from __future__ import annotations
from pathlib import Path

from PySide6.QtGui import QPixmap, QIcon


def _load_ico(name: str) -> QIcon | None:
    """检查项目目录下是否有自定义 .ico 文件."""
    ico = Path(__file__).resolve().parent.parent / f"{name}.ico"
    if ico.exists():
        return QIcon(str(ico))
    return None


def _svg_to_qicon(svg_data: str) -> QIcon:
    pm = QPixmap()
    pm.loadFromData(svg_data.encode("utf-8"), "SVG")
    return QIcon(pm)


# ── 小猫 SVG ──────────────────────────────────────────────────

NORMAL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <circle cx="32" cy="32" r="30" fill="#4A6CF7"/>
  <g fill="white" transform="translate(32,30)">
    <ellipse cx="-8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="-4" cy="-8" rx="2" ry="2" fill="#4A6CF7"/>
    <ellipse cx="4" cy="-8" rx="2" ry="2" fill="#4A6CF7"/>
    <ellipse cx="0" cy="0" rx="8" ry="6" fill="white"/>
    <ellipse cx="0" cy="2" rx="3" ry="2" fill="#4A6CF7"/>
    <ellipse cx="-3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
    <ellipse cx="3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
    <circle cx="-9" cy="-9" r="3" fill="white"/>
    <circle cx="9" cy="-9" r="3" fill="white"/>
  </g>
  <path d="M 22 10 L 18 4 L 26 8 Z" fill="white"/>
  <path d="M 42 10 L 46 4 L 38 8 Z" fill="white"/>
</svg>"""

WARN_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <circle cx="32" cy="32" r="30" fill="#F59E0B"/>
  <g fill="white" transform="translate(32,30)">
    <ellipse cx="-8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="-4" cy="-8" rx="2" ry="2" fill="#F59E0B"/>
    <ellipse cx="4" cy="-8" rx="2" ry="2" fill="#F59E0B"/>
    <ellipse cx="0" cy="0" rx="8" ry="6" fill="white"/>
    <ellipse cx="0" cy="2" rx="3" ry="2" fill="#F59E0B"/>
    <ellipse cx="-3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
    <ellipse cx="3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
  </g>
  <text x="32" y="16" text-anchor="middle" font-size="20" font-weight="bold" fill="white">!</text>
</svg>"""

ERROR_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <circle cx="32" cy="32" r="30" fill="#EF4444"/>
  <g fill="white" transform="translate(32,30)">
    <ellipse cx="-8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="8" cy="-6" rx="5" ry="6" fill="white"/>
    <ellipse cx="-4" cy="-8" rx="2" ry="2" fill="#EF4444"/>
    <ellipse cx="4" cy="-8" rx="2" ry="2" fill="#EF4444"/>
    <ellipse cx="0" cy="0" rx="8" ry="6" fill="white"/>
    <ellipse cx="0" cy="2" rx="3" ry="2" fill="#EF4444"/>
    <ellipse cx="-3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
    <ellipse cx="3" cy="-2" rx="1.5" ry="2.5" fill="#333"/>
  </g>
  <text x="32" y="16" text-anchor="middle" font-size="20" font-weight="bold" fill="white">!</text>
</svg>"""


# ── 懒加载 ────────────────────────────────────────────────────
_icons: dict[str, QIcon] | None = None


def _ensure_icons():
    global _icons
    if _icons is None:
        _icons = {
            "normal": _load_ico("icon_normal") or _svg_to_qicon(NORMAL_SVG),
            "warn": _load_ico("icon_warn") or _svg_to_qicon(WARN_SVG),
            "error": _load_ico("icon_error") or _svg_to_qicon(ERROR_SVG),
        }


def icon_normal() -> QIcon:
    _ensure_icons()
    return _icons["normal"]


def icon_warn() -> QIcon:
    _ensure_icons()
    return _icons["warn"]


def icon_error() -> QIcon:
    _ensure_icons()
    return _icons["error"]
