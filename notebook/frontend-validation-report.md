# フロントエンド技術検証レポート（NiceGUI スパイク・確定版）

> 本レポートは、UX 5段階モデルの成果物（`ux/scope-requirements.md`・`ux/information-architecture.md`・`ux/design-mock.html`）およびバックエンド検証レポート（`notebook/backend-validation-report.md`）をもとに、NiceGUI（v4.2.0）による技術検証スパイク（[nicegui_spike.py](./nicegui_spike.py)）の設計・実機検証結果・採用パターンを整理したものである。  
> ステータス：**確定版（Microsoft Edge 実機確認完了）**。本内容を次工程（SDD 仕様書・`src/` 実装）へ引き継ぐ。

---

## 1. NiceGUI アーキテクチャの整理（仕組みの理解）

### 1.1 全体構成と役割分担

NiceGUI は「Python だけでフロントエンド UI を記述する」フレームワークだが、内部では以下の技術スタックが協調して動作している。

```text
+-------------------------------------------------------------------+
|  ブラウザ（Microsoft Edge / 標準幅 1280px）                        |
|  +-------------------------------------------------------------+  |
|  | Vue 3 + Quasar UI コンポーネント（q-uploader, q-btn 等）     |  |
|  | Tailwind CSS（レイアウト・余白・色）                         |  |
|  | Apache ECharts（ui.echart が内部バンドルして描画）            |  |
|  +-------------------------+-----------------------------------+  |
|                            |                                      |
+----------------------------|--------------------------------------+
                             |  (1) 初回アクセス: HTTP GET /
                             |  (2) 画面操作・再描画: WebSocket (Socket.IO)
                             |  (3) ファイル送信: HTTP POST (multipart/form-data)
                             v
+-------------------------------------------------------------------+
|  Python プロセス（uvicorn + FastAPI + NiceGUI 4.2.0）              |
|  +-------------------------------------------------------------+  |
|  | UI 層（@ui.page('/')・状態クラス・@ui.refreshable・イベント）  |  |
|  +-------------------------+-----------------------------------+  |
|                            |  run.io_bound(...)（スレッドプール）  |
|                            v                                      |
|  +-------------------------------------------------------------+  |
|  | バックエンド層（CSV 検証・結合・集計：pandas 等の純粋 Python） |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
```

| 技術要素 | 本プロジェクトにおける役割 |
|:---|:---|
| **Python / NiceGUI** | 画面定義（`@ui.page`）・状態管理・イベント処理・ECharts オプション生成をすべて Python で記述する。 |
| **FastAPI / uvicorn** | NiceGUI 内部の HTTP / WebSocket サーバー。初回 HTML 配信と `ui.upload` の HTTP multipart 受信を担当。 |
| **WebSocket（Socket.IO）** | クリック等のイベントをブラウザ → Python へ送り、Python 側での UI 変更差分をブラウザへ即時反映する常時双方向通信。 |
| **Vue 3 / Quasar** | ブラウザ側の実描画エンジン。`ui.button` / `ui.upload` / `ui.badge` 等は内部的に Quasar コンポーネント（`q-btn`, `q-uploader` 等）として描画される。 |
| **Tailwind CSS** | NiceGUI が標準読み込みするユーティリティ CSS。`ux/design-mock.html` の `grid-cols-[45fr_55fr]` や配色クラスをほぼそのまま移植可能。 |
| **Apache ECharts** | `ui.echart` が内部的に ECharts を初期化し、Python 辞書をそのまま `setOption` に渡す。 |

### 1.2 Vue や FastAPI を直接書く必要があるケース／ないケース

- **直接書く必要がないケース（本アプリの 95% 以上）**
  - レイアウト（Tailwind）、ボタン・カード・タブ・スピナー・通知、ECharts 描画、ポイントクリック連動、複数ファイル D&D、非同期 Loading 制御。
