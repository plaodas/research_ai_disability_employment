# 米国の障害申告・就業・障害給付の基礎時系列

米国の公開統計を使ったPhase 2Aの探索的調査。資料基準日は2026年11月27日。結果と限界は [研究報告書](REPORT.md)、資料と版は [出典一覧](docs/source_inventory.md) および [原資料マニフェスト](data/phase2a/processed/source_manifest.csv) に記載しています。図はすべて `data/phase2a/figures/`、集計済みCSVは `data/phase2a/processed/` にあります。

[データ品質](docs/data_quality_report.md) · [公開前確認](docs/publication_review.md) · [権利と出典](RIGHTS.md) · [再調査の条件](PLAN.md)

## 集計済みCSVから図表を再現する

Python 3.9以上。ネットワーク接続は不要です。

```bash
python3 -B scripts/phase2a.py --figures-only
python3 -B -m unittest discover -s tests -v
```

図の再生成は同梱CSVを入力とします。テストはデータの整合、保存された公表値との差、SSAの版や分母などを確認します。公開版の `REVIEW_PACKAGE.json` は原資料の省略範囲を示し、テストは未収録の原ファイルを対象外とします。公開版から原資料の一致や原個票の集計を独立に検証するには、原資料を別途取得してください。

## CPS原個票から再集計する

1. [原資料マニフェスト](data/phase2a/processed/source_manifest.csv) の `file` 列を使い、保存版の元ファイルを `data/phase2a/raw/` 以下の同じ相対位置に置きます。CPS完全月次ファイル141点とレイアウトのほか、SSAの表抜粋、BTOS旧・新・産業別ブック、人口推計とBLS API応答が必要です。2025年10月のCPSは調査未実施です。
2. 同じ原資料を持っている場合は、公開版のマーカー `REVIEW_PACKAGE.json` を取り除いた上で `python3 -B -m unittest discover -s tests -v` を実行し、サイズとSHA-256を保存版と照合します。
3. 出力が必要な場合は別の作業コピーで `python3 -B scripts/phase2a.py` を実行します。同梱済みの加工CSV・図表を生成します。

取得コードは `python3 -B scripts/phase2a.py --root ./recheck --download` で別の保存先を指定できます。登録済みのURLから取得を試み、結果は `recheck/processed/download_status.csv` に記録されます。外部資料が更新されるとハッシュが異なる場合があります。SSAの取得URLは公式原表への導線で、集計が使用する `*.web.txt` はSSAの版・行・列を確認した保存抜粋です。完全な保存版はこの公開用リポジトリに含まれません。集計と検証上の詳細は [品質報告](docs/data_quality_report.md) を参照してください。

## 権利

独自コードと独自図表の表示案、外部統計と原資料の扱いは [RIGHTS.md](RIGHTS.md) を参照してください。
