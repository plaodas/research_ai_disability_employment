"""Acquire or reproduce the November 2026 Phase 2A review data."""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean

import phase2a_cps as cps
from phase2a_sources import DATE, bls_rows, download, manifest, sheet
from phase2a_diagnosis import diagnosis_profile
from phase2a_ssa import FIELDS, finish, read_display, table_cells, numeric

ROOT = Path(__file__).resolve().parents[1] / "data" / "phase2a"

BREAKS = [
    ("CPS", "each January", "Annual population controls; levels not chained", "https://www.bls.gov/cps/documentation.htm"),
    ("CPS", "2020-03", "COVID-19: collection disruption and employment misclassification", "https://www.bls.gov/covid19/effects-of-covid-19-pandemic-and-response-on-the-employment-situation-news-release.htm"),
    ("CPS", "2022-01", "Population controls use 2020 Census blended base", "https://www.bls.gov/cps/documentation.htm#pop"),
    ("CPS", "2025-04/2026-07", "2020 Census sample redesign phased in", "https://www.bls.gov/cps/methods/sample_redesign_2025.htm"),
    ("CPS", "2025-10", "No observation: federal shutdown", "https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm"),
    ("CPS", "2025-04", "Use July 2025 reissued April weights", "https://www.census.gov/programs-surveys/cps/data/datasets/cps-basic-footnotes.html"),
    ("CPS", "2025-11", "Post-shutdown weighting and survey operations", "https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm"),
    ("CPS", "2026-01", "New population controls; BLS revised January with February release", "https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm"),
    ("SSA", "2024-06", "Past relevant work rule effective 2024-06-22; June is mixed", "https://www.ssa.gov/OP_Home/rulings/di/02/SSR2024-02-di-02.html"),
    ("SSA", "2020-03", "COVID-19; SSI administrative adjustments affect terminations", "https://www.ssa.gov/policy/docs/statcomps/ssi_asr/2025/sect11.html"),
    ("SSA", "2020", "ADHD diagnostic recoding in statistical reports", "https://www.ssa.gov/policy/docs/statcomps/ssi_asr/"),
    ("BTOS", "2025-11-17", "Collection of broad any-function AI wording starts", "https://www.census.gov/library/stories/2026/05/ai-use-businesses.html"),
    ("BTOS", "2026-10-19", "Collection under SI wording starts", "https://www.census.gov/programs-surveys/btos/about/faq.html"),
]


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def btos_rows(root):
    configs = (("AI-original.xlsx", 15, {"7": "current_use", "24": "expected_use"}),
               ("National.xlsx", 5, {"7": "current_use", "28": "expected_use", "8": "employee_gen_si"}))
    for file, date_sheet, metrics in configs:
        path = root / file
        if not path.exists():
            continue
        est = dict(sheet(path, 1))
        se = dict(sheet(path, 2))
        waves = {}
        for row, cells in sheet(path, date_sheet):
            if row == 1:
                continue
            if date_sheet == 15:
                wave = cells.get("A", "")
                if not wave.isdigit():
                    continue
                dates = tuple(datetime.strptime(cells[col], "%m/%d/%Y").date().isoformat() for col in "BCDE") + ("",)
            else:
                wave = cells.get("D", "")
                if not wave.isdigit():
                    continue
                dates = tuple((date(1899, 12, 30) + timedelta(days=int(float(cells[col])))).isoformat()
                              if col in cells and cells[col] else "" for col in "EFGHI")
            waves[wave] = dates
        for row, cells in est.items():
            q = cells.get("A")
            answer = cells.get("D", "").lower().replace(" ", "_")
            if q not in metrics or answer not in ("yes", "no", "do_not_know"):
                continue
            if (se[row].get("A"), se[row].get("C")) != (q, cells.get("C")):
                raise ValueError(f"BTOS estimate/SE alignment at {file} row {row}")
            for col, wave in est[1].items():
                v = cells.get(col, "")
                if wave not in waves or not v.endswith("%"):
                    continue
                collection, end, ref_start, ref_end, released = waves[wave]
                if released and released > DATE:
                    continue
                version = ("original_production" if date_sheet == 15 else
                           "broad_si_wording" if collection >= "2026-10-19" else "broad_ai_wording")
                yield (wave, *waves[wave], version, q, metrics[q], answer, float(v[:-1]),
                       float(se[row][col][:-1]), file, f"{col}{row}")