- **最小限の JS / HTML 補助が必要になるケース（今回の急所）**
  1. **ECharts のコールバック関数**（`tooltip.formatter`, `yAxis.min`, `xAxis.axisLabel.formatter`）：NiceGUI の `:` プレフィックス記法（`:formatter` 等）で JS 関数文字列を渡す。
  2. **フォルダ選択（`webkitdirectory`）**：Quasar の `q-uploader` にはフォルダ選択専用 prop がないため、非表示の `<input type="file" webkitdirectory multiple>` を `ui.run_javascript` で起動し、選択結果を `qRef.addFiles(files)` で既存の `ui.upload` へ合流させる。
  3. **カスタム補助 CSS**（`.hatch` 斜線背景・`.num` 等幅数字など）：`ui.add_head_html` に数行だけ定義する。
- **FastAPI を直接書くケース**
  - 本アプリは単一プロセス＋永続化なしのため **不要**。将来的に外部 API 連携や別プロセス化が必要になった場合のみ `app.add_api_route` 等で拡張できる。

### 1.3 ブラウザ開発者ツールでの通信観察手順（Edge DevTools・学習用）

> ※ 日常開発で毎回見る必要はないが、「NiceGUI が裏で何をしているか」を体感したいときや、イベントが反応しない際の切り分けに役立つ。

1. Microsoft Edge で `http://127.0.0.1:8080/` を開き、`F12` で DevTools を開く。
2. 上部タブの **ネットワーク（Network）** を選び、フィルタ欄の **ソケット**（英語版では `WS`）をクリックする。
3. **この状態で `F5`（リロード）する**（重要：DevTools を開く前から張られていた WebSocket は一覧に出ないため、開いた後にリロードが必要）。
4. 一覧に出てきた `?EIO=4&transport=websocket...` をクリックし、右ペインの **メッセージ（Messages）** タブを開く。
5. 画面のヒートマップセルをクリックすると、緑の上向き矢印（ブラウザ → Python：`event`）と、赤の下向き矢印（Python → ブラウザ：`update`）が 1 往復するのが見える。これが「ブラウザ操作が Python に届き、画面が書き換わる」実体である。
6. CSV をアップロードした際はフィルタを **Fetch/XHR** に切り替えると、`/_nicegui/client/<id>/upload/<id>` へ `multipart/form-data` で HTTP POST されていることが確認できる（ファイル本体は WebSocket ではなく通常の HTTP で送られるため、WebSocket が詰まらない）。

---

## 2. 5 つの検証観点の結果と採用パターン

> **確認環境**：Windows 11 / Microsoft Edge（標準表示幅 1280px 前後）/ NiceGUI 4.2.0 / 実データ `data/dataOutput_2018.csv`〜`2026.csv` 使用。

