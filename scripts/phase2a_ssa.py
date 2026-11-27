"""Build SSA series from saved displays of primary publication tables."""
import re
from calendar import month_name
from collections import defaultdict

from phase2a_cps import write_csv

APPS = ("applications", "initial_dds_receipts", "awards", "recipients", "terminations")
COHORT = ("applications", "pending", "technical_denials", "medical_denials",
          "nonmedical_after_medical_denial", "awards", "nonmedical_after_allowance",
          "award_rate", "allowance_rate")
AGE_SSDI = ("under_30", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-61", "62-FRA")
DIAG_GROUPS = ("total", "congenital", "endocrine", "infectious", "injuries",
               "mental", "intellectual", "mental_other", "neoplasms", "blood",
               "circulatory", "digestive", "genitourinary", "musculoskeletal",
               "nervous_senses", "respiratory", "skin", "other", "unknown")
END_SSI = ("total", "excess_income", "death", "whereabouts_unknown", "excess_resources",
           "public_institution", "failed_to_furnish_report", "outside_us",
           "no_longer_disabled", "other")
SSI_AP_AGE = ("0-17", "18-34", "35-49", "50-64", "65-74", "75+")
FIELDS = ("program", "period", "frequency", "scope", "indicator", "category", "unit",
          "value", "table", "source_file", "source_row", "source_column")


def read_display(root, name):
    path = root / (name + ".web.txt")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines()[2:]:
        if "\t" in line:
            loc, text = line.split("\t", 1)
            yield loc, text


def numeric(cell):
    cell = cell.strip().replace(",", "")
    return float(cell) if re.fullmatch(r"\d+(?:\.\d+)?", cell) else None


def table_cells(row):
    return [c.strip() for c in row.split("|")]


def year_rows(root, file, lo=0, hi=10000):
    for loc, row in read_display(root, file):
        if lo <= int(loc) <= hi and re.match(r"20(?:1[5-9]|2[0-5])\b", row):
            values = table_cells(row) if "|" in row else row.split()
            yield loc, values[0][:4], values[1:]


def finish(raw, out):
    output = []

    def save(program, period, freq, scope, ind, cat, unit, value, table, name, row, col):
        output.append((program, period, freq, scope, ind, cat, unit, value, table,
                       name + ".web.txt", row, col))

    recipient_periods = set()
    for loc, row in read_display(raw, "dib"):
        values = row.split()
        y = values[0]
        second = values[1]
        if second == ".....":
            period, freq = y, "annual"
        elif second.startswith("Q"):
            period, freq = f"{y}-{second}", "quarterly"
        else:
            period, freq = f"{y}-{list(month_name).index(next(m for m in month_name if m.startswith(second))):02d}", "monthly"
        for indicator, index in zip(APPS, (2, 3, 4, 8, 10)):
            if freq == "monthly" and indicator != "terminations":
                continue
            save("SSDI", period, freq, "disabled_workers_oact", indicator, "all", "count",
                 numeric(values[index]), "DIB main", "dib", loc, index - 1)

    for name, indicators in (("dib_g1", APPS[:3]), ("dib_g2", ("recipients",))):
        for loc, row in read_display(raw, name):
            label, *values = table_cells(row)
            month, year = label.split()
            period = f"{year}-{list(month_name).index(month):02d}"
            if name == "dib_g2":
                recipient_periods.add(period)
            for i, (indicator, value) in enumerate(zip(indicators, values), 1):
                save("SSDI", period, "monthly", "disabled_workers_oact", indicator, "all",
                     "count", numeric(value), name.upper(), name, loc, i)

    for loc, row in read_display(raw, "dib"):
        match = re.match(r"(20\d\d) ([A-Z][a-z]{2}) ", row)
        if not match:
            continue
        y, abbreviation = match.groups()
        mon = next(i for i, name in enumerate(month_name) if name.startswith(abbreviation))
        period = f"{y}-{mon:02d}"
        if period not in recipient_periods:
            save("SSDI", period, "monthly", "disabled_workers_oact", "recipients", "all",
                 "count", numeric(row.split()[8]), "DIB main", "dib", loc, 7)
    for loc, year, values in year_rows(raw, "insured"):
        save("SSDI", year, "annual", "disabled_workers_oact", "awards_per_1000_insured_official",
             "all", "per_1000", numeric(values[3]), "6.C7", "insured", loc, 4)
    for loc, year, values in year_rows(raw, "insured_pop"):
        save("SSDI", year, "annual", "insured_december", "insured_workers",
             "all", "count", numeric(values[0]) * 1000, "4.C2", "insured_pop", loc, 1)

    for program, file, table, lo, hi, scope in (
        ("SSDI", "ssdi_cohort_html", "60", 115, 124, "workers"),
        ("SSI", "ssi_cohort", "69", 65, 74, "blind_disabled_all_ages"),
        ("SSI", "ssi_cohort", "69", 99, 108, "blind_disabled_under18"),
        ("SSI", "ssi_cohort", "69", 133, 142, "blind_disabled_18_64"),
    ):
        for loc, year, values in year_rows(raw, file, lo, hi):
            for i, (indicator, value) in enumerate(zip(COHORT, values), 1):
                save(program, year, "filing_cohort", scope, indicator, "all",
                     "percent" if indicator.endswith("rate") else "count",
                     numeric(value), table, file, loc, i)

    for file, indicator, table in (("ssi_stock", "applications", "IV.B1"),
                                   ("ssi_flows", "new_recipients", "IV.B2")):
        for loc, year, cells in year_rows(raw, file):
            values = [c for c in cells if c]
            for i, cat in enumerate((*SSI_AP_AGE, "all")):
                col = i if cat != "all" else 8
                val = numeric(values[col])
                if val is not None:
                    save("SSI", year, "annual", "blind_disabled", indicator, cat, "count",
                         val * 1000, table, file, loc, col + 1)
    for loc, year, values in year_rows(raw, "ssi_blind_stock"):
        save("SSI", year, "annual", "blind_disabled", "recipients", "all", "count",
             numeric(values[2]) + numeric(values[3]), "7.A9", "ssi_blind_stock", loc, "3+4")
    for file, ind, table in (("ssi_app", "applications", "57"), ("ssi_awards", "awards", "63")):
        for loc, year, values in year_rows(raw, file, 59, 72):
            for col, cat in ((0, "all"), (1, "under18"), (3, "18-64"), (5, "65+")):
                save("SSI", year, "annual", "all_eligibility", ind, cat, "count",
                     numeric(values[col]), table, file, loc, col + 1)

    for loc, year, values in year_rows(raw, "ssdi_age"):
        total = numeric(values[0])
        save("SSDI", year, "annual", "disabled_workers_asr", "awards", "all",
             "count", total, "39", "ssdi_age", loc, 1)
        for k, cat in enumerate(AGE_SSDI, 2):
            share = numeric(values[k])
            save("SSDI", year, "annual", "disabled_workers_asr", "awards_age_share",
                 cat, "percent", share, "39", "ssdi_age", loc, k + 1)
            save("SSDI", year, "annual", "disabled_workers_asr", "awards_age_implied",
                 cat, "approx_count", round(total * share / 100), "39", "ssdi_age", loc, f"1*{k + 1}")
    for name, age, table in (("ssdi_age_exact_table40", "all", "40"),
                             ("ssdi_age_exact_young", "under50", "41"),
                             ("ssdi_age_exact_old", "50plus", "42")):
        for loc, year, values in year_rows(raw, name):
            for c, (label, value) in enumerate(zip(DIAG_GROUPS, values), 1):
                indicator = "awards_age" if label == "total" else "awards_diagnosis_broad"
                cat = age if label == "total" else f"{age}/{label}"
                save("SSDI", year, "annual", "disabled_workers_asr", indicator, cat,
                     "count", numeric(value), table, name, loc, c)

    for y in range(2015, 2026):
        name = {2024: "ssdi_prior_diag", 2025: "ssdidiag"}.get(y, f"ssdi_diag_{y}")
        in_mental = False
        for loc, row in read_display(raw, name):
            if "|" in row:
                cells = table_cells(row)
            else:
                label, sep, rest = re.split(r"(\s+(?=[\d,]+\s))", row, maxsplit=1) if re.search(r"\s+(?=[\d,]+\s)", row) else (row, "", "")
                cells = [label] + rest.split()
            if len(cells) < 5 or numeric(cells[1]) is None:
                continue
            label = cells[0]
            if label.lower().startswith("subtotal"):
                break
            if label.startswith(("Autistic", "Autism")):
                in_mental = True
            elif label == "Neoplasms":
                in_mental = False
            if label == "Other" and in_mental:
                label = "Other mental disorders"
            save("SSDI", str(y), "annual", "disabled_workers_asr", "awards_diagnosis", label,
                 "count", numeric(cells[3]), "37", name, loc, 3)
        name = {2024: "ssdi_prior_end", 2025: "ssdi_end"}.get(y, f"ssdi_end_{y}")
        for loc, row in read_display(raw, name):
            cells = table_cells(row)
            if len(cells) == 10 and numeric(cells[2]) is not None:
                label = re.sub(r"\s*\^\{[^}]+\}", "", cells[0]).strip()
                save("SSDI", str(y), "annual", "disabled_workers_asr", "terminations_reason", label,
                     "count", numeric(cells[2]), "50", name, loc, 2)
    for name, first_row, last_row, program_years in (
        ("ssi_awards", 122, 162, range(2017, 2026)),
        ("ssi_prior_awards", 0, 10000, range(2009, 2018)),
    ):
        for loc, row in read_display(raw, name):
            if not first_row <= int(loc) <= last_row:
                continue
            cells = table_cells(row)
            if len(cells) != len(program_years) + 1 or not all(numeric(v) is not None for v in cells[1:]):
                continue
            for i, (y, val) in enumerate(zip(program_years, cells[1:]), 1):
                if not 2015 <= y <= (2016 if name == "ssi_prior_awards" else 2025):
                    continue
                label = re.sub(r"\s*\^\{[^}]+\}", "", cells[0]).strip()
                if re.fullmatch(r"\d+[–-]\d+", label):
                    indicator = "awards_age"
                else:
                    indicator = "awards_diagnosis"
                if label in ("Men", "Women", "Citizen", "Noncitizen", "Characteristic"):
                    continue
                save("SSI", str(y), "annual", "18_64_asr", indicator, label, "count",
                     numeric(val), "65", name, loc, i)
    for name, lo, hi, scope in (
        ("ssi_prior_2016", 119, 119, "all_eligibility"),
        ("ssi_prior_2016", 130, 130, "under18"),
        ("ssi_end_2015_age", 141, 141, "18_64"),
        ("ssi_end_2015_age", 152, 152, "65plus"),
        ("ssi_termination", 120, 129, "all_eligibility"),
        ("ssi_termination", 131, 140, "under18"),
        ("ssi_termination", 142, 151, "18_64"),
        ("ssi_termination", 153, 162, "65plus"),
    ):
        for loc, year, values in year_rows(raw, name, lo, hi):
            for i, (category, value) in enumerate(zip(END_SSI, values), 1):
                save("SSI", year, "annual", scope, "terminations_reason", category,
                     "count", numeric(value), "77", name, loc, i)

    monthly_awards = defaultdict(dict)
    for path in sorted(raw.glob("ssi_year_*.web.txt")):
        name = path.name.removesuffix(".web.txt")
        _, _, year, indicator = name.split("_")
        table = "2" if indicator == "recipients" else "8"
        for loc, row in read_display(raw, name):
            cells = table_cells(row)
            period = f"{year}-{list(month_name).index(cells[0]):02d}"
            value = numeric(cells[3])
            save("SSI", period, "monthly", "blind_disabled", indicator, "all", "count",
                 value, table, name, loc, 3)
            if indicator == "awards":
                monthly_awards[year][period] = value
    for path in sorted(raw.glob("ssi_monthly_*.web.txt")):
        name = path.name.removesuffix(".web.txt")
        period = name.removeprefix("ssi_monthly_")
        for loc, row in read_display(raw, name):
            cells = table_cells(row)
            if cells[0] not in ("recipients", "awards") or len(cells) != 8:
                continue
            value = numeric(cells[4])
            save("SSI", period, "monthly", "blind_disabled", cells[0], "all", "count",
                 value, "1", name, loc, 3)
            if cells[0] == "awards" and value is not None:
                monthly_awards[period[:4]][period] = value
    for year, values in sorted(monthly_awards.items()):
        if len(values) == 12:
            source = "ssi_year_" + year + "_awards" if year < "2021" else "ssi_monthly_" + year + "-12"
            table = "8 (sum of monthly rows)" if year < "2021" else "1 (12 monthly tables)"
            save("SSI", year, "annual", "blind_disabled", "awards", "all", "count",
                 sum(values.values()), table, source,
                 "sum of the 12 months", 3)
    write_csv(out / "ssa_series.csv", FIELDS, sorted(output, key=lambda r: r[:7]))
    return output
