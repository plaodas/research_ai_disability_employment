"""Source registry and readers for Phase 2A."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from calendar import month_abbr
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote
from urllib.request import Request, urlopen
from zipfile import ZipFile

from phase2a_cps import CUTOFF, MISSING, periods, write_csv

CENSUS = "https://www2.census.gov/programs-surveys/cps/datasets"
BLS = "https://api.bls.gov/publicAPI/v2/timeseries/data"
BTOS = "https://www.census.gov/hfp/btos/downloads"
SSA = "https://www.ssa.gov"
BLS_SERIES = {
    "LNS14000000": ("unemployment_rate", "percent"),
    "JTS000000000000000JOL": ("job_openings", "thousand_jobs"),
    "JTS000000000000000LDL": ("layoffs_and_discharges", "thousand_events"),
    "JTS000000000000000QUL": ("quits", "thousand_events"),
    "JTS000000000000000TSL": ("total_separations", "thousand_events"),
    "LNU00074597": ("disabled_population_16plus", "thousand_persons"),
    "LNU02074597": ("disabled_employed_16plus", "thousand_persons"),
    "LNU0201B46B": ("telework_rate_at_work", "percent"),
    # Optional independent comparison, available for the current window.
    "LNU02000000": ("employed_16plus", "thousand_persons"),
    "LNU00000000": ("population_16plus", "thousand_persons"),
}
SSA_URLS = {
    "dib": f"{SSA}/oact/STATS/dibStat.html",
    "dib_annual": f"{SSA}/oact/STATS/dibStat.html",
    "insured": f"{SSA}/OACT/STATS/table6c7.html",
    "ssdi_cohort": f"{SSA}/policy/docs/statcomps/di_asr/2025/sect04.pdf",
    "ssi_cohort": f"{SSA}/policy/docs/statcomps/ssi_asr/2025/sect10.html",
    "ssi_awards": f"{SSA}/policy/docs/statcomps/ssi_asr/2025/sect09.html",
    "ssi_recipients": f"{SSA}/policy/docs/statcomps/ssi_asr/2025/sect01.html",
    "ssi_termination": f"{SSA}/policy/docs/statcomps/ssi_asr/2025/sect11.html",
    "ssdi_annual_tables": f"{SSA}/policy/docs/statcomps/di_asr/2025/sect03.html",
    "ssa_monthly_recheck": f"{SSA}/policy/docs/statcomps/ssi_monthly/2026-10/table01.html",
    "ssdi_workbook": f"{SSA}/policy/docs/statcomps/di_asr/2025/di_asr25.xlsx",
    "dds": f"{SSA}/disability/data/SSA-SA-MOWL.csv",
    "dds_dates": f"{SSA}/disability/data/SSA_DATES1.csv",
    "ssi_workbook": f"{SSA}/policy/docs/statcomps/ssi_asr/2025/ssi_asr25.xlsx",
}
FIXED = {
    "pop/NST-EST2025-ALLDATA.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/NST-EST2025-ALLDATA.csv",
    "pop/nst-est2019-alldata.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/national/totals/nst-est2019-alldata.csv",
    "btos/questionnaire.pdf": "https://www2.census.gov/data/experimental-data-products/business-trends-and-outlook-survey/questionnaire.pdf","btos/AI-original.xlsx": f"{BTOS}/AI%20Core%20Questions.xlsx",
         "btos/National.xlsx": f"{BTOS}/National.xlsx",
         "btos/Sector.xlsx": f"{BTOS}/Sector.xlsx",
         **{f"ssa/{n}{Path(url).suffix}": url for n, url in SSA_URLS.items()}}
DATE = "2026-11-27"


def index_url(year):
    return f"{CENSUS}/{year}/basic/"


def bls_url(name):
    series, first, last = Path(name).stem.rsplit("_", 2)
    return f"{BLS}/{series}?startyear={first}&endyear={last}"


def source_url(rel, path):
    name = rel.as_posix()
    if name.startswith("cps/"):
        base = index_url(rel.parts[1])
        return base if rel.name == "index.html" else base + rel.name.replace(" ", "%20")
    if name.startswith("bls/"):
        return bls_url(rel.name)
    if name.endswith(".web.txt"):
        return re.search(r"\((https://[^ )]+)\)$", path.open(encoding="utf-8").readline().strip()).group(1)
    if name in FIXED:
        return FIXED[name]
    snapshot = path.with_name(path.stem + ".web.txt")
    return source_url(snapshot.relative_to(path.parents[1]), snapshot)


def fetch_one(task):
    path, url, refresh = task
    if path.exists() and not refresh:
        return path.name, "cached", ""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    error = ""
    for query in ("", "?download=1") if path.suffix == ".gz" else ("",):
        try:
            request = Request(url + query, headers={"Accept-Encoding": "identity",
                                                    "User-Agent": "Phase2A research dataset retrieval"})
            with urlopen(request, timeout=45) as response, part.open("wb") as stream:
                if response.status != 200:
                    raise ValueError(f"expected HTTP 200, got {response.status}")
                while block := response.read(1024 * 1024):
                    stream.write(block)
            with part.open("rb") as stream:
                signature = stream.read(12)
            if path.suffix == ".gz" and (signature[:2] not in (b"\x1f\x8b", b"PK") or part.stat().st_size < 2_000_000):
                raise ValueError("incomplete gzip response")
            if path.suffix == ".xlsx" and not signature.startswith(b"PK"):
                raise ValueError("expected XLSX archive")
            if path.suffix == ".pdf" and not signature.startswith(b"%PDF"):
                raise ValueError("expected PDF")
            part.replace(path)
            return path.name, "downloaded", ""
        except (OSError, ValueError) as exc:
            error = str(exc)
            part.unlink(missing_ok=True)
    return path.name, "failed", error


def download(raw, output, workers, refresh):
    tasks = [(raw / "cps" / str(y) / "index.html", index_url(y), refresh) for y in range(2015, 2027)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        status = list(pool.map(fetch_one, tasks))
        files = set()
        for y in range(2015, 2027):
            index = raw / "cps" / str(y) / "index.html"
            if index.exists():
                for link in re.findall(r'href="([^"]+\.txt)"', index.read_text(), re.I):
                    files.add((y, unquote(link)))
        for p in periods():
            if p != MISSING:
                y, m = p.split("-")
                files.add((int(y), f"{month_abbr[int(m)].lower()}{y[2:]}pub.dat.gz"))
        for y, name in sorted(files):
            tasks.append((raw / "cps" / str(y) / name, index_url(y) + name.replace(" ", "%20"), refresh))
        for series in BLS_SERIES:
            for a, b in (((2022, 2026),) if series == "LNU0201B46B" else ((2015, 2024), (2025, 2026))):
                name = f"{series}_{a}_{b}.json"
                tasks.append((raw / "bls" / name, bls_url(name), refresh))
        tasks.extend((raw / name, url, refresh) for name, url in FIXED.items())
        known = set(FIXED.values())
        for path in sorted((raw / "ssa").glob("*.web.txt")):
            url = source_url(path.relative_to(raw), path)
            if url in known:
                continue
            known.add(url)
            name = path.name.removesuffix(".web.txt") + Path(url).suffix
            tasks.append((raw / "ssa" / name, url, refresh))
        status.extend(pool.map(fetch_one, tasks[12:]))
    write_csv(output / "download_status.csv", ("file", "status", "detail"), status)
    return sum(state == "failed" for _, state, _ in status)


def manifest(raw, output, acquired_on=DATE):
    def entry(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                digest.update(block)
        rel = path.relative_to(raw)
        return rel.as_posix(), path.stat().st_size, digest.hexdigest(), source_url(rel, path), acquired_on

    write_csv(output / "source_manifest.csv", ("file", "bytes", "sha256", "url", "acquired_on"),
              (entry(p) for p in sorted(raw.rglob("*")) if p.is_file() and p.suffix != ".part"))


def bls_rows(raw):
    for path in sorted(raw.glob("*.json")):
        series_id = path.name.split("_")[0]
        if series_id not in BLS_SERIES:
            continue
        indicator, unit = BLS_SERIES[series_id]
        reply = json.loads(path.read_text())
        if reply["status"] != "REQUEST_SUCCEEDED":
            continue  # retain the upstream request failure in raw and coverage checks
        series, = reply["Results"]["series"]
        if reply["status"] != "REQUEST_SUCCEEDED" or series["seriesID"] != series_id or not series["data"]:
            raise ValueError(path)
        for datum in sorted(series["data"], key=lambda row: (row["year"], row["period"])):
            period = f"{datum['year']}-{datum['period'][1:]}"
            if datum["period"] == "M13" or period > CUTOFF or datum["value"] == "-":
                continue
            notes = "|".join(item.get("text", item.get("code", "")) for item in datum["footnotes"] if item)
            yield (period, series_id, indicator, unit, "NSA" if series_id.startswith("LNU") else "SA",
                   float(datum["value"]), notes, path.name)


XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheet(path, number):
    """Yield physical row number and column-letter keyed values from one OOXML sheet."""
    with ZipFile(path) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ["".join(t.text or "" for t in item.iter(XML + "t"))
                       for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        xml = ET.fromstring(book.read(f"xl/worksheets/sheet{number}.xml"))
        for row in xml.iter(XML + "row"):
            values = {}
            for cell in row:
                column = re.match(r"[A-Z]+", cell.attrib["r"]).group()
                kind = cell.get("t")
                value = cell.findtext(XML + "v")
                if kind == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(XML + "t"))
                if kind == "s":
                    value = strings[int(value)]
                if value is not None:
                    values[column] = value
            yield int(row.attrib["r"]), values