| 観点 | 検証内容 | 確認結果 | 本番（`src/`）で採用する推奨パターン | ハマりどころ・注意点 |
|:---|:---|:---|:---|:---|
| **1. ファイル I/O とブラウザ制約** | 複数 CSV の D&D、フォルダ選択（`webkitdirectory`）、Empty 枠 ⇔ Ready 1 行バー切替、UTF-8 BOM 付き（`utf-8-sig`）のバイト列読み込み、サイズ上限（10 MB）＋ `on_rejected` 防御 | **OK**<br>（Edge 実機確認済<br>※10MB超テスト除く） | `ui.upload(multiple=True, auto_upload=True, max_file_size=10MB, on_begin_upload=..., on_multi_upload=..., on_rejected=...)` を **`classes('hidden')` で非表示** にし、見た目（Empty 大型枠／Ready 1 行コンパクトバー）は Tailwind 製 D&D 枠で自由制御する。D&D（`drop`）・ファイル選択・フォルダ選択（`webkitdirectory`）のすべてを `qRef.addFiles(files)` 経由で **単一の `on_multi_upload` へ合流**させる。 | ・**NiceGUI 3/4 の破壊的変更**：`e.content` ではなく `e.files`（`list[FileUpload]`）＋ `await f.read()` を使う。<br>・`on_begin_upload` → `on_multi_upload` の順で発火するため、**`on_multi_upload` 側で `if is_loading: return` と書くと自前のフラグで処理がスキップされる**（二重投入防止は入口の UI 無効化で行う）。<br>・`on_multi_upload` を使うと自動で `batch=True` になり複数ファイルが 1 回のイベントで届く。<br>・処理完了後および `on_rejected` 時に `upload.reset()` を呼ぶ。<br>・`ui.upload` を `hidden` にした場合、D&D 枠の JS バインドは DOM マウント後（`ui.timer(..., once=True)`）に行う。<br>・Edge 仕様上、フォルダ選択時はブラウザ標準のアップロード確認ダイアログが出る。 |
| **2. ECharts 移植と JS 関数の壁** | B(a) 基準レンジ＋折れ線、C 二軸＋右軸 `scale: true`（および 12 か月未満時の右軸 `show: False` 境界切替）の移植。`:formatter` / `:min` / `:valueFormatter` の動作 | **OK**<br>（Edge 実機確認済） | Python 辞書で ECharts オプションを構築し、JS 関数が必要なキーのみ先頭に `:` を付ける（例：`":formatter"`, `":min"`, `":valueFormatter"`）。12 か月未満で `rolling_12m_kwh` が全件 `None` のときは右軸 `show: False`・右余白縮小を純粋関数内で出し分ける。 | ・`:formatter` 内の JS 構文エラーは Python 側では例外にならず、ブラウザ Console に出るため DevTools 確認が有効。<br>・`chart.options` を更新した際は `chart.update()` を明示呼び出しする。 |
| **3. 双方向イベント連動とヒートマップ** | ECharts 点クリック・ヒートマップセルクリック・年ラベルクリック ⇔ Python 状態更新 ⇔ 別チャート・タブ連動 | **OK**<br>（Edge 実機確認済） | ・ECharts は `on_point_click` で `e.data`（辞書に埋めた `y`, `m`）を受け取る。<br>・ヒートマップ B(b) は **`ui.element('table')` + Tailwind + `.on('click', ...)`** を採用（下記比較参照）。 | ・ループ内で `lambda` をバインドする際は `lambda _, y=year, m=month: ...` のようにデフォルト引数で値を束縛しないと最終ループ値に化ける。<br>・タブ切替で非表示から再表示するチャートは `@ui.refreshable` 内で生成するとサイズ崩れ（幅 0px 問題）を防げる。 |
| **4. 非同期処理と UI フリーズ防止** | 重い処理（疑似 1.5 秒・実 CSV 読み込み）をイベントループを止めず実行し、Loading 表示・操作無効化を行う | **OK**<br>（Edge 実機確認済・実機で発見したスロット削除例外を修正済） | `async def` ハンドラ内で `is_loading = True` → リフレッシュ → `await run.io_bound(backend_fn, ...)` → `finally:` で `is_loading = False` を確実に解除する。完了後の `ui.notify` は `@ui.page` で受け取った `client` に対し `if not client.is_deleted: with client: ui.notify(...)` で実行する。 | ・**実機検証で発見した重要ハマりどころ**：`@ui.refreshable` 内のボタンから起動した `async` ハンドラが、`await` 前に同じ `@ui.refreshable.refresh()` を呼ぶと元ボタンのスロットが削除され、`await` 後の `ui.notify(...)` が `RuntimeError: The parent element this slot belongs to has been deleted.` で落ちる。`with client:` による明示コンテキスト＋`client.is_deleted` ガードで確実に回避できる。<br>・`run.cpu_bound` は別プロセス起動・pickle 化コストが重く、240 ms 規模の処理には逆効果のため不採用。 |
| **5. 画面スコープと部分再描画** | `@ui.page('/')` ローカル状態によるタブ独立・リロード初期化、`@ui.refreshable` の部分再描画 | **OK**<br>（Edge 実機確認済） | `@ui.page('/')` 関数内で `PageState`（dataclass）を都度生成し、グローバル変数に画面状態を一切置かない。更新単位ごとに `@ui.refreshable` を分割する。 | ・モジュール直下に `state = ...` を置くと全ブラウザタブで状態が共有・混線する。<br>・`@ui.refreshable` を画面全体 1 つにすると全要素が毎回再構築されるため、アップロード結果・選択バナー・ヒートマップ・詳細パネル単位に分割する。 |

