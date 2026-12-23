"""Build the state-wise dowry-death panel (2001-2024) from NCRB sources.

Run from the dowry_data_and_analysis/ folder:
    python scripts/build_dowry_panel.py

Inputs
  data/dowry/dataful/dataful_23538_ncrb_dowry_crimes_2001_2023.csv
      NCRB "Crime in India" state-wise dowry deaths + Dowry Prohibition Act (DPA), compiled by Dataful.
  data/dowry/ncrb_pdf_extract_2021_2024.csv
      The 2021-2024 rows taken from NCRB "Crime in India" Volume I (Tables 3A.1, 3A.2(i), 3A.2(ii)).
      The PDFs are too large to keep in the repo. If they are present at data/dowry/<year>/<year>-1.pdf,
      the script re-extracts from them (needs `pdftotext`, from poppler) and rewrites this CSV;
      otherwise it reads the CSV.
  data/population/census_female_population_2001_2011.csv
      Census of India 2011, Table A-02: female population by state, 2001 and 2011.

Outputs (data/clean/)
  dowry_deaths_statewise_2001_2024.csv   one row per state/UT as NCRB reports it, plus an ALL INDIA row
  dowry_panel_harmonized_2001_2024.csv   states/UTs merged to fixed boundaries, with our own rates per lakh
                                          women on one consistent basis -- use this for analysis

Source priority: the NCRB PDF wins for 2021-2024; Dataful is used for 2001-2020 and for DPA up to 2023.
Every overlapping value (2021-2023) is checked to agree before writing.

NCRB's published rate changed basis: per lakh TOTAL population up to 2011, per lakh WOMEN from 2012, and is
rounded to 0.1. The harmonized panel therefore recomputes rates as cases / estimated female population.
"""
import argparse
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
          "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
          "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
          "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
          "A&N Islands", "Chandigarh", "D&N Haveli and Daman & Diu", "Delhi", "Jammu & Kashmir", "Ladakh",
          "Lakshadweep", "Puducherry"]  # NCRB row order (serial numbers 1-36) since 2020
TOTALS = ["TOTAL STATE(S)", "TOTAL UT(S)", "TOTAL ALL INDIA"]
DATAFUL_NAMES = {"Andaman and Nicobar Islands": "A&N Islands", "Jammu and Kashmir": "Jammu & Kashmir",
                 "Dadra and Nagar Haveli": "D&N Haveli", "Daman and Diu": "Daman & Diu",
                 "Dadra and Nagar Haveli and Daman and Diu": "D&N Haveli and Daman & Diu",
                 "All India": "ALL INDIA"}
UTS = {"A&N Islands", "Chandigarh", "D&N Haveli", "Daman & Diu", "D&N Haveli and Daman & Diu", "Delhi",
       "Jammu & Kashmir", "Ladakh", "Lakshadweep", "Puducherry"}  # J&K counted as UT (its status since 2019)
NUM = re.compile(r"(?<![\w.])(?:\d+(?:\.\d+)?|-)(?![\w])")

# Units merged so boundaries are constant over 2001-2024
MERGES = {
    "Andhra Pradesh + Telangana": ["Andhra Pradesh", "Telangana"],          # split 2014
    "Jammu & Kashmir + Ladakh": ["Jammu & Kashmir", "Ladakh"],              # split 2019 (data from 2020)
    "D&N Haveli + Daman & Diu": ["D&N Haveli", "Daman & Diu", "D&N Haveli and Daman & Diu"],  # merged 2020
}
CENSUS_NAMES = {"Andaman & Nicobar Islands": "A&N Islands", "Andhra Pradesh": "Andhra Pradesh + Telangana",
                "Jammu & Kashmir": "Jammu & Kashmir + Ladakh", "Dadra & Nagar Haveli": "D&N Haveli + Daman & Diu",
                "Daman & Diu": "D&N Haveli + Daman & Diu", "NCT OF Delhi": "Delhi", "INDIA": "ALL INDIA"}
CENSUS_T = {2001: 2001 + 2 / 12, 2011: 2011 + 2 / 12}  # census reference date 1 March
NCRB_POP_T = 0.5                                       # NCRB populations are mid-year (1 July)


