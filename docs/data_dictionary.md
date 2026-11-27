# 指標定義

[一次資料 ID](source_inventory.md) で出典を特定する。同名の指標でも母集団・期間・制度・系列版が異なれば別系列とする。

## 共通項目

| 項目 | 定義・保存形式 |
|---|---|
| 観測期間 | 月は YYYY-MM、年は YYYY、隔週は参照期間の開始/終了日、四半期は YYYY-Qn。発表日、取得日、版、暦年/会計年度、申請年/決定期を別フィールドに保持 |
| 集計 | 月次のストック、期間内フロー、年平均を区別。年平均に含まれる月・月数を保存。複数の月の人数・率がある場合は対象と分母を合わせ、率の再構成では加重済み分子分母を使う |
| 母集団 | 地理、年齢範囲、障害状態、性、制度、職歴範囲、保険/支払者を保持。断面の母集団と接続済みサンプルの母集団は別 |
| 単位・調整 | 人/千人、件、%、ドル/千ドル、指数を明示。NSA、SA、該当なしを区別。価格基準・指数/デフレーター・基準年を別保存 |
| 品質 | 未収集、未公表、抑制、項目欠損、適用外、版未検証を区別。空欄は数値ゼロへ変換しない。丸めと標本誤差の扱い、標準誤差、集計前標本数を記録 |

## CPS

| 指標・コード | 母数・定義 |
|---|---|
| 障害あり/なし | 民間非施設人口。聴覚・視覚・認知・移動・身の回りのこと・外出/用事の 6 項目のいずれかが該当するかを `PRDISFLG` で区分（1 あり、2 なし）。項目 `PEDISEAR`, `PEDISEYE`, `PEDISREM`, `PEDISPHY`, `PEDISDRS`, `PEDISOUT` は重複あり。年齢別の質問適用条件は年次レイアウトで確認。代理回答、割当フラグ、繰り越しの扱いを点検 |
| 人口と人口比率 | 障害群別人数は当該群の重みの和。障害あり比率 = 100 × 障害あり /（障害あり + なし）。判定不能者の件数は別に記録 |
| 就業・失業・非労働力 | `PEMLR` 1/2 は E（就業中、一時不在）、3/4 は U（一時解雇、求職）、5/6/7 は N（非労働力）。N の分類理由「障害」と上記 6 項目フラグは別変数。労働力 LF = E + U、人口 P = LF + N |
| 率 | 就業率 100×E/P、失業率 100×U/LF、参加率 100×LF/P。分母ゼロは欠損。人数の丸め前に率を計算。障害群間差はパーセントポイント |
| 年齢・性・職業/産業 | `PRTAGE`、`PESEX`、年次レイアウトの主職・前職の職業/産業コードと適用条件。E は当時の主職、U は職歴を持つ者の前職。細分類の年を記録し、粗分類へ写像できない場合は欠損として別計上 |
| 重み・接続 | 断面は複合最終重み `PWCMPWGT` と最終重み `PWSSWGT` の用途・桁を公開レイアウトで確認し、公表値で照合。縦断は出発時の状態・接続適格者を分母候補とし、離脱補正、分散、推計範囲を別設計。サンプルの `pair_id` は出力内の連番 |

## SSA

| 指標 | 定義 |
|---|---|
| 申請・到着 | 申請受付日基準のフローと DDS 等での初回審査到着日基準のフロー。SSDI 本人と他の受給区分を分ける。SSI は年齢資格と盲・障害資格を分け、concurrent の範囲を記録 |
| 認定・不認定・未決 | 認定は該当表の award、医学的許可は allowance。医学的不認定、医学評価前の技術的不認定、医学評価後の非医学的不認定を列で分ける。未決は申請コホートの基準日時点で残る在庫か、工程別月末在庫かを明記 |
| コホート認定率 | SSA award rate = 認定数 /（同一申請年の申請総数 − 未決）。allowance rate =（認定 + 医学的許可後の不認定）/ 全医学的決定。同月・同年の認定フロー÷申請フローは使わない |
| 受給者・終了・停止 | 月末/年末等の受給者在庫。終了は期間内の件数で、死亡・老齢給付への転換・就労・医学的再評価等を制度別に管理。SSI 停止は再開し得るイベント。重複は SSA の一致する表で確認 |
| 年齢・診断・支払 | 認定時の表上の年齢・主診断群。申請年コホートの内訳と決定年の認定内訳を区別。総支払はドルで、連邦/州、遡及支払込みか、支払時期を保持。実質額にするときは名目額も保持 |

## 医療・AI・市場

| 指標 | 定義 |
|---|---|
| AMI / SMI・受療 | SAMHSA のモデルに基づく成人の過去 12 か月の any/serious mental illness と、同期間の調査上の受療。人数、成人全体での率、有病者中の率は別。定義版と設問範囲（遠隔、処方、外来等）を保存 |
| 疾患別支出・患者単価 | MEPS は疾患関連イベントで実際に支払われた金額の重み付き総額。患者単価は同じ疾患・期間の総額 / 該当する重み付き患者数。分子分母とも受療定義と支出帰属規則をそろえる。全人口一人当たりは別指標 |
| 医療利用・価格 | 利用は患者数、イベント件数、患者当たり回数。PFS は制度上のコード別支払い条件・RVU、PPI は取引価格の変化。平均支出の変化には症例・サービス構成が混じる |
| AI 曝露・実利用・代替 | 曝露度は職種タスクの潜在的関連スコア。BTOS 現利用は参照 2 週の事業者比率（旧・新設問別）、将来は次の 6 か月の意向。代替は仕事・時間・人員の実変化と AI による理由を伴う別の観測対象 |
| テレワーク・JOLTS・景気 | CPS は参照週に有償の自宅勤務をした就業者割合。ACS は通常の通勤手段。JOLTS の求人は月末の未充足ポスト、離職は月中の事業所集計。GDP は実質活動、CPI は価格水準。指数の地域・調整区分を保持 |