def btos_phase1_crosscheck(root, btos):
    target, = (r for r in btos if r[2] == "2026-05-03" and r[8] == "current_use"
               and r[9] == "yes" and r[12] == "National.xlsx")
    check = [(target[2], target[0], "national", target[10], target[12], target[13])]
    if (root / "Sector.xlsx").exists():
        workbook = dict(sheet(root / "Sector.xlsx", 1))
        col, = (name for name, wave in workbook[1].items() if wave == target[0])
        sectors = {"51": "information", "52": "finance_and_insurance"}
        for row, cells in workbook.items():
            if cells.get("A") in sectors and (cells.get("B"), cells.get("D")) == ("7", "1"):
                check.append((target[2], target[0], sectors[cells["A"]], float(cells[col][:-1]),
                              "Sector.xlsx", f"{col}{row}"))
    return check


def population(raw):
    for file in sorted(raw.glob("*.csv")):
        with file.open(encoding="latin-1", newline="") as stream:
            national, = (r for r in csv.DictReader(stream) if r["NAME"] == "United States")
        for y in range(2015, 2026):
            col = f"POPESTIMATE{y}"
            if col in national:
                yield str(y), int(national[col]), file.name, col


def write_comparison(out, bls, micro, raw):
    official = {(p, key): val for p, _, key, _, _, val, *_ in bls}
    actual = {(r["period"], r["disability"], r["indicator"]): float(r["value"])
              for r in micro if r["age_band"] == "16+" and r["disability"] in ("1", "2")
              and r["adjustment"] == "crude"}
    outrows = []
    for p in cps.periods():
        for key, ind in (("disabled_population_16plus", "population"),
                         ("disabled_employed_16plus", "employed"), ("population_16plus", "population"),
                         ("employed_16plus", "employed")):
            if (p, key) not in official or (p, "1", ind) not in actual:
                continue
            value = actual[p, "1", ind] / 1000
            if key in ("population_16plus", "employed_16plus"):
                value += actual[p, "2", ind] / 1000
            source = official[p, key]
            outrows.append((p, key, value, source, value - source, 100 * (value - source) / source, "BLS API"))
    mappings = {195: "population", 196: "labor_force", 197: "participation_rate", 198: "employed",
                199: "employment_rate", 200: "unemployed", 201: "unemployment_rate", 202: "nilf"}
    for line, row in read_display(raw / "ssa", "a6"):
        ind = mappings.get(int(line))
        if ind is None or ("2026-10", "1", ind) not in actual:
            continue
        for d, col in (("1", 2), ("2", 4)):
            source = numeric(table_cells(row)[col])
            value = actual["2026-10", d, ind] / (1 if ind.endswith("rate") else 1000)
            outrows.append(("2026-10", f"{ind}_{d}", value, source, value - source,
                            100 * (value - source) / source, "A-6"))
    work = defaultdict(dict)
    for line, row in read_display(raw / "ssa", "a6"):
        index = int(line)
        columns = {204: "labor_force", 206: "employed", 208: "unemployed", 210: "nilf",
                   212: "labor_force", 214: "employed", 216: "unemployed", 218: "nilf"}
        if index in columns:
            for d, col in (("1", 2), ("2", 4)):
                key = columns[index]
                work[d][key] = work[d].get(key, 0) + numeric(table_cells(row)[col])
    for d, published in work.items():
        published["population"] = published["labor_force"] + published["nilf"]
        for r in micro:
            if (r["period"] == "2026-10" and r["age_band"] == "16-64" and r["disability"] == d
                    and r["adjustment"] == "crude" and r["indicator"] in published):
                value = float(r["value"]) / 1000
                source = published[r["indicator"]]
                outrows.append(("2026-10", f"{r['indicator']}_16-64_{d}", value, source,
                                value - source, 100 * (value - source) / source, "A-6 sex rows summed"))
    year_actual = defaultdict(list)
    for r in micro:
        if r["period"].startswith("2025-") and r["adjustment"] == "crude" and r["value"]:
            year_actual[r["age_band"], r["disability"], r["indicator"]].append(float(r["value"]))
    annual_table = dict(read_display(raw / "ssa", "cps_annual_table1"))
    age_rows = {"16+": (193,), "16-64": (197,), "25-54": (200, 201, 202)}
    for age, indices in age_rows.items():
        for d, offset in (("1", 0), ("2", 24)):
            for indicator, col in (("population", 1), ("labor_force", 2),
                                   ("employed", 4), ("unemployed", 6), ("nilf", 8)):
                if any(str(i + offset) not in annual_table for i in indices):
                    continue
                values = year_actual[age, d, indicator]
                if len(values) != 11:
                    continue
                source = sum(numeric(table_cells(annual_table[str(i + offset)])[col]) for i in indices)
                value = mean(values) / 1000
                outrows.append(("2025", f"{indicator}_{age}_{d}", value, source, value - source,
                                100 * (value - source) / source, "2025 disability annual Table 1"))
    cps.write_csv(out / "cps_public_comparison.csv",
                  ("period", "indicator", "puf", "official", "difference", "relative_difference_pct", "source"), outrows)


