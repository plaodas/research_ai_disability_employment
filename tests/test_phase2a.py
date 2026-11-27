import csv
import hashlib
import json
import unittest
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "phase2a"
TABLES = DATA / "processed"
MONTHS = {f"{year}-{month:02d}" for year in range(2015, 2027)
          for month in range(1, 11 if year == 2026 else 13)}
CPS_MONTHS = MONTHS - {"2025-10"}


def records(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def is_cps_microdata(row):
    return row["file"].startswith("cps/") and row["file"].endswith(".dat.gz")


def package_info():
    marker = ROOT / "REVIEW_PACKAGE.json"
    return json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else {}


class Phase2AQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cps = records(TABLES / "cps_monthly.csv")
        cls.ssa = records(TABLES / "ssa_series.csv")
        cls.bls = records(TABLES / "bls_aux_monthly.csv")
        cls.transforms = records(TABLES / "series_transforms.csv")

    def test_cps_coverage_and_classification(self):
        coverage = records(TABLES / "cps_coverage.csv")
        self.assertEqual({r["period"] for r in coverage}, MONTHS)
        self.assertEqual({r["period"] for r in coverage if r["status"] == "observed"}, CPS_MONTHS)
        self.assertEqual([r["status"] for r in coverage if r["period"] == "2025-10"], ["not_collected_shutdown"])
        audit = records(TABLES / "cps_response_audit.csv")
        self.assertEqual(sum(r["indicator"] == "records" for r in audit), 141)
        self.assertFalse(any(r["indicator"] in ("unknown_disability", "disability_item_mismatch") for r in audit))

    def test_cps_counts_and_rates_close(self):
        buckets = defaultdict(dict)
        for r in self.cps:
            if r["adjustment"] == "crude" and r["disability"] != "0":
                buckets[r["period"], r["age_band"], r["disability"]][r["indicator"]] = float(r["value"])
        self.assertEqual(len(buckets), 141 * 10 * 2)
        for bucket in buckets.values():
            p, e, u, n = (bucket[k] for k in ("population", "employed", "unemployed", "nilf"))
            self.assertAlmostEqual(p, e + u + n, places=5)
            self.assertAlmostEqual(bucket["employment_rate"], 100 * e / p)
            self.assertAlmostEqual(bucket["unemployment_rate"], 100 * u / (e + u))
            self.assertAlmostEqual(bucket["participation_rate"] + bucket["nilf_rate"], 100)

    def test_n_labor_reasons_and_disability_items(self):
        nilf = {(r["period"], r["age_band"], r["disability"]): float(r["value"]) for r in self.cps
                if r["adjustment"] == "crude" and r["indicator"] == "nilf" and r["disability"] != "0"}
        reasons = defaultdict(float)
        for r in records(TABLES / "cps_nilf.csv"):
            reasons[r["period"], r["age_band"], r["disability"]] += float(r["persons"])
        self.assertEqual(set(nilf), set(reasons))
        for key in nilf:
            self.assertAlmostEqual(reasons[key], nilf[key], places=5)
        items = records(TABLES / "cps_items.csv")
        self.assertEqual(len(items), 141 * 10 * 6)
        for r in items:
            self.assertAlmostEqual(float(r["percent"]), 100 * float(r["persons"]) / float(r["valid_persons"]))

    def test_public_cps_comparison(self):
        comparisons = records(TABLES / "cps_public_comparison.csv")
        for indicator, tolerance in (("disabled_population_16plus", 0.30),
                                     ("disabled_employed_16plus", 0.45), ("population_16plus", 0.001)):
            series = [r for r in comparisons if r["indicator"] == indicator]
            self.assertEqual({r["period"] for r in series}, CPS_MONTHS)
            self.assertLess(max(abs(float(r["relative_difference_pct"])) for r in series), tolerance)
        self.assertEqual(sum(r["source"] == "A-6 sex rows summed" for r in comparisons), 10)
        telework = {r["period"]: float(r["value"]) for r in self.bls if r["indicator"] == "telework_rate_at_work"}
        for r in records(TABLES / "cps_telework.csv"):
            self.assertLess(abs(float(r["percent"]) - telework[r["period"]]), 0.15)

    def test_bls_and_btos_coverage(self):
        for name in ("job_openings", "layoffs_and_discharges", "quits", "total_separations"):
            self.assertEqual({r["period"] for r in self.bls if r["indicator"] == name}, MONTHS - {"2026-10"})
        self.assertEqual({r["period"] for r in self.bls if r["indicator"] == "unemployment_rate"}, CPS_MONTHS)
        btos = defaultdict(list)
        for r in records(TABLES / "btos_ai.csv"):
            btos[r["wording"], r["wave"], r["indicator"]].append(float(r["percent"]))
            self.assertGreater(float(r["standard_error_pp"]), 0)
        for values in btos.values():
            self.assertLess(abs(sum(values) - 100), 0.16)
        self.assertEqual({k[0] for k in btos}, {"original_production", "broad_ai_wording", "broad_si_wording"})
        observed = {r["scope"]: float(r["percent"]) for r in records(TABLES / "btos_phase1_crosscheck.csv")}
        expected = {r["scope"]: float(r["value"]) for r in records(ROOT / "data" / "sample" / "health_ai.csv")
                    if r["source_id"] == "D01"}
        self.assertEqual(observed, expected)

    def test_same_month_and_index_gates(self):
        indexed, yoy_october = [], []
        for r in self.transforms:
            if (r["dataset"], r["scope"], r["indicator"], r["adjustment"]) == (
                    "CPS", "16-64/1", "employment_rate", "standardized_2015"):
                if r["period"].startswith("2015-"):
                    indexed.append(float(r["index_2015"]))
                if r["period"] == "2026-10":
                    yoy_october.append(r["yoy_percent"])
            if r["frequency"] == "monthly" and r["dataset"] == "SSDI" and r["indicator"] == "applications":
                self.assertEqual(r["index_2015"], "")
        self.assertEqual(yoy_october, [""])
        self.assertEqual(len(indexed), 12)
        self.assertAlmostEqual(mean(indexed), 100)

    def test_ssa_monthly_coverage_and_unique_rows(self):
        keys = [tuple(r[k] for k in ("program", "period", "frequency", "scope", "indicator", "category", "unit"))
                for r in self.ssa]
        self.assertEqual(len(keys), len(set(keys)))
        for program, measures in (("SSDI", ("applications", "initial_dds_receipts", "awards", "recipients")),
                                  ("SSI", ("awards", "recipients"))):
            for measure in measures:
                periods = {r["period"] for r in self.ssa if r["frequency"] == "monthly"
                           and r["program"] == program and r["indicator"] == measure and r["value"]}
                self.assertEqual(periods, MONTHS)

    def test_ssa_cohorts_close_and_recover_phase1_values(self):
        cohorts = defaultdict(dict)
        for r in self.ssa:
            if r["frequency"] == "filing_cohort":
                cohorts[r["program"], r["scope"], r["period"]][r["indicator"]] = float(r["value"])
        self.assertEqual(len(cohorts), 40)
        for r in cohorts.values():
            self.assertEqual(r["applications"], sum(r[k] for k in (
                "pending", "technical_denials", "medical_denials", "nonmedical_after_medical_denial",
                "awards", "nonmedical_after_allowance")))
            self.assertLess(abs(r["award_rate"] - 100 * r["awards"] / (r["applications"] - r["pending"])), 0.051)
            allowed = r["awards"] + r["nonmedical_after_allowance"]
            decided = allowed + r["medical_denials"] + r["nonmedical_after_medical_denial"]
            self.assertLess(abs(r["allowance_rate"] - 100 * allowed / decided), 0.051)
        for r in records(ROOT / "data" / "sample" / "ssa_cohorts.csv"):
            scope = "workers" if r["program"] == "SSDI" else "blind_disabled_18_64"
            observed = cohorts[r["program"], scope, r["filing_year"]]
            for key in ("applications", "awards", "pending", "technical_denials", "medical_denials"):
                self.assertEqual(observed[key], int(r[key]))

    def test_ssa_snapshots_independent_rows(self):
        observed = {(r["program"], r["period"], r["indicator"]): float(r["value"])
                    for r in self.ssa if r["frequency"] == "monthly" and r["value"]}
        for phase1 in records(ROOT / "data" / "sample" / "ssa_monthly.csv"):
            for name in ("applications", "receipts", "awards", "recipients", "terminations"):
                if phase1[name]:
                    indicator = "initial_dds_receipts" if name == "receipts" else name
                    self.assertEqual(observed[phase1["program"], phase1["period"], indicator], float(phase1[name]))
        december = {r["period"]: float(r["value"]) for r in self.ssa
                    if (r["frequency"], r["program"], r["indicator"]) == ("annual", "SSI", "recipients")}
        for year, value in december.items():
            self.assertEqual(observed["SSI", year + "-12", "recipients"], value)

    def test_policy_scope_and_published_exact_age_totals(self):
        policy = records(TABLES / "ssa_prw_observations.csv")
        self.assertTrue(all(r["policy_window"] == "mixed" for r in policy if r["period"] == "2024-06"))
        self.assertTrue(all(r["policy_window"] == "mixed" for r in policy if r["period"] == "2024"))
        totals = defaultdict(float)
        for r in self.ssa:
            if (r["program"], r["indicator"], r["category"]) == ("SSDI", "awards_age", "all"):
                totals[r["period"]] += float(r["value"])
            if r["program"] == "SSDI" and r["indicator"] == "awards_age" and r["category"] in ("under50", "50plus"):
                totals[r["period"]] -= float(r["value"])
        self.assertEqual(len(totals), 11)
        self.assertEqual(set(totals.values()), {0})

    def test_packaged_sources_and_figures(self):
        manifest = records(TABLES / "source_manifest.csv")
        self.assertEqual(sum(is_cps_microdata(r) for r in manifest), 141)
        check_missing = package_info().get("source_snapshot") != "manifest_only"
        for row in manifest:
            if not is_cps_microdata(row) and (check_missing or (DATA / "raw" / row["file"]).is_file()):
                self.assert_source_integrity(row)
        self.assertGreaterEqual(len(list((DATA / "figures").glob("*.svg"))), 14)

    def assert_source_integrity(self, row):
        path = DATA / "raw" / row["file"]
        self.assertEqual(int(row["bytes"]), path.stat().st_size, path)
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        self.assertEqual(digest.hexdigest(), row["sha256"], path)

    def test_cps_microdata_integrity(self):
        if package_info().get("cps_microdata") == "omitted":
            self.skipTest("軽量レビュー版ではCPS完全月次個票141ファイルを省略")
        for row in records(TABLES / "source_manifest.csv"):
            if is_cps_microdata(row):
                self.assert_source_integrity(row)


if __name__ == "__main__":
    unittest.main()