## 同梱 CSV と JSON

| ファイル | キー・注意点 |
|---|---|
| `bls_api.csv` | period, series_id。NSA 千人。01 月の脚注コード 12 を保持 |
| `cps_published.csv` | period, age_band, disability。2025-10 は `months_observed=0` の欠測表現。2025 年平均と 2026-10 月値は異なる対象年齢・集計 |
| `cps_link_sample.csv` | pair_id。接続した各月の年齢、回転 MIS、E/U/N、障害フラグ。任意の少数例、重みなし |
| `ssa_cohorts.csv` | program, scope, filing_year, vintage。申請時期で集計。全列の内訳が総申請件数と一致することを確認 |
| `ssa_monthly.csv` | period, program, scope。列ごとの空欄はこの抜粋の対象外。支払は名目千ドル |
| `health_ai.csv` | period, scope, indicator, unit。人数と率を異なる行に置く。BTOS は期間終了日、NSDUH は調査年 |
| `retrieval.json` | CPS/BLS の URL、取得サイズと SHA-256、全行数・適格数・候補数・採用数。配布個票のキーや生データは入れない |

## Phase 2Aの追加ファイル

| ファイル | キーと意味 |
| --- | --- |
| `cps_coverage.csv` | period。発表対象期間の有無、レイアウト、圧縮ファイルサイズ |
| `cps_monthly.csv` | period, age_band, disability, indicator, adjustment。disability 1・2はあり・なし、0は不明区分。人数は人、率は%。sample_populationは当該セルの未加重人口 |
| `cps_items.csv` | period, age_band, item。項目別該当者と有効回答者、有効回答者当たり割合、未加重件数 |
| `cps_nilf.csv` | period, age_band, disability, reason。加重人数、同層の全非労働力人口に占める割合、未加重件数 |
| `cps_response_audit.csv` | period, indicator。未加重の集計レコード数、MIS×本人/代理/混合、MIS×項目×編集割当コード |
| `cps_telework.csv` / `cps_public_comparison.csv` | 公開個票再集計のテレワーク検証値と、BLS公表値との照合差。公表比較の人数は千人、率は% |
| `ssa_series.csv` | program, period, frequency, scope, indicator, category, unit。フロー・在庫・申請年コホートを区別。table, source_file, source_row, source_columnで追跡 |
| `ssa_prw_observations.csv` | SSAの申請、裁定、年齢、診断。2024年6月、第2四半期、年間はmixedで分類 |
| `bls_aux_monthly.csv` | period, series_id。全国失業率、JOLTS、テレワーク。季節調整区分、脚注、API応答のファイル名 |
| `btos_ai.csv` | wording, wave, question_id, answer。調査回の日付、利用比率、標準誤差、ワークブックの列行 |
| `btos_phase1_crosscheck.csv` | Phase 1の全国・情報・金融保険の数値を別の公式ワークブック経由で再照合。行列座標を保持 |
| `us_resident_population.csv` | year。Census 7月1日居住人口と版・変数 |
| `series_transforms.csv` | frequency, dataset, indicator, scope, adjustment, unit, period。実数、人口当たり、2015年指数、同月前年比、%系列の前年差 |
| `source_manifest.csv` / `breakpoints.csv` | 取得ファイルの出典・日付・ハッシュ、時系列の断点の意味と出典 |

## Phase 2A追加とPhase 2B

| ファイル | キーと意味 |
| --- | --- |
| `phase2a/processed/ssa_diagnosis_profile.csv` | 制度、年、範囲、診断。認定実数、全認定件数、構成比、年報の表とセル。SSDI精神疾患全体は表40の実数、SSIは表65の8診断群合計。改称前後の原表ラベルを保持 |
| `phase2a/raw/ssa/initial_disability_backlog_2026.web.txt` | FY2026事業財務報告23ページ図の全国初回未決と平均処理日数。年度集計と月次を区別。制度別内訳なし |
| `phase2b/processed/pair_coverage.csv` | lag、origin、period。暦の月差、始点・終点月、観測または政府閉鎖欠測 |
| `phase2b/processed/linkage_quality.csv` / `linkage_rates.csv` | lag、月（後者は年も）、始点障害・E/U/N、属性軸・値。適格人・組、照合採用、最初の拒否理由別数、始点重み。属性軸は同じ人・組の別集計 |
| `phase2b/processed/weights.csv` | lag、終点月、始点障害・E/U/N、年齢層。接続数、適格断面重み合計、接続済み始点重み合計、調整倍率 |
| `phase2b/processed/transitions.csv` | lag、frequency、終点時期、measure、age_scope、stratum、from_state、to_state。monthly、annual、jan_sep_pool。laborは3×3、jointは6×6、disabilityと各項目は2×2。labor_misは始点MIS別。未加重・加重のセルと行合計、Kish有効分母、率、近似SEと区間、感度列 |
| `phase2b/processed/bls_comparison.csv` | 終点月、始点・終点E/U/N。BLSのNSA系列・人数（千人）・同一始点の内部行率と公開個票の16歳以上の差。FREDの取得URL |
| `REVIEW_PACKAGE.json` | レビューZIP内の個票収録状況。cps_microdata=omitted の場合だけ原個票ハッシュテストをスキップ |

始点側の障害と年齢で層を決める。加重人数とラベルされた遷移の値は回転適格母数に比率補正した人・組で、複数月で同一人を含む。公表縦断ウェイトの行率は隣接月のみ。詳細は別成果物の集計前仕様（完全な作業環境の `docs/phase2b_methods.md`）を参照。
