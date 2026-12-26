# ユビキタス言語定義（Glossary）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、ドキュメント・UI 文言・ソースコード間で用語の意味と命名を統一するための正本（Single Source of Truth）である。  
> 各指標の厳密な計算式や境界判定ロジックの詳細は `docs/functional-design.md`、Python の一般的な命名規約は `docs/development-guidelines.md` を参照すること。

---

## 1. ドメイン用語（太陽光発電データ・指標）

| 日本語用語 | 英語表記 | コード上の命名例 | 定義 |
|:---|:---|:---|:---|
| 発電量 | Generation / Energy (kWh) | `kwh` | 太陽光設備が発電した電力量。単位は kWh（日次は kWh/日、直近 12 か月合計・年間合計は kWh/年）。 |
| 1 時間値レコード | Hourly Record | `HourlyRecord` | 入力 CSV の 1 行に相当する 1 時間単位の（日時, 発電量）データ。 |
| 完全月 | Complete Month | `complete` (`bool`) | 当該月の全暦時間（暦日数 × 24 時間）が欠損・NaN なく揃っている月。年比較・基準算出の対象。 |
| 不完全月（除外月） | Incomplete / Excluded Month | `ExcludedMonth`, `exclude_reason` | 開始途中・終了途中・途中欠損により完全月に満たない月。年比較からは除外し、注記表示および連続時系列には含める。 |
| 同月基準レンジ | Monthly Baseline Range | `MonthlyBaseline` (`min_kwh`, `med_kwh`, `max_kwh`) | ある暦月（1〜12 月）について、比較対象に含まれる全年の完全月（対象年自身を含む）から算出した最小・中央値・最大。 |
| 基準成立 | Baseline Available | `has_baseline` (`bool`) | 同月の完全月が 2 年以上揃い（`n_years >= 2`）、基準レンジを算出できる状態。 |
| 基準中央値との差 | Baseline Difference Ratio | `diff_ratio` | 各完全月の発電量が同月の基準中央値からどれだけ乖離しているかを示す比率 `(kwh - med) / med`。 |
| 連続時系列 | Continuous Time Series | `ContinuousPoint` | 最小年月〜最大年月の全暦月を欠けなく並べた月次時系列。 |
| 直近 12 か月合計 | Rolling 12-Month Total | `rolling_12m_kwh` | 該当月を末尾とする連続 12 か月（すべて完全月）の発電量合計。季節変動を相殺して長期傾向を見る指標。 |
| 完全日 | Complete Day | （日次判定） | 1 日の 24 時間すべてが欠損・NaN なく揃っている日。 |
| 期間内欠損・不完全日 | Missing / Incomplete Day | `missing_days` | データ対象期間内（`start_date` 〜 `end_date`）で 24 時間揃わない日。日次グラフでは `None`（棒なし）＋注記とする。 |
| 補助指標（月内上位 5 日平均） | Auxiliary Metric (Top-N Days Avg) | `AuxMetricPoint`, `top_n_avg`, `top_n_days` | 天候ノイズを緩和するため、完全月内の完全日から上位 `N` 日（確定デフォルト `N = 5`）の平均発電量（kWh/日）を算出した指標。 |
| 年間合計 | Annual Total | `annual_kwh` | 12 か月すべてが完全月として揃っている年の年間発電量合計。 |
| 前年比 | Year-over-Year Ratio (YoY) | `yoy_ratio` | 明示的に `year - 1` と比較した増減率 `(当年 - 前年) / 前年`。対象年・前年の双方が完全かつ前年 > 0 のみ算出。 |

---

## 2. ビジネス・プロセス用語

| 日本語用語 | 英語表記 | 定義 |
|:---|:---|:---|
| 設備の健全性 | System Health | 太陽光設備が経年劣化や故障なく適正に発電できているかの状態。本アプリは自動判定を行わず、利用者が定量的に判断するための材料を提示する。 |
| 汎用データ取り込み領域 | Generic Data Ingestion | 発電量ドメインの知識を持たず、複数 CSV の検証・結合を担う再利用可能な基盤領域（`src/infrastructure/ingestion/`）。 |
| 固有ドメイン領域 | Solar Domain | 結合済み時系列から太陽光発電特有の指標を算出する業務ロジック領域（`src/domain/`）。 |
| 永続化なし（ステートレス） | Stateless / No Persistence | DB やローカル保存を持たず、起動・リロードのたびにユーザーが CSV を渡し直す運用方針。 |
| 仕様駆動開発（SDD） | Spec-Driven Development | `docs/`（永続的ドキュメント）と `.steering/`（作業単位ドキュメント）を正本として設計・実装・検証を進める開発手法。 |