# ---------------------------------------------------------------- NCRB PDF extraction
def parse_block(lines, start):
    """Parse the 36 state/UT rows and 3 total rows of an NCRB state-wise table starting at `start`."""
    rows = {}
    for ln in lines[start:start + 120]:
        s = ln.strip()
        key = None
        m = re.match(r"^(\d{1,2})\s+(.*)$", s)
        if m and 1 <= int(m.group(1)) <= 36:
            key, rest = STATES[int(m.group(1)) - 1], m.group(2)
        else:
            for t in TOTALS:
                if s.startswith(t):
                    key, rest = t, s[len(t):]
        if key and key not in rows:  # NCRB prints "-" for "not applicable"
            rows[key] = [np.nan if x == "-" else float(x) for x in NUM.findall(rest)]
        if "TOTAL ALL INDIA" in rows:
            break
    missing = [k for k in STATES + TOTALS if k not in rows]
    assert not missing, f"table at line {start}: missing rows {missing}"
    return rows


def find_table(lines, pred):
    return next(i for i, l in enumerate(lines) if pred(i, l))


def extract_ncrb_year(pdf, year):
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True,
                          check=True).stdout
    lines = text.splitlines()

    # 3A.1: mid-year projected female population (lakhs) is the 4th number in each row
    i = find_table(lines, lambda i, l: l.strip() == "TABLE 3A.1" and "Crime against Women" in lines[i + 1])
    pop = {k: v[3] for k, v in parse_block(lines, i).items()}

    # 3A.2(i): page with the dowry-death column
    i = find_table(lines, lambda i, l: re.search(r"Dowry Deaths \(Sec\.? ?(80 BNS|304B)", l)
                   and any("TABLE 3A.2" in x for x in lines[i - 8:i]))
    dd = parse_block(lines, i)

    # 3A.2(ii): SLL crimes, first column block is the Dowry Prohibition Act
    i = find_table(lines, lambda i, l: "TABLE 3A.2 (ii)" in l and "SLL Crimes" in lines[i + 1])
    dpa = parse_block(lines, i)

    out = []
    for k in STATES + ["TOTAL ALL INDIA"]:
        v = dd[k]
        if year >= 2024:  # columns: IPC, BNS, Total, Victims, Rate
            ipc, bns, cases, vic, rate = v[:5]
        else:             # columns: Rape(I,V,R), Dowry(I,V,R), Abetment(I,V,R)
            cases, vic, rate = v[3:6]
            ipc, bns = cases, 0
        out.append(dict(year=year, state_ut="ALL INDIA" if k.startswith("TOTAL") else k,
                        dowry_death_cases=cases, dowry_death_victims=vic, rate_per_lakh_women_ncrb=rate,
                        female_population_lakhs=pop[k], cases_ipc_304b=ipc, cases_bns_80=bns,
                        dpa_cases=dpa[k][0], dpa_victims=dpa[k][1], dpa_rate_per_lakh_women=dpa[k][2],
                        source=f"NCRB Crime in India {year} Vol I (Tables 3A.1, 3A.2)"))
    df = pd.DataFrame(out)
    states = df[df.state_ut != "ALL INDIA"]
    tot = df[df.state_ut == "ALL INDIA"].iloc[0]
    for c in ("dowry_death_cases", "dpa_cases"):
        assert states[c].sum() == tot[c], f"{year} {c}: states don't sum to All India"
    return df


# ---------------------------------------------------------------- Dataful (NCRB compilation)
def load_dataful(path):
    raw = pd.read_csv(path, encoding="utf-8-sig")
    raw["state_ut"] = raw.state.replace(DATAFUL_NAMES)
    raw["kind"] = np.where(raw.crime_head.str.startswith("Dowry Death"), "dd", "dpa")
    wide = raw.pivot_table(index=["year", "state_ut"], columns="kind",
                           values=["incidence", "victims", "crime_rate"], aggfunc="first")
    wide.columns = [f"{k}_{v}" for v, k in wide.columns]
    wide = wide.reset_index().rename(columns={
        "dd_incidence": "dowry_death_cases", "dd_victims": "dowry_death_victims",
        "dd_crime_rate": "rate_per_lakh_women_ncrb",
        "dpa_incidence": "dpa_cases", "dpa_victims": "dpa_victims", "dpa_crime_rate": "dpa_rate_per_lakh_women"})
    wide["source"] = "NCRB Crime in India, via Dataful dataset 23538"
    return wide