### 設計判断の比較メモ

#### (A) ヒートマップ B(b) の実装方式比較
| 方式 | メリット | デメリット | 判定 |
|:---|:---|:---|:---|
| **案 1：`ui.element('table')` + Tailwind + `.on('click')`** | モックの 45:55 レイアウト・`tabular-nums`・`.hatch`・`rgba` 発散配色・ツールチップをそのまま再現でき、セルクリックが純粋な Python ハンドラで完結（XSS リスクなし） | 9年×12か月（約 110 セル）の Python 要素生成コストがあるが、この規模では数十 ms 未満で十分高速 | **採用** |
| 案 2：`ui.html(...)` で生 HTML テーブル生成 | 描画コードは短い | NiceGUI 4 では `sanitize=True` がデフォルトでイベント属性が削られる。クリック連動にカスタム JS イベントが必要になり XSS 対策も自前管理になる | 不採用 |
| 案 3：`ui.table`（Quasar `q-table`） | ソートやページネーションが標準搭載 | 固定 12 か月マトリクス＋基準中央値行＋行単位の除外結合（`colspan="12"`）＋ハッチング表現には Quasar のスロット上書きが煩雑すぎる | 不採用 |

#### (B) フォルダ選択（FR-2）の実装方式比較
| 方式 | メリット | デメリット | 判定 |
|:---|:---|:---|:---|
| **案 1：非表示 `<input type="file" webkitdirectory>` → `qRef.addFiles()`** | D&D とフォルダ選択が**単一の `on_multi_upload` ハンドラに統一**される。HTTP multipart 転送のため大容量でも安全。Edge 標準対応 | Edge のセキュリティ仕様により、フォルダ選択時にブラウザ確認ダイアログが表示される | **採用** |
| 案 2：File System Access API（`showDirectoryPicker`） | 確認ダイアログの文言がやや異なる | 読み取ったファイルを結局自前で HTTP POST か WebSocket 送信する必要があり実装が複雑化。非 HTTPS 環境での制約リスクもある | 不採用 |

---

## 3. UI 層とバックエンド層の接続方針（責務分離）

### 3.1 呼び出し契約と境界ルール

本アプリは同一 Python プロセス内で動作するが、クリーンアーキテクチャの責務分離を保つため以下を厳守する。

1. **UI 層（NiceGUI）が持つ責務**
   - ブラウザからのバイト列受信（`list[tuple[str, bytes]]` への変換のみ）。
   - `await run.io_bound(use_case.execute, payloads)` の非同期呼び出しと Loading / エラー通知の制御。
   - バックエンドが返した集計済みデータ契約（`AnalysisResult`）の保持（`@ui.page` ローカル状態）。
   - ECharts オプション辞書生成・ヒートマップ色計算（±20% 飽和）などの**純粋な表示変換（プレゼンテーション層）**。
2. **UI 層へ混ぜてはいけない処理（将来分離の防波堤）**
   - `pandas` の `import`、CSV デコード・列検証・日時パース・重複排除・結合ロジック。
   - 完全月・完全日の判定、基準レンジ（最小・中央値・最大）・差（％）・直近 12 か月合計・上位 5 日平均・前年比の算出。
   - **理由**：これらをバックエンド（Application / Domain 層）へ完全に閉じ込めておけば、将来「FastAPI（JSON API）＋ Vue.js 分離構成」や「DB 永続化あり構成」へ移行しても、バックエンドのビジネスロジックと単体テスト（`tests/`）を無修正で再利用できる。

---

## 4. 上流ドキュメントへのフィードバック

実機検証の結果、上流ドキュメントへの反映事項は以下の 1 点のみ（要件・画面構造・モックの抜本変更は不要）。

