"""Aggregate Census Basic Monthly CPS records without exporting person records."""
import csv
import gzip
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from zipfile import ZipFile

ITEMS = ("PEDISEAR", "PEDISEYE", "PEDISREM", "PEDISPHY", "PEDISDRS", "PEDISOUT")
FLAGS = tuple("PX" + item[2:] for item in ITEMS)
AGES = ("16-19", "20-24", "25-34", "35-44", "45-54", "55-64", "65+")
GROUPS = {"16-64": AGES[:-1], "25-54": AGES[2:5], "16+": AGES}
BASE_FIELDS = ("HRMONTH", "HRYEAR4", "HRMIS", "PRTAGE", "PEMLR", "PRDISFLG",
               "PWCMPWGT", "PENLFACT", "PUSLFPRX", *ITEMS, *FLAGS)
CORE = ("population", "employed", "unemployed", "nilf")
CUTOFF = "2026-10"
MISSING = "2025-10"


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def periods(start=2015, end=2026):
    return [f"{y}-{m:02d}" for y in range(start, end + 1) for m in range(1, 13)
            if f"{y}-{m:02d}" <= CUTOFF]


def age_band(age):
    return next(band for limit, band in zip((19, 24, 34, 44, 54, 64, 99), AGES)
                if age <= limit)


def layout_for(root, period):
    y = int(period[:4])
    layout_year = {2016: 2015, 2018: 2017, 2019: 2017}.get(y, y)
    options = sorted(p for p in (root / str(layout_year)).glob("*.txt")
                     if "record_layout" in p.name.lower() and not p.name.startswith("cps_dd"))
    if y == 2022:
        options = [p for p in options if p.name.startswith("2022")]
    if y == 2024:
        options = [p for p in options if p.name.startswith("May") == (period == "2024-05")]
    if len(options) != 1:
        raise ValueError(f"{period}: expected one verified layout, found {options}")
    return options[0]


def parse_layout(path, fields):
    positions = {}
    for line in path.read_text(encoding="latin-1").replace("\x96", "-").split("\n"):
        name = line.split(maxsplit=1)[0] if line.strip() else ""
        if name not in fields:
            continue
        pair = re.search(r"(\d+)\s*-\s*(\d+)\s*$", line)
        if not pair:
            pair = re.search(r"(\d+)\s+(\d+)\s*$", line)
        if not pair:
            continue
        lo, hi = map(int, pair.groups())
        field = slice(lo - 1, hi)
        if name in positions and positions[name] != field:
            raise ValueError(f"{path}: ambiguous field {name}")
        positions[name] = field
    if set(fields) - positions.keys():
        raise ValueError(f"{path}: absent fields {set(fields) - positions.keys()}")
    return tuple(positions[name] for name in fields)


@contextmanager
def records(path):
    with path.open("rb") as stream:
        signature = stream.read(2)
    if signature == b"PK":
        # Census delivered a ZIP under the January 2024 .dat.gz URL.
        with ZipFile(path) as archive:
            member, = (name for name in archive.namelist() if name.endswith(".dat"))
            with archive.open(member) as stream:
                yield stream
    else:
        with gzip.open(path, "rb") as stream:
            yield stream


def aggregate(task):
    path, layout, period = task
    telework = period >= "2024-06"
    fields = BASE_FIELDS + (("PTTLWK",) if telework else ())
    positions = parse_layout(layout, fields)
    mo, yr, mis_s, age_s, mlr_s, dis_s, w_s, act_s, proxy_s = positions[:9]
    items_s = positions[9:15]
    flags_s = positions[15:21]
    month, year = period[5:].encode(), period[:4].encode()
    counts, raw, audit = Counter(), Counter(), Counter()
    age_bands = {age: age_band(age) for age in range(16, 100)}
    state = {1: "employed", 2: "employed", 3: "unemployed", 4: "unemployed",
             5: "nilf", 6: "nilf", 7: "nilf"}
    reasons = {1: "disabled", 2: "ill", 3: "school", 4: "home_family",
               5: "retired", 6: "other"}
    with records(path) as stream:
        for line in stream:
            audit["records"] += 1
            if line[mo].strip().zfill(2) != month or line[yr].strip() != year:
                raise ValueError(f"{path}: wrong record period")
            age = int(line[age_s])
            if age < 16:
                continue
            band = age_bands[age]
            w = int(line[w_s])
            labor = int(line[mlr_s])
            if w <= 0 or labor not in state:
                audit["outside_weighted_labor_universe"] += 1
                continue
            d = int(line[dis_s])
            if d not in (1, 2):
                audit["unknown_disability"] += 1
                d = 0
            counts[band, d, "population"] += w
            counts[band, d, state[labor]] += w
            raw[band, d, "population"] += 1
            raw[band, d, state[labor]] += 1
            mis = int(line[mis_s])
            proxy = int(line[proxy_s])
            values = tuple(int(line[s]) for s in items_s)
            audit[f"proxy_mis{mis}_code{proxy}"] += 1
            for name, flag, value in zip(ITEMS, flags_s, values):
                audit[f"{name}_mis{mis}_allocation{int(line[flag])}"] += 1
                if value in (1, 2):
                    counts[band, -1, name + "_valid"] += w
                    raw[band, -1, name + "_valid"] += 1
                if value == 1:
                    counts[band, -1, name] += w
                    raw[band, -1, name] += 1
            if d in (1, 2) and (d == 1) != (1 in values):
                audit["disability_item_mismatch"] += 1
            if labor >= 5:
                reason = {5: "retired", 6: "disabled"}.get(labor)
                if reason is None:
                    reason = reasons.get(int(line[act_s]), "unknown")
                counts[band, d, "nilf_reason_" + reason] += w
                raw[band, d, "nilf_reason_" + reason] += 1
            if telework and labor == 1:
                answer = int(line[positions[-1]])
                if answer in (1, 2):
                    counts[band, -1, "telework_valid"] += w
                    raw[band, -1, "telework_valid"] += 1
                if answer == 1:
                    counts[band, -1, "telework"] += w
                    raw[band, -1, "telework"] += 1
    if audit["records"] < 30_000:
        raise ValueError(f"{path}: incomplete or inconsistent CPS file: {audit}")
    return period, counts, raw, audit


