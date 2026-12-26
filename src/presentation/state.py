"""画面スコープの状態クラス（@ui.page('/') 単位で独立生成）."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

from src.application.dto import AnalysisResult

TabKey = Literal["c", "d", "e"]


@dataclass
class DashboardState:
    """1 ブラウザタブ（1 クライアント接続）単位の画面状態.

    グローバル変数には置かず、`@ui.page('/')` の関数内で生成することで、
    リロード時の初期化と複数タブ間の独立性を保証する。

    Attributes:
        session_id: タブ識別用の短縮 UUID（DOM ID 衝突回避用）。
        result: バックエンドから返却された最新の正常／一部除外集計結果。
        is_loading: 非同期処理実行中フラグ（Loading 表示・二重投入防止）。
        last_error: 全件失敗時またはサイズ上限超過時のエラー通知メッセージ。
        focus_year: B(a) 基準レンジ図で折れ線強調する年。
        selected_ym: 画面全体で単一に共有する選択年月 `(year, month)`。
        active_tab: 詳細パネルのアクティブタブ（`"c"` / `"d"` / `"e"`）。
        show_monthly_series: C チャートの月次系列表示フラグ。
        show_rolling_12m: C チャートの直近 12 か月合計系列表示フラグ。
    """

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    result: AnalysisResult | None = None
    is_loading: bool = False
    last_error: str | None = None
    focus_year: int | None = None
    selected_ym: tuple[int, int] | None = None
    active_tab: TabKey = "c"
    show_monthly_series: bool = True
    show_rolling_12m: bool = True