---

## 3. UI/UX・画面状態用語

| 日本語用語 | 英語表記 | コード上の命名例 | 定義 |
|:---|:---|:---|:---|
| エリア A（データ読み込み） | Upload Area | `upload_area` | D&D・フォルダ選択・読込サマリ・使い方案内・エラー／警告を配置する画面上部エリア。 |
| エリア B（月次比較） | Monthly Comparison | `monthly_comparison` | 画面の主役として常時表示されるエリア。B(a) 基準レンジ図と B(b) 年×月ヒートマップ表を 45:55 で並置する。 |
| エリア C（全期間連続時系列） | Continuous Chart | `continuous_chart` | 詳細パネルの既定タブ。月次と直近 12 か月合計を二軸併記する。 |
| エリア D（日次ドリルダウン） | Daily Drilldown | `daily_drilldown` | 詳細パネルのタブ。選択月の日別推移と補助指標（上位 5 日平均）の年別推移を表示する。 |
| エリア E（年別数値） | Annual Table | `annual_table` | 詳細パネルのタブ。年別合計・前年比・月別数値を一覧表示する。 |
| 注目年 | Focus Year | `focus_year` | B(a) 基準レンジ図で折れ線として強調表示する対象年（既定は最新年）。 |
| 選択年月 | Selected Year-Month | `selected_ym` | 画面全体で単一に共有される選択状態（`(year, month)` または `None`）。B/C/D を連動させる。 |
| 飽和レンジ | Saturation Range | `HEATMAP_SATURATION_RATIO` | ヒートマップの発散配色で濃淡が最大（上限クランプ）に達する基準差の閾値（確定値 `±20%` = `0.20`）。 |
| Empty / Loading / Ready | Screen States | `is_loading`, `result` | 初期状態（Empty）、非同期処理中（Loading）、集計結果表示中（Ready）の画面状態。 |
| 一部除外（警告） | Partial Success | `status="partial"` | 一部の CSV が不正だったが、正常ファイルのみで表示を続行し「結果に欠けがある」常時警告を出す状態。 |
| 全件失敗（エラー） | Full Error | `status="error"` | 有効な CSV が 1 つも得られずエラー通知する状態。既存の表示結果がある場合は破棄せず維持する。 |

---

## 4. 英語・日本語対応およびコード上の命名統一ルール

コード・DTO・テスト・ドキュメント間で同義語の揺れを防ぐため、以下の表記を標準とする。

| 概念 | 採用する識別子 | 避ける表記（揺れ防止） |
|:---|:---|:---|
| 発電量 | `kwh` | `power`, `generation`, `amount`, `val` |
| 年・月 | `year`, `month`, `ym`（`YYYY-MM`） | `yr`, `mo`, `year_month_str` |
| 完全月フラグ | `complete` | `is_full`, `valid_month` |
| 同月基準 | `baseline`（`min_kwh`, `med_kwh`, `max_kwh`） | `ref`, `standard`, `median_val` |
| 基準差（比率） | `diff_ratio` | `diff_pct`, `deviation`, `delta` |
| 前年比（比率） | `yoy_ratio` | `yoy`, `yoy_pct`, `year_over_year` |
| 直近 12 か月合計 | `rolling_12m_kwh` | `moving_sum`, `sum_12m`, `annual_rolling` |
| 補助指標（上位 N 日平均） | `aux_metric`, `top_n_avg`, `top_n_days` | `sub_index`, `top5_mean`, `weather_adjusted` |
| 除外ファイル・理由 | `excluded`, `cause`, `fix`, `exclude_reason` | `invalid`, `error_msg`, `reason_text` |
| 注目年・選択年月 | `focus_year`, `selected_ym` | `active_year`, `current_month`, `picked_ym` |
| 比率の内部表現 | 小数（例：`-0.20` = `-20.0%`） | パーセント値（`-20.0`）をバックエンド DTO へ混在させること |