def pct(n, d):
    return 100 * n / d if d else None


def measures(count, band, d):
    p, e, u, n = (count[band, d, key] for key in CORE)
    return {"population": p / 10000, "employed": e / 10000,
            "unemployed": u / 10000, "nilf": n / 10000,
            "labor_force": (e + u) / 10000,
            "employment_rate": pct(e, p), "unemployment_rate": pct(u, e + u),
            "participation_rate": pct(e + u, p), "nilf_rate": pct(n, p)}


def build(raw_root, output, workers):
    from calendar import month_abbr
    tasks = []
    coverage = []
    for period in periods():
        year, month = period.split("-")
        name = f"{month_abbr[int(month)].lower()}{year[2:]}pub.dat.gz"
        path = raw_root / year / name
        if period == MISSING or not path.exists():
            reason = "not_collected_shutdown" if period == MISSING else "file_unavailable"
            coverage.append((period, reason, name, "", ""))
            continue
        layout = layout_for(raw_root, period)
        coverage.append((period, "observed", name, layout.name, path.stat().st_size))
        tasks.append((path, layout, period))
    write_csv(output / "cps_coverage.csv", ("period", "status", "source_file", "layout", "bytes"), coverage)
    cps, items, reasons, audits, telework = [], [], [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(aggregate, tasks))
    base = Counter()
    for period, counts, _, _ in results:
        if period.startswith("2015-"):
            base.update(counts)
    complete_base = sum(period.startswith("2015-") for period, *_ in results) == 12
    for period, counts, raw, audit in results:
        for group, bands in {**GROUPS, **{band: (band,) for band in AGES}}.items():
            totals = Counter()
            n = Counter()
            for (band, d, key), value in counts.items():
                if band in bands:
                    totals[group, d, key] += value
            for (band, d, key), value in raw.items():
                if band in bands:
                    n[d, key] += value
            known = sum(totals[group, d, "population"] for d in (1, 2))
            for d in (1, 2, 0):
                metrics = measures(totals, group, d)
                metrics["population_share"] = pct(totals[group, d, "population"], known) if d else None
                for key, value in metrics.items():
                    cps.append((period, group, d, key, "crude", value, n[d, "population"]))
                if group in GROUPS and d and complete_base:
                    for key in ("employment_rate", "unemployment_rate", "participation_rate", "nilf_rate"):
                        weight_keys = ("employed", "unemployed") if key == "unemployment_rate" else ("population",)
                        weights = [sum(base[b, k, m] for k in (1, 2) for m in weight_keys) for b in bands]
                        rates = [measures(counts, b, d)[key] for b in bands]
                        rate = (sum(w * r for w, r in zip(weights, rates)) / sum(weights)
                                if all(r is not None for r in rates) else None)
                        cps.append((period, group, d, key, "standardized_2015", rate, n[d, "population"]))
                for (g, code, key), value in sorted(totals.items()):
                    if g == group and code == d and key.startswith("nilf_reason_"):
                        reasons.append((period, group, d, key[12:], value / 10000,
                                        pct(value, totals[group, d, "nilf"]), n[d, key]))
            for item in ITEMS:
                value, valid = totals[group, -1, item], totals[group, -1, item + "_valid"]
                items.append((period, group, item, value / 10000, valid / 10000,
                              pct(value, valid), n[-1, item], n[-1, item + "_valid"]))
            if group == "16+" and period >= "2024-06":
                value, valid = totals[group, -1, "telework"], totals[group, -1, "telework_valid"]
                telework.append((period, value / 10000, valid / 10000, pct(value, valid)))
        audits.extend((period, key, value) for key, value in sorted(audit.items()))
    write_csv(output / "cps_monthly.csv", ("period", "age_band", "disability", "indicator",
              "adjustment", "value", "sample_population"), cps)
    write_csv(output / "cps_items.csv", ("period", "age_band", "item", "persons", "valid_persons",
              "percent", "sample_yes", "sample_valid"), items)
    write_csv(output / "cps_nilf.csv", ("period", "age_band", "disability", "reason", "persons",
              "share_of_nilf", "sample_count"), reasons)
    write_csv(output / "cps_response_audit.csv", ("period", "indicator", "records"), audits)
    write_csv(output / "cps_telework.csv", ("period", "persons", "valid_persons_at_work", "percent"), telework)