# ---------------------------------------------------------------- harmonised panel
def female_population(census_csv, ncrb_pop):
    """Female population (lakhs, mid-year) for each harmonized unit, 2001-2024.

    2021-2024: NCRB's own projected mid-year female population (Table 3A.1).
    2001-2020: exponential interpolation between Census 2001 -> Census 2011 -> NCRB 2021, which is the
               basis NCRB itself uses (census + official projections).
    """
    c = pd.read_csv(census_csv)
    c["unit"] = c.census_name.replace(CENSUS_NAMES)
    c = c.groupby("unit")[["female_2001", "female_2011"]].sum() / 1e5
    p21 = ncrb_pop[ncrb_pop.year == 2021].set_index("unit").female_pop_lakhs
    assert set(c.index) == set(p21.index), set(c.index) ^ set(p21.index)
    rows = []
    for unit in c.index:
        f01, f11, f21 = c.at[unit, "female_2001"], c.at[unit, "female_2011"], p21[unit]
        for year in range(2001, 2021):
            t = year + NCRB_POP_T
            if t <= CENSUS_T[2011]:
                t0, t1, a, b = CENSUS_T[2001], CENSUS_T[2011], f01, f11
            else:
                t0, t1, a, b = CENSUS_T[2011], 2021 + NCRB_POP_T, f11, f21
            rows.append(dict(year=year, unit=unit, female_pop_lakhs=a * (b / a) ** ((t - t0) / (t1 - t0)),
                             pop_method="interpolated: Census 2001/2011, NCRB 2021"))
    est = pd.DataFrame(rows)
    return pd.concat([est, ncrb_pop.assign(pop_method="NCRB projected mid-year (Table 3A.1)")], ignore_index=True)


