# Does the Price of Gold Kill Brides?

Gold jewellery is a central part of many Indian weddings, and it is often demanded as dowry. If gold suddenly gets more expensive, do more women die over dowry? This project tests that with 24 years of public data (2001–2024).

**Short answer: we found no robust evidence that it does.** Raw gold prices and dowry deaths look strongly linked (r = −0.825), but that is only two long-run trends moving in opposite directions. Once we compare year-to-year changes and adjust for income, the link disappears (r = 0.154, p = 0.48).

![Gold price and dowry deaths by year](combined_data/gold_vs_dowry_by_year.png)

## What we tested

| Question | Result |
|---|---|
| Do deaths rise in the same year that gold gets less affordable? | No (p = 0.48) |
| Do they rise one, two or three years later? | No (p = 0.93, 0.58, 0.73) |
| Do states with historically high dowry-death rates react more? | No significant difference (p = 0.67) |

Out of 24 regressions, one came out below p = 0.05 (low-dowry states, one-year lag, p = 0.024). About one such result is expected by chance, and it does not survive a Bonferroni correction, so we treat it as a likely false positive.

![Effect of gold affordability at different lags](combined_data/regression_dowry_vs_affordability_lags.png)

## Problems we found in the data

- **The official rate changes meaning in 2012.** NCRB's published rate is per lakh *people* up to 2011 and per lakh *women* from 2012, so it seems to double overnight. Every rate here is recomputed as cases ÷ female population.
- **State boundaries move.** Telangana, Ladakh and the merged Dadra & Nagar Haveli and Daman & Diu are grouped into 34 fixed units, so every year is comparable.
- **A popular Kaggle dataset is wrong.** Its state labels are shifted by a row in 2020–2021 and its 2014 total is 10,050 instead of 8,455. We used NCRB's own tables instead.

Every cleaning decision is written down in [DATA_LOG.md](dowry_data_and_analysis/DATA_LOG.md).

## Repository layout

| Folder | Contents |
|---|---|
| `gold_data/`, `gold_analysis/` | Mumbai gold prices, yearly averages and trends |
| `dowry_data_and_analysis/` | Dowry-death data, the cleaning script and exploration |
| `combined_data/` | Merged datasets and the regressions (start with `Regression_dowry_vs_affordability.ipynb`) |

The notebooks are saved with their output, so you can read them here without running anything.

## Run it

```
pip install -r dowry_data_and_analysis/requirements.txt
cd dowry_data_and_analysis && python scripts/build_dowry_panel.py
```

Then run the notebooks in this order: `gold_analysis/`, `dowry_data_and_analysis/`, `combined_data/Combine_gold_dowry.ipynb`, `combined_data/Regression_dowry_vs_affordability.ipynb`.

## Data sources

- **Gold prices:** Reserve Bank of India, *Handbook of Statistics on the Indian Economy*
- **Dowry deaths:** NCRB, *Crime in India*. 2001–2020 as compiled by [Dataful](https://dataful.in/datasets/23538/), 2021–2024 from the NCRB reports
- **Population:** Census of India, and NCRB projections
- **Inflation and income:** World Bank

## Limits

These are police-registered cases, so unreported deaths are missing and changes in reporting show up as changes in the data. With 24 yearly points, small effects would be hard to detect. No evidence of a link is not proof that there is none.

## Team

Made by four students at IIT Bombay:

- **Abhinav Verma:** population adjustment, regressions, state comparison
- **Bhanucharan:** gold price data and cleaning
- **Mohan Satvik:** gold price analysis, hypothesis tests, literature review
- **Ishan Kumar:** dowry-death dataset, extraction from the NCRB reports
