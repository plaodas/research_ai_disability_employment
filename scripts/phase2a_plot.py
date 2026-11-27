"""Write standalone SVG time-series figures with explicit gaps and breaks."""
import csv
from datetime import date
from html import escape
from math import floor, ceil, log10

COLORS = ("#135a82", "#a94725", "#297762", "#74519c", "#7b5c2e", "#555b67")
CPS_EVENTS = (("2020-03", "COVID-19"), ("2022-01", "2020 Census controls"),
              ("2025-04", "sample redesign starts"), ("2025-10", "missing"),
              ("2025-11", "post-shutdown"), ("2026-01", "new controls"), ("2026-07", "redesign ends"))
CPS_NOTES = ("CPS, NSA. Annual January population controls affect levels. October 2025 is missing.",
             "Sample redesign (shaded): April 2025 to July 2026. Survey resumed in November 2025.",
             "Dotted markers: March 2020 (COVID-19), January 2022 and 2026 (population controls), October and November 2025.")
SSA_EVENTS = (("2020-03", "COVID-19"), ("2024-06", "SSA PRW"))


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def when(value):
    if len(value) == 4:
        value += "-07"
    if len(value) == 7:
        value += "-01"
    return date.fromisoformat(value).toordinal()


def svg_plot(path, title, panels, start, end, *, events=(), notes=(), monthly=False, redesign=False):
    width, panel_height = 1050, 205
    height = 85 + len(panels) * panel_height + 22 * len(notes)
    left, right = 100, 1020
    a, b = when(start), when(end)
    x = lambda t: left + (when(t) - a) * (right - left) / (b - a)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
           f'<title>{escape(title)}</title>', '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, sans-serif" fill="#15242e">']

    def label(px, py, value, size=13, anchor="start", color="#15242e", bold=False):
        weight = ' font-weight="bold"' if bold else ""
        out.append(f'<text x="{px:.2f}" y="{py:.2f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{weight}>{escape(str(value))}</text>')

    def line(x0, x1, y0, y1, color="#dce2e5", dash="", thick=1):
        opt = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<line x1="{x0:.2f}" x2="{x1:.2f}" y1="{y0:.2f}" y2="{y1:.2f}" stroke="{color}" stroke-width="{thick}"{opt}/>')

    label(35, 39, title, 24, bold=True)
    for i, (heading, traces) in enumerate(panels):
        top = 82 + panel_height * i
        bottom = top + 110
        label(left, top - 15, heading, 15, bold=True)
        values = [v for _, trace in traces for p, v in trace if v is not None and a <= when(p) <= b]
        lower, upper = (min(values), max(values)) if values else (0, 1)
        spread = upper - lower or max(abs(upper) * .1, 0.01)
        step = 10 ** floor(log10(spread / 4))
        step = next(j * step for j in (1, 2, 5, 10) if j * step >= spread / 4)
        lo, hi = floor((lower - .04 * spread) / step) * step, ceil((upper + .04 * spread) / step) * step
        scale = lambda v: top + (hi - v) * (bottom - top) / (hi - lo)
        if redesign:
            x0, x1 = x("2025-04"), x("2026-07")
            out.append(f'<rect x="{x0:.2f}" y="{top}" width="{x1-x0:.2f}" height="{bottom-top}" fill="#f2eee9"/>')
        for j in range(round((hi - lo) / step) + 1):
            v = lo + j * step
            y = scale(v)
            line(left, right, y, y)
            label(left - 9, y + 4, f"{0 if abs(v)<1e-9 else v:,.4g}", 11, "end", "#46606c")
        for yr in range(int(start[:4]), int(end[:4]) + 1):
            p = f"{yr}-01-01"
            if a <= when(p) <= b:
                line(x(p), x(p), bottom, bottom + 4)
                label(x(p), bottom + 17, yr, 11, "middle", "#46606c")
        for event, _ in events:
            if a <= when(event) <= b:
                line(x(event), x(event), top, bottom, "#9b8380", "3 3")
        for k, (name, trace) in enumerate(traces):
            color = COLORS[k % len(COLORS)]
            visible = [(p, v) for p, v in trace if a <= when(p) <= b]
            previous = None
            for p, v in visible:
                if v is None:
                    previous = None
                    continue
                if previous is not None and (not monthly or when(p) - when(previous[0]) <= 32):
                    line(x(previous[0]), x(p), scale(previous[1]), scale(v), color, thick=2)
                if not monthly or len(visible) < 18:
                    out.append(f'<circle cx="{x(p):.2f}" cy="{scale(v):.2f}" r="2.7" fill="{color}"/>')
                previous = (p, v)
            if len(traces) > 1:
                leg_x = left + k * (right - left) / len(traces)
                line(leg_x, leg_x + 18, bottom + 35, bottom + 35, color, thick=3)
                label(leg_x + 24, bottom + 39, name, 11)
    for k, note in enumerate(notes):
        label(left, height - 20 * (len(notes) - k), note, 11, color="#46606c")
    out.append("</g></svg>")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def build_plots(processed, dest):
    dest.mkdir(parents=True, exist_ok=True)
    series = read(processed / "series_transforms.csv")

    def trace(dataset, indicator, scope, adjustment, column="value", divider=1, frequency="monthly"):
        return [(r["period"], float(r[column]) / divider if r[column] else None) for r in series
                if (r["dataset"], r["indicator"], r["scope"], r["adjustment"])
                == (dataset, indicator, scope, adjustment) and r["frequency"] == frequency]

    def cps_traces(ind, group, adj="crude", col="value", divider=1):
        return [(label, trace("CPS", ind, f"{group}/{d}", adj, col, divider))
                for d, label in ((1, "With a disability"), (2, "Without a disability"))]

    month_start, month_end = "2015-01", "2026-10"
    for group, filename in (("16-64", "16-64"), ("25-54", "25-54"), ("16+", "16-plus")):
        panels = [(label + " (%)", cps_traces(ind, group))
                  for ind, label in (("employment_rate", "Employment"), ("unemployment_rate", "Unemployment"),
                                     ("participation_rate", "Labor force participation"), ("nilf_rate", "Not in labor force"))]
        panels.append(("Age-standardized employment (%)", cps_traces("employment_rate", group, "standardized_2015")))
        svg_plot(dest / f"cps_rates_{filename}.svg", f"CPS labor force indicators | ages {group}",
                 panels, month_start, month_end, events=CPS_EVENTS, notes=CPS_NOTES,
                 monthly=True, redesign=True)

    defs = (("population", "Population"), ("employed", "Employed"), ("unemployed", "Unemployed"),
            ("nilf", "Not in labor force"))
    for d, title in ((1, "With a disability"), (2, "Without a disability")):
        panels = [(label + " (millions)", [(title, trace("CPS", ind, f"16-64/{d}", "crude", divider=1e6))])
                  for ind, label in defs]
        svg_plot(dest / f"cps_levels_{d}.svg", f"CPS levels, ages 16-64 | {title}", panels,
                 month_start, month_end, events=CPS_EVENTS, notes=CPS_NOTES, monthly=True, redesign=True)
    panels = [
        ("Population with a disability (%)", [(g, trace("CPS", "population_share", g + "/1", "crude"))
                                               for g in ("16-64", "25-54", "16+")]),
        ("Employment level (2015 mean = 100)", cps_traces("employed", "16-64", col="index_2015")),
        ("Employment level (year-over-year change, %)", cps_traces("employed", "16-64", col="yoy_percent")),
    ]
    svg_plot(dest / "cps_comparison.svg", "CPS disability prevalence and employment", panels,
             month_start, month_end, events=CPS_EVENTS, notes=CPS_NOTES, monthly=True, redesign=True)

    item_labels = (("PEDISEAR", "Hearing"), ("PEDISEYE", "Vision"), ("PEDISREM", "Cognition"),
                   ("PEDISPHY", "Mobility"), ("PEDISDRS", "Self-care"), ("PEDISOUT", "Independent living"))
    panels = [(label, [(name, [(r["period"], float(r["value"]) / divisor) for r in series
                               if r["dataset"] == "CPS_item" and r["scope"] == "16-64"
                               and r["indicator"] == ind and r["unit"] == unit])
                      for ind, name in item_labels])
              for label, unit, divisor in (("Prevalence (% of valid answers)", "percent", 1),
                                           ("Weighted population (millions)", "persons", 1e6))]
    svg_plot(dest / "cps_items.svg", "CPS disability items | ages 16-64", panels,
             month_start, month_end, events=CPS_EVENTS, notes=CPS_NOTES, monthly=True, redesign=True)

    nilf = read(processed / "cps_nilf.csv")
    panels = []
    for d, group in (("1", "With a disability"), ("2", "Without a disability")):
        for reasons in (("retired", "disabled", "ill"),
                        ("school", "home_family", "other", "unknown")):
            traces = [(reason.replace("_", " ").capitalize(),
                       [(r["period"], float(r["share_of_nilf"])) for r in nilf
                        if r["age_band"] == "16-64" and r["disability"] == d
                        and r["reason"] == reason and r["share_of_nilf"]]) for reason in reasons]
            panels.append((f"{group} (% of people outside the labor force)", traces))
    svg_plot(dest / "cps_nilf.svg", "Reported reasons for being outside the labor force | ages 16-64",
             panels, month_start, month_end, events=CPS_EVENTS, notes=CPS_NOTES,
             monthly=True, redesign=True)

    panels = []
    for p, scope in (("SSDI", "disabled_workers_oact"), ("SSI", "blind_disabled")):
        for ind in ("applications", "awards", "recipients"):
            panels.append((f"{p} {ind} (millions)", [(p, trace(p, ind, scope, "as_published", divider=1e6, frequency="annual"))]))
    svg_plot(dest / "ssa_annual.svg", "SSA annual series | SSDI workers and SSI blind or disabled", panels,
             "2015-01", "2025-12", events=SSA_EVENTS, notes=(
                 "Applications and awards are yearly flows. Recipients are December stocks.",
                 "Dotted lines mark March 2020 and June 2024. SSI application counts are rounded to thousands.",
                 "Program eligibility and counting methods differ. Some beneficiaries appear in both programs.",
             ))
    panels = []
    for p, scope in (("SSDI", "disabled_workers_oact"), ("SSI", "blind_disabled")):
        for ind in ("applications", "awards"):
            panels.append((f"{p} {ind} per 100,000 July 1 U.S. residents",
                           [(p, trace(p, ind + "_per_100k_residents", scope, "July1_PEP", frequency="annual"))]))
    svg_plot(dest / "ssa_population_rates.svg", "SSA applications and awards per resident", panels,
             "2015-01", "2025-12", events=SSA_EVENTS, notes=(
                 "Contextual rates use total U.S. resident population. Program coverage differs from the denominator.",
             ))
    panels = []
    for ind, label, divider in (("applications", "Applications (thousands, SSDI)", 1000),
                                ("awards", "Awards (thousands)", 1000),
                                ("recipients", "Recipients (millions)", 1e6)):
        traces = [("SSDI", trace("SSDI", ind, "disabled_workers_oact", "as_published", divider=divider))]
        if ind != "applications":
            traces.append(("SSI", trace("SSI", ind, "blind_disabled", "as_published", divider=divider)))
        panels.append((label, traces))
    svg_plot(dest / "ssa_monthly.svg", "SSA monthly administrative counts", panels, month_start,
             month_end, events=SSA_EVENTS, monthly=True, notes=(
                 "SSDI application months contain four or five reporting weeks. Counts are unadjusted.",
                 "Dotted lines mark COVID-19 onset and the June 2024 past relevant work rule.",
             ))

    panels = []
    for ind, label in (("unemployment_rate", "Overall unemployment (%, seasonally adjusted)"),
                       ("job_openings", "Job openings (millions, SA)"),
                       ("layoffs_and_discharges", "Layoffs and discharges (millions, SA)"),
                       ("quits", "Quits (millions, SA)"),
                       ("total_separations", "Total separations (millions, SA)"),
                       ("telework_rate_at_work", "Telework among people at work (%, not seasonally adjusted)")):
        points = [(r["period"], float(r["value"]) / (1000 if "millions" in label else 1))
                  for r in series if r["dataset"] == "BLS" and r["indicator"] == ind]
        panels.append((label, [(ind, points)]))
    svg_plot(dest / "bls_context.svg", "U.S. labor market context", panels, month_start, month_end,
             events=CPS_EVENTS, notes=("See breakpoints.csv for CPS events (unemployment and telework).",
                                       "JOLTS establishment estimates are available through September 2026."),
             monthly=True)

    ssa = read(processed / "ssa_series.csv")

    def components(program, indicator, categories, denominator):
        total = {r["period"]: float(r["value"]) for r in ssa if r["program"] == program
                 and r["indicator"] == denominator[0] and r["category"] == denominator[1]
                 and r["scope"] == denominator[2] and r["value"]}
        return [(label, [(r["period"], 100 * float(r["value"]) / total[r["period"]])
                         for r in ssa if r["program"] == program and r["indicator"] == indicator
                         and r["category"] == category and r["value"] and r["period"] in total])
                for category, label in categories]

    diagnoses = (("Musculoskeletal system and connective tissue", "Musculoskeletal"),
                 ("Depressive, bipolar, and related disorders", "Depressive / bipolar"),
                 ("Autism spectrum disorders", "Autism spectrum"))
    panels = [
        ("SSDI awards, age composition (%)",
         components("SSDI", "awards_age", (("under50", "Under 50"), ("50plus", "Age 50+")),
                    ("awards", "all", "disabled_workers_asr"))),
        ("SSI awards ages 18-64, selected age groups (%)",
         components("SSI", "awards_age", (("50–59", "50-59"), ("60–64", "60-64")),
                    ("awards_diagnosis", "Total", "18_64_asr"))),
        ("SSDI awards, selected diagnoses (%)",
         components("SSDI", "awards_diagnosis", diagnoses,
                    ("awards_diagnosis", "Total", "disabled_workers_asr"))),
        ("SSI awards ages 18-64, selected diagnoses (%)",
         components("SSI", "awards_diagnosis", diagnoses,
                    ("awards_diagnosis", "Total", "18_64_asr"))),
    ]
    svg_plot(dest / "ssa_prw_composition.svg", "SSA award composition around the 2024 work-history rule",
             panels, "2022-01", "2025-12", events=(("2024-06-22", "PRW rule"),),
             notes=("2024 totals span both rule regimes. SSDI age is evaluated at entitlement.",
                    "Shares describe awards for a calendar year. The panels do not identify rule effects."))
    btos = read(processed / "btos_ai.csv")
    versions = (("original_production", "Production of goods/services"),
                ("broad_ai_wording", "Any business function (AI)"),
                ("broad_si_wording", "Any business function (SI wording)"))
    panels = [(label, [(vlabel, sorted((r["collection_end"], float(r["percent"])) for r in btos
                                       if r["indicator"] == ind and r["wording"] == v and r["answer"] == "yes"))
                       for v, vlabel in versions])
              for ind, label in (("current_use", "Current use (% of businesses)"),
                                 ("expected_use", "Expected use within six months (%)"))]
    svg_plot(dest / "btos_use.svg", "BTOS national AI / SI use by questionnaire wording",
             panels, "2023-09", "2026-12", events=(("2025-11-17", "broad scope"), ("2026-10-19", "SI wording")),
             monthly=True, notes=("Date corresponds to the end of collection. Lines stop at wording changes.",))