def harmonize(df, census_csv):
    """Merge split/merged units to constant boundaries and compute rates per lakh women on one basis."""
    d = df.copy()
    rows = []
    for year, g in d.groupby("year"):
        g = g.set_index("state_ut")
        used = set()
        for unit, parts in MERGES.items():
            parts = [p for p in parts if p in g.index]
            if parts:
                used |= set(parts)
                sub = g.loc[parts]
                rows.append(dict(year=year, unit=unit, n_parts=len(parts),
                                 dowry_death_cases=sub.dowry_death_cases.sum(), dpa_cases=sub.dpa_cases.sum(),
                                 female_pop_lakhs=sub.female_population_lakhs.sum(min_count=len(parts))))
        for s in g.index.difference(sorted(used)):
            rows.append(dict(year=year, unit=s, n_parts=1, dowry_death_cases=g.at[s, "dowry_death_cases"],
                             dpa_cases=g.at[s, "dpa_cases"], female_pop_lakhs=g.at[s, "female_population_lakhs"]))
    h = pd.DataFrame(rows)

    ncrb_pop = h[h.year >= 2021][["year", "unit", "female_pop_lakhs"]]
    pop = female_population(census_csv, ncrb_pop)
    h = h.drop(columns="female_pop_lakhs").merge(pop, on=["year", "unit"], how="left", validate="1:1")
    assert h.female_pop_lakhs.notna().all()
    h["dd_rate_per_lakh_women"] = (h.dowry_death_cases / h.female_pop_lakhs).round(4)
    h["dpa_rate_per_lakh_women"] = (h.dpa_cases / h.female_pop_lakhs).round(4)
    h["female_pop_lakhs"] = h.female_pop_lakhs.round(3)
    h["is_ut"] = h.unit.isin(UTS | {"Jammu & Kashmir + Ladakh", "D&N Haveli + Daman & Diu"})
    h["_tot"] = h.unit == "ALL INDIA"
    cols = ["year", "unit", "is_ut", "n_parts", "dowry_death_cases", "dpa_cases", "female_pop_lakhs",
            "dd_rate_per_lakh_women", "dpa_rate_per_lakh_women", "pop_method"]
    return h.sort_values(["year", "_tot", "unit"])[cols].reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", default="data/dowry")
    ap.add_argument("--pdf-extract", default="data/dowry/ncrb_pdf_extract_2021_2024.csv")
    ap.add_argument("--dataful", default="data/dowry/dataful/dataful_23538_ncrb_dowry_crimes_2001_2023.csv")
    ap.add_argument("--census", default="data/population/census_female_population_2001_2011.csv")
    ap.add_argument("--out-dir", default="data/clean")
    a = ap.parse_args()

    dataful = load_dataful(a.dataful)
    pdfs = [Path(a.pdf_dir) / str(y) / f"{y}-1.pdf" for y in range(2021, 2025)]
    if all(p.exists() for p in pdfs):
        pdf = pd.concat([extract_ncrb_year(p, y) for p, y in zip(pdfs, range(2021, 2025))], ignore_index=True)
        counts = ["dowry_death_cases", "dowry_death_victims", "cases_ipc_304b", "cases_bns_80", "dpa_cases",
                  "dpa_victims"]
        pdf[counts] = pdf[counts].astype("Int64")
        pdf.to_csv(a.pdf_extract, index=False)
        print(f"extracted 2021-2024 from NCRB PDFs -> {a.pdf_extract}")
    else:
        pdf = pd.read_csv(a.pdf_extract)
        print(f"NCRB PDFs not found in {a.pdf_dir}/<year>/; using {a.pdf_extract}")

    # the two NCRB routes must agree wherever they overlap
    chk = pdf.merge(dataful, on=["year", "state_ut"], suffixes=("", "_df"))
    for c in ("dowry_death_cases", "dowry_death_victims", "dpa_cases"):
        bad = chk[chk[c] != chk[f"{c}_df"]]
        assert bad.empty, f"PDF vs Dataful mismatch in {c}:\n{bad[['year', 'state_ut', c, c + '_df']]}"
    print(f"PDF vs Dataful: {len(chk)} overlapping rows agree")

    early = dataful[dataful.year <= 2020].assign(cases_ipc_304b=lambda d: d.dowry_death_cases, cases_bns_80=0)
    full = pd.concat([early, pdf], ignore_index=True)
    full = full.rename(columns={"rate_per_lakh_women_ncrb": "dd_rate_ncrb_published",
                                "dpa_rate_per_lakh_women": "dpa_rate_ncrb_published"})
    full["ncrb_rate_basis"] = np.where(full.year <= 2011, "per lakh total population", "per lakh women")
    cols = ["year", "state_ut", "is_ut", "dowry_death_cases", "dowry_death_victims", "dd_rate_ncrb_published",
            "female_population_lakhs", "cases_ipc_304b", "cases_bns_80", "dpa_cases", "dpa_victims",
            "dpa_rate_ncrb_published", "ncrb_rate_basis", "source"]
    full["is_ut"] = full.state_ut.isin(UTS)
    full = full.reindex(columns=cols)
    full["_tot"] = full.state_ut == "ALL INDIA"
    full = full.sort_values(["year", "_tot", "state_ut"]).drop(columns="_tot").reset_index(drop=True)
    for c in ("dowry_death_cases", "dowry_death_victims", "cases_ipc_304b", "cases_bns_80", "dpa_cases",
              "dpa_victims"):
        full[c] = full[c].astype("Int64")

    # every year: states sum to the All India row
    s = full[full.state_ut != "ALL INDIA"].groupby("year")[["dowry_death_cases", "dpa_cases"]].sum()
    t = full[full.state_ut == "ALL INDIA"].set_index("year")[["dowry_death_cases", "dpa_cases"]]
    assert (s == t).all().all(), "state sums != All India"
    assert not full.duplicated(["year", "state_ut"]).any()

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    full.to_csv(out / "dowry_deaths_statewise_2001_2024.csv", index=False)
    h = harmonize(full, a.census)
    hs = h[h.unit != "ALL INDIA"]
    assert (hs.groupby("year").dowry_death_cases.sum() == t.dowry_death_cases).all()
    # population check: harmonized units must add up to India's female population (within 1%)
    pop_gap = hs.groupby("year").female_pop_lakhs.sum() / h[h.unit == "ALL INDIA"].set_index("year").female_pop_lakhs
    assert (pop_gap - 1).abs().max() < 0.01, pop_gap
    h.to_csv(out / "dowry_panel_harmonized_2001_2024.csv", index=False)
    print(f"wrote {len(full)} rows (statewise) and {len(h)} rows (harmonized, {h.unit.nunique()} units)")


if __name__ == "__main__":
    main()
