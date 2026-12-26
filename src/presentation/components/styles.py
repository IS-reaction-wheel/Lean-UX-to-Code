"""共通カスタム CSS および UI 定数定義."""

from __future__ import annotations

from nicegui import ui

MAX_UPLOAD_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB

CUSTOM_HEAD_HTML: str = """
<style>
  body {
    font-family: "Segoe UI", "Yu Gothic UI", "Meiryo", sans-serif;
    background: #f8fafc;
    color: #1e293b;
  }
  .num { font-variant-numeric: tabular-nums; }
  .hatch {
    background-image: repeating-linear-gradient(
      45deg, #e2e8f0 0 4px, #f8fafc 4px 8px
    );
  }
  .hm-cell {
    cursor: pointer;
    text-align: center;
    font-size: 12px;
    border: 1px solid #ffffff;
    height: 30px;
    transition: outline 0.08s ease;
  }
  .hm-cell:hover { outline: 2px solid #94a3b8; outline-offset: -2px; }
  .hm-sel { outline: 2px solid #0f172a !important; outline-offset: -2px; font-weight: 700; }
  .hm-yr { cursor: pointer; }
  .hm-yr:hover { color: #1d4ed8; text-decoration: underline; }
</style>
"""


def inject_custom_styles() -> None:
    """ページヘッダにデザインモック準拠の最小限の補助 CSS を注入する."""
    ui.add_head_html(CUSTOM_HEAD_HTML)
