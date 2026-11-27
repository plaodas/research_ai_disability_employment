"""Calendar-year awards by primary diagnostic group, with counts and shares."""
from collections import defaultdict
from phase2a_cps import write_csv

MENTAL_ALIASES = {
    "Autistic disorders": "autism_spectrum",
    "Autism spectrum disorders": "autism_spectrum",
    "Intellectual disability": "intellectual_disorders",
    "Intellectual disorders": "intellectual_disorders",
    "Mood disorders": "depressive_bipolar_related",
    "Depressive, bipolar, and related disorders": "depressive_bipolar_related",
    "Organic mental disorders": "neurocognitive",
    "Neurocognitive disorders": "neurocognitive",
    "Schizophrenic and other psychotic disorders": "schizophrenia_psychotic",
    "Schizophrenia spectrum and other psychotic disorders": "schizophrenia_psychotic",
    "Developmental disorders": "developmental",
    "Childhood and adolescent disorders not elsewhere classified": "childhood_other",
    "Other mental disorders": "mental_other",
}
MATCHED = {"Musculoskeletal system and connective tissue": "musculoskeletal",
           "Circulatory system": "circulatory", "Neoplasms": "neoplasms",
           "Nervous system and sense organs": "nervous_senses", "Unknown": "unknown"}


def diagnosis_profile(ssa, output):
    annual = defaultdict(dict)
    sources = {}
    for program, year, frequency, scope, indicator, category, unit, value, table, file, row, col in ssa:
        if frequency != "annual" or indicator not in ("awards_diagnosis", "awards_diagnosis_broad"):
            continue
        if indicator == "awards_diagnosis_broad" and category != "all/mental":
            continue
        if indicator == "awards_diagnosis" and category not in MENTAL_ALIASES and category not in MATCHED and category != "Total":
            continue
        k = (program,year,scope)
        label = (MENTAL_ALIASES | MATCHED | {"all/mental":"mental_total", "Total":"all"}).get(category)
        annual[k][label] = value
        sources[k,label] = (table, file, row, col, category)
    data = []
    for (program, year, scope), values in sorted(annual.items()):
        denominator = values["all"]
        if program == "SSI":
            subgroups = sorted(set(MENTAL_ALIASES.values()))
            if not all(k in values and values[k] is not None for k in subgroups):
                raise ValueError(f"Incomplete SSI mental categories {year}")
            values["mental_total"] = sum(values[k] for k in subgroups)
            origin = [sources[(program,year,scope),k] for k in subgroups]
            sources[(program,year,scope),"mental_total"] = (
                origin[0][0], origin[0][1], "+".join(str(x[2]) for x in origin), origin[0][3],
                "Sum of eight mental subgroups")
        for k,v in sorted(values.items()):
            data.append((program,year,scope,k,v,denominator,
                         100*v/denominator if v is not None else None,
                         *sources[(program,year,scope),k]))
    write_csv(output / "ssa_diagnosis_profile.csv", ("program","year","scope","diagnosis",
              "awards_count","total_awards","share_pct","table","source_file","source_row",
              "source_column","source_label"), data)
