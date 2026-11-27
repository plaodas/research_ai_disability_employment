# 一次資料と取得可能性

Phase 2Aの実取得・比較範囲と取得失敗は[品質報告](data_quality_report.md)、ファイル版・URL・ハッシュは[マニフェスト](../data/phase2a/processed/source_manifest.csv)で確認できる。以下の元の棚卸しはPhase 1時点の記述を含む。

確認基準日 2026-11-27（日本時間）。「最新」はこの日までに確認した観測期または版。公開日と観測期は別列で管理する。2026 年分が出ている系列も観測済み期間だけを扱う。

- **実取得** — 公式 API の応答または公式ファイルの一部を取得し、コードで解析。
- **公表表抜粋** — 公式ページで表示を確認し、少数セルを CSV 化。元ファイルの自動取得は未検証。
- **所在確認** — 公式の表・配布先・メタデータを確認。実ファイルでの検証は Phase 2 の着手条件。

## A. BLS / CPS

| ID・一次資料 | 対象・期間・頻度 | 取得方法、単位、確認状況 |
|---|---|---|
| A01 [Employment Situation 表 A-6](https://www.bls.gov/news.release/empsit.t06.htm)、[BLS API](https://www.bls.gov/developers/)、[障害統計](https://www.bls.gov/cps/demographics/disability.htm) | 障害有無別、16 歳以上、16–64 歳の男女、65 歳以上。障害系列は 2008-06 以降、2015-01～2026-10 を対象、月次。2025-10 未収集 | HTML / API JSON。千人、%、NSA。人口・労働力・就業・失業・非労働力と 3 率。16+ 障害あり人口 `LNU00074597` 実取得。関連キー `LNU01074597`（労働力）、`LNU02374597`（就業率）、`LNU03074597`（失業者）、`LNU04074597`（失業率）、`LNU05074597`（非労働力）。16–64 の男女計は A03 と照合して構築する。A-6 の 16+ は公表表抜粋 |
| A02 [障害年次表 1](https://www.bls.gov/news.release/disabl.t01.htm)、[2025 年版アーカイブ](https://www.bls.gov/news.release/archives/disabl_03032026.pdf)、[障害年次表一覧](https://www.bls.gov/news.release/disabl.toc.htm) | 年次、2015～2025。年齢階級・性・人種等。表 4 の職業・産業・従業上の地位は就業者の内訳 | HTML/PDF。千人、%、NSA。16–64 の障害両群を公表表抜粋。25–54 は年齢三区分の人数を合算し、率を再計算するか A03 で直接推計。2025 年平均は 11 か月 |
| A03 [Census Basic Monthly](https://www.census.gov/data/datasets/time-series/demo/cps/cps-basic.html)、[2026 配置・ファイル](https://www2.census.gov/programs-surveys/cps/datasets/2026/basic/)、[CPS 連結手引き](https://www2.census.gov/programs-surveys/cps/methodology/How%20To%20Link%20CPS%20Public%20Use%20Files.pdf) | 月次個票。2015-01～2026-10 の対象期に公開ファイル（2025-10 を除く）。障害項目は 2008-06 以降。16–64、25–54、16+。年齢・性・6 項目、職種/産業、E/U/N | 公式固定長 ZIP/GZIP と各年レイアウト。重み付き人数と率。2026-09/10 の接続を実取得で確認。職種/産業は就業者の主職と、職歴情報が得られる失業者の前職を区別。職歴なし、前職不明・適用外は別区分。多重障害あり。デザインベース分散は Phase 2 |
| A04 [BLS 全体・労働力フロー研究系列](https://www.bls.gov/cps/cps_flows.htm)、[職業・産業別失業 年次表 32](https://www.bls.gov/cps/cpsaat32.htm) | 全国の E/U/N フロー（月次、対象期に重なる）、全体の職歴別失業（年次、直近 2025） | HTML/公表系列。千人等。障害別フローや障害と前職の交差表は A03 で作る。全国フローは整合性の参照。所在確認 |
| A05 [DOL/ODEP 障害雇用指標](https://www.dol.gov/agencies/odep/research-evaluation/statistics) | BLS 由来の月次・年次、16–64 と 16+、障害両群 | HTML、%、NSA。就業率・失業率・参加率の照合用。取得時の掲載期間を記録。所在確認 |

障害人口比率は同じ年齢・期間・調整区分の障害あり人口を両群合計で割る。BLS の [技術文書](https://www.bls.gov/cps/documentation.htm) と [障害 FAQ](https://www.bls.gov/cps/cpsdisability_faq.htm) で系列定義を固定する。

## B. SSA

| ID・一次資料 | 対象・期間・頻度 | 取得方法、単位、確認状況 |
|---|---|---|
| B01 [OACT Disabled-worker statistics](https://www.ssa.gov/oact/STATS/dibStat.html)、[年次表 6.C7](https://www.ssa.gov/OACT/STATS/table6c7.html) | SSDI 本人の稼得記録に基づく disabled worker の申請、初回 DDS 等への到着、認定、受給者、終了。月次は 2026-10 まで確認。2015 以降は月次掲載窓を確認し、年次は 1965～2025 | HTML。申請・審査到着・認定・終了はフロー、受給はストック。月次 2026-09/10 を公表表抜粋。申請集計に 4/5 週月がある。6.C7 の同期間比は認定率としない |
| B02 [SSDI 年報 2025](https://www.ssa.gov/policy/docs/statcomps/di_asr/)、[結果 表 60–65](https://www.ssa.gov/policy/docs/statcomps/di_asr/2025/sect04.pdf)、[認定・停止・終了 表 35–59](https://www.ssa.gov/policy/docs/statcomps/di_asr/2025/sect03.html) | 年次。受給・認定・終了・金額は 2025 版、申請コホートは 1992–2024（表 60 の主分析は Workers）。認定の年齢・診断（表 35–37）、終了の理由は年報内の該当表。Disabled beneficiaries は本人のほか特定の子・寡婦/寡夫を含む | HTML/PDF/配布表、件/人・ドル・%。表 60 の 2015/2024 を公表表抜粋。SSA の award/allowance 分母と裁定時点を保存。SSDI を含む concurrent を含み SSI-only を除く |
| B03 [SSI 月報 2026-10 表 1](https://www.ssa.gov/policy/docs/statcomps/ssi_monthly/2026-10/table01.html)、[月報アーカイブ](https://www.ssa.gov/policy/docs/statcomps/ssi_monthly/) | 月次。2015 以降のアーカイブ候補、直近 2026-10。受給者・認定・支払い、資格と年齢別。表 1/3 と年報で障害対象を指定 | HTML/PDF、件/人・千ドル・ドル。2026-10 の盲・障害、全年齢の合計を公表表抜粋。年齢は別の列群で、18–64 列をそのまま障害との完全な交差とみなさない |
| B04 [SSI 年報 2025](https://www.ssa.gov/policy/docs/statcomps/ssi_asr/2025/)、[障害申請結果 表 69–74](https://www.ssa.gov/policy/docs/statcomps/ssi_asr/2025/sect10.html)、[認定 表 63–68](https://www.ssa.gov/policy/docs/statcomps/ssi_asr/2025/sect09.html)、[停止・終了 表 75–78](https://www.ssa.gov/policy/docs/statcomps/ssi_asr/2025/sect11.html) | 年次。年報の申請 57–62、認定 63–68、受給・総支払 1–14、重複 15–16、停止・終了 75–78。コホートは 1992–2024。18–64 と 18 歳未満の診断別認定は年報認定表で確認。表 77 の終了理由を利用、停止と区別 | HTML/PDF/配布表、件/人・ドル・%。表 69 の 2024 年申請 18–64 を公表表抜粋。SSI-only と concurrent を含み SSDI-only を除く。2015 以降は各年版を照合 |
| B05 [SSA State Agency Monthly Workload](https://www.ssa.gov/disability/data/ssa-sa-mowl.htm)、[2026 SSI Annual Report](https://www.ssa.gov/oact/ssir/SSI26/index.html)、[SSA OIG の DDS 監査](https://oig.ssa.gov/news-releases/2025-07-18-disability-determination-service%E2%80%99s-21-percent-productivity-decrease-and-81-percent-increase-in-processing-times-coincided-with-the-loss-of-key-technical-staff/) | DDS の到着、処理、審査中（段階・月・州による）、継続資格審査は別系列。業務指標の定義と更新月は配布表ごとに確認 | HTML/配布表、件・日。所在確認。全国・全裁定段階をカバーする月次の不認定・審査中を制度別に一貫して収集できるかは未確認。B02/B04 の申請年コホートを主とし、DDS の範囲内の月次在庫は別の工程指標 |

## C. 医療関連

| ID・一次資料 | 対象・期間・頻度 | 取得方法、単位、確認状況 |
|---|---|---|
| C01 [SAMHSA NSDUH 2025 詳細表](https://www.samhsa.gov/data/report/2025-nsduh-detailed-tables)、[2025 全国報告](https://www.samhsa.gov/data/sites/default/files/reports/rpt57150/2025-nsduh-annual-national-html/2025-nsduh-annual-national.htm)、[版一覧](https://www.samhsa.gov/data/data-we-collect/nsduh-national-survey-drug-use-and-health/national-releases) | 年次、2015～2025 の版あり。成人の過去 1 年 AMI/SMI（A.44A/B）、受療（例 A.71A/B）、年齢別。2025 版に再較正した 2021–25 の一部指標 | HTML/詳細表・公開個票。人数、%、標準誤差。公表表抜粋。受療率の分母を全成人・AMI/SMI 該当者で区別。年次の推計法・設問の互換性を確認 |
| C02 [MEPS 2024 Conditions HC-255](https://meps.ahrq.gov/data_stats/download_data/pufs/h255/h255doc.shtml)、[Consolidated HC-256](https://meps.ahrq.gov/data_stats/download_data/pufs/h256/h256doc.shtml)、[配布一覧](https://meps.ahrq.gov/mepsweb/data_stats/download_data_files.jsp)、[疾患分析手引き](https://meps.ahrq.gov/data_files/publications/mr36/mr36ug.shtml) | 年次、2015～2024。2024 個人、疾患、イベント群 HC-254A–H、リンク HC-254I。罹患報告・受療者・利用件数・疾患別/人当たり支出を構築 | 固定長・Stata/SAS 等。人・件・名目ドル。所在確認。支出は実支払ベース。疾患とイベントの多対多の処理、重み・設計は Phase 2 で検証 |
| C03 [BEA Health Care Satellite Account](https://www.bea.gov/data/special-topics/health-care) | 年次、疾患別 2000–2021。Blended、Detailed Diseases、MEPS Account。2021 後の更新は遅延表示 | XLSX。支出、治療患者、有病治療率、患者当たり支出、治療価格指数（表・分類ごと確認）。所在確認。生成AI期の近年系列には C02 と別個に利用 |
| C04 [CMS NHEA Historical](https://www.cms.gov/data-research/statistics-trends-and-reports/national-health-expenditure-data/historical) | 年次、2015–2024 を対象、最新実績 2024。全国の保健医療支出、サービス・支払者別 | 公表表/XLSX。名目ドル、人当たりドル、GDP 比。所在確認。CMS の将来推計は別管理。全国の精神疾患別支出には C02/C03 |
| C05 [CMS Physician Fee Schedule](https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files)、[BLS 医療 PPI](https://www.bls.gov/ppi/factsheets/producer-price-index-healthcare-factsheet.htm)、[CMS データ](https://data.cms.gov/) | PFS 年次/改訂（2015–2026 対象）、PPI 月次（系列別の開始期を確認）、利用は MEPS イベントと CMS 公開医療利用統計（一部 Medicare） | PFS のコード別 RVU/支払条件、PPI 指数、利用件数・人数。所在確認。診療報酬・取引価格・利用量は別の指標。CMS の利用データは対象保険・抑制・ラグを確認 |
| C06 [AHRQ Statistical Brief #539](https://meps.ahrq.gov/data_files/publications/st539/stat539.shtml) | 2019 年の MEPS 公式単年集計。成人精神疾患の指定範囲（薬物・アルコール等を含む CCSR MBD000–034）、支出のある人数と支出。民間非施設人口 | HTML/PDF、百万人、名目十億ドル。公表表抜粋。年齢別の分解検証と 2024 個票で再構成する際の参照 |
| C07 [BEA 掲載の著者研究](https://www.bea.gov/research/papers/2026/us-national-spending-mental-health-and-substance-use-disorder-treatment-driven)・[原論文 Exhibit 1](https://www.healthaffairs.org/doi/full/10.1377/hlthaff.2025.01351) | BEA HCSA 由来、2000–2021 のうち 2021 の精神疾患と気分障害 | HTML、名目十億ドル。公表表抜粋。MEPS C06 と対象・帰属が異なる |

## D. AI・労働市場

| ID・一次資料 | 対象・期間・頻度 | 取得方法、単位、確認状況 |
|---|---|---|
| D01 [Census BTOS 公表サイト](https://www.census.gov/hfp/btos/)、[API 仕様](https://www.census.gov/hfp/btos/downloads/BTOS%20API%20Reference%20Documentation.pdf)、[11 月 19 日リリース](https://cdn.www.census.gov/newsroom/press-releases/2026/btos-nov-19.html)、[2026 年 5 月公表の全国・産業値](https://www.census.gov/library/stories/2026/05/ai-use-businesses.html) | BTOS 本体は 2022 年以降、AI コア旧系列は 2023-09～2025 年、新系列は 2025-12-04 公表開始。隔週、全国・業種・地域等。直近リリース確認 2026-11-19 | Core Questions と Historical の AI Core Questions (Original) を別取得、配布表/API。事業者の加重割合 %、現利用と将来予想を別列。5 月 3 日終了回の 3 値を公表表抜粋。11 月配布表の数値・API と標準誤差列の抽出は未試験 |
| D02 [Eloundou ほか 原論文](https://arxiv.org/abs/2303.10130)、[著者の職業・タスクデータ](https://github.com/openai/GPTs-are-GPTs)、[Census BTOS AI 補足調査の研究](https://www.census.gov/library/working-papers/2026/adrm/CES-WP-26-25.html) | 職業別 LLM 曝露スコアは特定版の横断指標。BTOS 補足は調査対象期間限定、雇用への回答を含む場合も事業者集計 | 公開ファイル、スコア/比率、調査表。所在確認。SOC と Census 職業コードの対応表を版管理。曝露・利用・代替を別指標として保持 |
| D03 [BLS CPS Telework](https://www.bls.gov/cps/telework.htm)、[ACS 表 B08301](https://data.census.gov/table/ACSDT1Y2024.B08301) | 定常 CPS テレワーク設問は 2022-10～2026-10、月次。長期の代理は ACS 通勤の自宅勤務、年次、2015 以降（2020 標準 1 年推計は除く） | HTML/配布表/個票、就業者に占める % 等。所在確認。参照週の有償テレワークと通常の通勤方法は定義が異なる |
| D04 [BLS JOLTS](https://www.bls.gov/jlt/)、[2026-09 リリース](https://www.bls.gov/news.release/pdf/jolts.pdf)、[BLS CPI](https://www.bls.gov/news.release/cpi.htm)、[BEA GDP](https://www.bea.gov/data/gdp/gross-domestic-product) | 2015 以降。JOLTS 月次～2026-09、CPI 月次～2026-10、GDP 四半期～2026Q3（速報/改定版は保存） | 公表表/API。JOLTS は千件・%、求人は月末、解雇等・自発離職・総離職は月中。例 `JTS000000000000000JOL`（求人 SA）、CPI-U 全品目 `CUUR0000SA0`（NSA）。GDP は実質水準/成長率。所在確認。市場指標に障害別や解雇の AI 理由はない |

## E. 交絡・補助

| ID・一次資料 | 利用範囲と取得方法 |
|---|---|
| E01 [Census Population Estimates](https://www.census.gov/programs-surveys/popest.html)、[CPS 人口調整](https://www.bls.gov/cps/documentation.htm#pop) | 年次の年齢別人口、CPS は年次ウェイト変更・人口調整影響表。推計母集団が異なるため Census 総人口を CPS 率の分母に使わない。所在確認 |
| E02 [CDC Long COVID 監視](https://www.cdc.gov/long-covid/php/surveillance/index.html) | NHIS、HPS 等。2022 以降を主に年／波別で使い、成人の既往/現在、質問・年齢・地理別母数を区別。公式集計の所在確認。未観測期をゼロ扱いしない |
| E03 [Census SIPP 配布](https://www.census.gov/programs-surveys/sipp/data/datasets.html)、[2025 SIPP API メタデータ](https://api.census.gov/data/2025/sipp.html) | 月次状態を年次インタビューで収集した公開縦断個票。2025 版の所在を確認。給付受給の自己申告と雇用遷移の補助候補。申請・認定段階や AI 曝露の同時観測は未確認 |
| E04 [SSA 過去職評価変更](https://www.ssa.gov/news/en/press/releases/2024-06-26.html)、[筋骨格基準 Final Rule](https://www.govinfo.gov/content/pkg/FR-2020-12-03/pdf/2020-25250.pdf)、[SSA COLA](https://www.ssa.gov/oact/cola/colaseries.html) | 制度変更日と対象、給付の名目調整。官報/通達/年次パラメータを保存。[交絡要因と制度変更](confounding_factors.md) |