1. **フォルダ選択時のブラウザ確認ダイアログ（使い方案内 CR-10 / `docs/functional-design.md` 向け）**
   - Microsoft Edge で `webkitdirectory` を用いてフォルダ選択を行うと、ブラウザ標準の確認ダイアログ（「このサイトに〇個のファイルをアップロードしますか？」）が表示される。ローカル実行であってもブラウザ仕様上回避できないため、本番 UI の使い方案内（CR-10）に「確認ダイアログが出たら『アップロード』を押してください（データは PC 内で処理され外部送信はされません）」と 1 行補足する。
2. **その他（`ux/scope-requirements.md`・`ux/information-architecture.md`・`ux/design-mock.html`）**
   - 修正が必要な技術的制約はなし（モックの見た目・インタラクションを NiceGUI 上でそのまま再現可能であることを確認済み）。

---

## 5. SDD 仕様書への引き継ぎ事項

次工程（`docs/` 永続的ドキュメントおよび `src/` 設計）へ引き継ぐ確定方針：

- **フレームワーク前提**：NiceGUI `>=4.2.0`（`FileUpload.read()` 非同期 API、`on_multi_upload` 自動 `batch=True`、`ui.echart` の `:` 動的プロパティ記法を前提とする）。
- **画面状態管理**：`@ui.page('/')` 関数スコープで `DashboardState`（dataclass）を生成し、共有選択状態は `selected_ym: tuple[int, int] | None` と `focus_year: int | None` に絞る。グローバル状態は禁止。
- **コンポーネント分割**：
  - `src/presentation/components/` 配下にエリア単位（A: 読み込み、B: 月次比較、C: 全期間推移、D: 日次詳細、E: 年別数値）で分割し、各エリアを `@ui.refreshable` で部分再描画する。
  - ECharts オプション構築（`build_chart_*_options`）とヒートマップ色計算は NiceGUI インスタンスに依存しない**純粋関数**として切り出し、`pytest` で単体テスト可能にする。
- **ファイル入力 UI 構成**：`ui.upload` 本体は非表示（`classes('hidden')`、`max_file_size=10MB`、`on_rejected` 防御つき）とし、Empty 時の大型 D&D 枠と Ready 時の 1 行コンパクトバーは Tailwind で自由に描画する。D&D・ファイル選択・フォルダ選択（`webkitdirectory`）のすべてを `qRef.addFiles(files)` で同一の `on_multi_upload` へ合流させ、Loading 中は再投入を無効化する。
- **非同期実行境界**：ファイル読み込み・検証・集計ユースケースは常に `await run.io_bound(...)` 経由で呼び出し、`try / finally` で Loading フラグと操作無効化を確実に復元する。`await` 後の UI 操作（`ui.notify`・`.refresh()`・`.update()`・`upload.reset()`）はすべて `@ui.page` で受け取った `client: Client` を使い、`if not client.is_deleted: with client:` の中に統一して閉じる（スロット削除例外・処理中リロード例外の防止）。
- **境界ケースの純粋関数テスト**：`build_chart_c_options` における 12 か月未満（`rolling_12m_kwh` 全件 `None`）時の右軸 `show: False`・x 軸フォーマット切替など、境界条件のオプション生成は `pytest` で自動検証する。
- **ローカル起動・終了設定**：Windows 環境でブラウザタブを開いたまま `Ctrl+C` を押すと、uvicorn が WebSocket 切断を無期限に待機して終了しないことがあるため、`ui.run(..., reload=False, timeout_graceful_shutdown=1)` を標準指定する（必要に応じて UI 側に `app.shutdown()` による終了ボタンも検討可能）。
- **テスト方針**：
  - バックエンド（Domain / Application）およびプレゼンテーション純粋関数（オプション生成・色計算・フォーマット）：`pytest` による自動単体テスト。
  - NiceGUI 画面操作（D&D、フォルダ選択、ECharts クリック連動、タブ独立性、リロード初期化）：ローカル Edge での手動確認チェックリスト（必要に応じて NiceGUI の `User` テストフィクスチャを統合テストに活用）。