def transformed(series):
    """Output levels, same-month YoY, and series explicitly eligible for a 2015 index."""
    for key, points in sorted(series.items()):
        frequency, _, indicator, scope, adjustment, unit = key
        baseline = [v for p, v in points.items() if p[:4] == "2015"]
        eligible = (len(baseline) == (12 if frequency == "monthly" else 1)
                    and frequency in ("annual", "monthly") and not scope.startswith("cohort")
                    and indicator not in ("awards_age_implied", "terminations_reason")
                    and not (frequency == "monthly" and key[1] == "SSDI"
                             and indicator in ("applications", "initial_dds_receipts", "applications_per_100k_cps16")))
        base = mean(baseline) if eligible else None
        for period, value in sorted(points.items()):
            prior = f"{int(period[:4]) - 1:04d}{period[4:]}"
            previous = points.get(prior)
            index = 100 * value / base if base else None
            yoy = 100 * (value / previous - 1) if previous else None
            pp = value - previous if unit == "percent" and previous is not None else None
            yield (*key, period, value, index, yoy, pp)


def build_tables(raw, out):
    bls = list(bls_rows(raw / "bls"))
    aux = [r for r in bls if r[1].startswith(("LNS", "JTS")) or r[1] == "LNU0201B46B"]
    cps.write_csv(out / "bls_aux_monthly.csv",
                  ("period", "series_id", "indicator", "unit", "adjustment", "value", "footnote", "source"), aux)
    btos = sorted(btos_rows(raw / "btos"))
    cps.write_csv(out / "btos_ai.csv", ("wave", "collection_start", "collection_end", "reference_start",
                  "reference_end", "release_date", "wording", "question_id", "indicator", "answer",
                  "percent", "standard_error_pp", "workbook", "cell"), btos)
    if btos:
        cps.write_csv(out / "btos_phase1_crosscheck.csv", ("collection_end", "wave", "scope", "percent",
                      "workbook", "cell"), btos_phase1_crosscheck(raw / "btos", btos))
    pop = list(population(raw / "pop"))
    cps.write_csv(out / "us_resident_population.csv", ("year", "persons_july1", "source", "column"), pop)
    pop_annual = {y: val for y, val, *_ in pop}
    pop_monthly = {p: v * 1000 for p, sid, _, _, _, v, *_ in bls if sid == "LNU00000000"}
    micro = list(rows(out / "cps_monthly.csv"))
    write_comparison(out, bls, micro, raw)
    series = defaultdict(dict)

    def put(key, period, val):
        if val is not None:
            if period in series[key] and series[key][period] != float(val):
                raise ValueError(f"Conflicting series rows at {period} {key}")
            series[key][period] = float(val)

    for r in micro:
        if r["value"] and r["disability"] != "0":
            indicator = r["indicator"]
            unit = "percent" if indicator.endswith(("rate", "share")) else "persons"
            put(("monthly", "CPS", indicator, r["age_band"] + "/" + r["disability"], r["adjustment"], unit),
                r["period"], r["value"])
    for r in rows(out / "cps_items.csv"):
        for metric in ("persons", "percent"):
            if r[metric]:
                put(("monthly", "CPS_item", r["item"], r["age_band"], "crude", metric), r["period"], r[metric])
    for p, sid, indicator, unit, adjustment, val, *rest in aux:
        put(("monthly", "BLS", indicator, sid, adjustment, unit), p, val)
    ssa = finish(raw / "ssa", out)
    diagnosis_profile(ssa, out)
    policy = []
    for prog, p, freq, scope, ind, cat, unit, val, table, *location in ssa:
        if val is None:
            continue
        scope_key = ("cohort/" if freq == "filing_cohort" else "") + scope
        if cat == "all":
            put((freq, prog, ind, scope_key, "as_published", unit), p, val)
        if ind in ("applications", "awards"):
            if freq == "annual" and cat == "all" and p in pop_annual:
                put((freq, prog, ind + "_per_100k_residents", scope, "July1_PEP", "per_100k"),
                    p, val * 100_000 / pop_annual[p])
            if freq == "monthly" and prog == "SSDI" and p in pop_monthly:
                put((freq, prog, ind + "_per_100k_cps16", scope, "CPS_civilian_16plus", "per_100k"),
                    p, val * 100_000 / pop_monthly[p])
        if ("2022" <= p[:4] <= "2026"
                and ind in ("applications", "awards", "awards_age_share", "awards_age", "awards_diagnosis", "awards_diagnosis_broad")
                and freq != "filing_cohort"):
            if freq == "annual":
                window = "mixed" if p == "2024" else "pre" if p < "2024" else "post"
            elif freq == "quarterly":
                window = "mixed" if p == "2024-Q2" else "pre" if p < "2024-Q2" else "post"
            else:
                window = "mixed" if p == "2024-06" else "pre" if p < "2024-06" else "post"
            policy.append((prog, p, freq, scope, ind, cat, unit, val, window, table, *location))
    insured = {p: v for _, p, _, scope, ind, _, _, v, *_ in ssa if ind == "insured_workers"}
    for prog, p, freq, scope, ind, cat, _, val, *_ in ssa:
        if prog == "SSDI" and scope == "disabled_workers_oact" and freq == "annual" and p in insured and ind in ("applications", "awards"):
            put((freq, prog, ind + "_per_1000_insured_dec", scope, "4.C2_Dec", "per_1000"), p, val * 1000 / insured[p])
    cps.write_csv(out / "ssa_prw_observations.csv", (*FIELDS[:8], "policy_window", *FIELDS[8:]), policy)
    cps.write_csv(out / "series_transforms.csv",
                  ("frequency", "dataset", "indicator", "scope", "adjustment", "unit", "period",
                   "value", "index_2015", "yoy_percent", "yoy_pp"), transformed(series))
    cps.write_csv(out / "breakpoints.csv", ("series", "period", "event", "source"), BREAKS)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-cps", action="store_true", help="Reuse existing processed CPS CSVs")
    ap.add_argument("--skip-manifest", action="store_true")
    ap.add_argument("--figures-only", action="store_true",
                    help="Render figures from the published processed CSVs")
    args = ap.parse_args()
    raw, out = args.root / "raw", args.root / "processed"
    if args.figures_only:
        if args.download or args.refresh or args.skip_cps or args.skip_manifest:
            ap.error("--figures-only cannot be combined with acquisition or aggregation options")
        from phase2a_plot import build_plots
        build_plots(out, args.root / "figures")
        return
    if args.download:
        failed = download(raw, out, args.workers, args.refresh)
        print(f"Download failures: {failed}. See download_status.csv.")
        return
    if not args.skip_cps:
        cps.build(raw / "cps", out, args.workers)
    build_tables(raw, out)
    if not args.skip_manifest:
        manifest(raw, out)
    from phase2a_plot import build_plots
    build_plots(out, args.root / "figures")


if __name__ == "__main__":
    main()
