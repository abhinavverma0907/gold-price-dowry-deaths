# Dowry-death data: sources and cleaning log

This file covers the dowry-death half of the data for *Does the Price of Gold Kill Brides?*

## How to rebuild

Run from the `dowry_data_and_analysis/` folder, after `pip install -r requirements.txt`.

```
python scripts/build_dowry_panel.py
jupyter nbconvert --to notebook --execute --inplace notebooks/01_dowry_exploration.ipynb
jupyter nbconvert --to notebook --execute --inplace analysis/dowry/Dowry_data_analysis.ipynb
```

The NCRB PDFs are not kept in the repo because they total about 200 MB. The script uses
`data/dowry/ncrb_pdf_extract_2021_2024.csv` instead, which holds the rows taken from them. To redo the
extraction from scratch:

1. Download *Crime in India* 2021, 2022, 2023 and 2024, **Volume I**, from https://www.ncrb.gov.in (Publications → Crime in India).
2. Save each one as `data/dowry/<year>/<year>-1.pdf`.
3. Install `pdftotext` (poppler-utils) and run the script again.

When the PDFs are present the script re-extracts them and rewrites the extract CSV.
`.gitignore` keeps the PDFs from being committed.

The script checks its own output and stops with an error if any of these fail:

- the PDF and Dataful values agree for every overlapping state and year (2021–2023)
- each year's states add up to the All-India row
- the harmonized units add up to India's female population
- there are no duplicate (year, state) rows

## Files

| Path | What it is |
|---|---|
| `data/dowry/ncrb_pdf_extract_2021_2024.csv` | Rows taken from NCRB *Crime in India* Volume I, 2021–2024 (Tables 3A.1, 3A.2(i), 3A.2(ii)), one per state/UT plus All India |
| `data/dowry/<year>/<year>-1.pdf` | Optional, not in the repo: the NCRB PDFs themselves, needed only to redo the extraction |
| `data/dowry/dataful/dataful_23538_ncrb_dowry_crimes_2001_2023.csv` | NCRB state-wise dowry deaths and Dowry Prohibition Act cases, 2001–2023, as compiled by Dataful ([dataset 23538](https://dataful.in/datasets/23538/)); `metadata.csv` is its citation |
| `data/population/census_female_population_2001_2011.csv` | Census of India 2011, Table A-02: female population by state in 2001 and 2011 (2011 boundaries) |
| `data/clean/dowry_deaths_statewise_2001_2024.csv` | **Output.** States/UTs exactly as NCRB reports them, plus an `ALL INDIA` row |
| `data/clean/dowry_panel_harmonized_2001_2024.csv` | **Output, used for all analysis.** 34 units with fixed boundaries and consistent rates |
| `scripts/build_dowry_panel.py` | Builds both outputs |
| `notebooks/01_dowry_exploration.ipynb` | Exploration notebook; figures are saved to `figures/` |
| `analysis/dowry/Dowry_data_analysis.ipynb` | National trend and annual % change, in the same format as `gold_analysis/`; writes `dowry_annual_pct_change.csv` and three PNGs next to it |

## Columns

**`dowry_deaths_statewise_2001_2024.csv`**

| Column | Meaning |
|---|---|
| `dowry_death_cases` | Cases registered under Sec 304B IPC, or Sec 80 BNS from 1 July 2024 |
| `dowry_death_victims` | Number of women who died; NCRB only publishes this from 2014 |
| `dd_rate_ncrb_published` | NCRB's own rate, **as printed** (see decision 4 below) |
| `female_population_lakhs` | NCRB's projected mid-year female population; published 2021–2024 only |
| `cases_ipc_304b`, `cases_bns_80` | 2024 split between the old IPC section and the new BNS section; before 2024 every case is 304B |
| `dpa_cases`, `dpa_victims`, `dpa_rate_ncrb_published` | Dowry Prohibition Act, 1961 (giving, taking or demanding dowry) |
| `ncrb_rate_basis` | What NCRB's printed rate is per: `per lakh total population` (≤2011) or `per lakh women` (≥2012) |
| `source` | Which source each row came from |

**`dowry_panel_harmonized_2001_2024.csv`**

| Column | Meaning |
|---|---|
| `unit` | State or UT with fixed boundaries; see decision 3 |
| `n_parts` | How many NCRB rows were summed into this unit |
| `dowry_death_cases`, `dpa_cases` | Counts |
| `female_pop_lakhs` | Female population in lakhs, mid-year |
| `pop_method` | Whether the population is NCRB's figure or our interpolation |
| `dd_rate_per_lakh_women`, `dpa_rate_per_lakh_women` | cases ÷ `female_pop_lakhs`. **Use these rates.** |

## Cleaning decisions

1. **NCRB comes first.** For 2021–2024 the numbers come straight from the NCRB PDFs (Tables 3A.1 and 3A.2). For 2001–2020 they come from Dataful's compilation of the same NCRB tables. Both routes agree on all 111 overlapping state-years for 2021–2023.

2. **The Kaggle dataset "Crimes against women in India 2001–2021" is not used** (it has since been removed from the repo), because it contains errors:
   - In 2014 the dowry-death column is corrupt in 27 of 36 states. It totals 10,050; the true figure is 8,455.
   - In 2020–2021 the state labels are shifted by one row from "Jammu & Kashmir" onward. For example, Kaggle's "Uttar Pradesh" holds Uttarakhand's figure, and the real UP figure (2,222) sits under "Tripura".
   - Delhi is missing for 2001–2010.

3. **Units are harmonized to fixed boundaries:**
   - Andhra Pradesh + Telangana (split in 2014)
   - Jammu & Kashmir + Ladakh (separate data from 2020)
   - D&N Haveli + Daman & Diu (merged in 2020)

   This gives 34 units for every year. Before 2014, Telangana's cases are already counted inside Andhra Pradesh.

4. **NCRB's printed rate changes definition in 2012.** For 2001–2011 it is per lakh *total population*; from 2012 it is per lakh *women*. You can confirm this by dividing cases by the rate: the implied population is about 100–123 crore before 2012 and about 58–72 crore after. The printed rate is also rounded to 0.1. Dataful labels the whole series "per lakh women", which is wrong for 2001–2011. We therefore keep NCRB's rate only for reference and **recompute every rate as cases ÷ female population**.

5. **How female population is estimated:**
   - 2021–2024: NCRB's projected mid-year figure (Table 3A.1).
   - 2001–2020: exponential interpolation, dated mid-year, between Census 2001 (1 March), Census 2011 (1 March) and NCRB 2021.

   As a check, for large states the estimate is within about ±5% of the population implied by NCRB's own 2012–2020 rates, and that gap is about the size of NCRB's rounding error.

6. **2024 combines the old and new law.** Dowry deaths in 2024 are 3,057 cases under IPC 304B (January–June) plus 2,680 under BNS 80 (July–December). We treat them as the same offence.

7. **Known limitations:**
   - These are *registered* cases, so changes in reporting or police registration show up as changes in the data.
   - Dowry Prohibition Act cases jump in 2012–13 and fall in 2020, the COVID year.
   - The small UTs and north-eastern states have very few cases, so their rates are noisy.
