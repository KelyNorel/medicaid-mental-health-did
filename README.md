# Medicaid Expansion and Mental Health: A Difference-in-Differences Analysis

Does Medicaid expansion measurably reduce frequent mental distress at the population level? A difference-in-differences (DiD) analysis of a single, clean expansion wave (Missouri and Oklahoma, July 2021) against never-expanded states, using public CDC surveillance data.

---

## Research Question

Missouri and Oklahoma both expanded Medicaid via voter-approved ballot measures effective July 2021, over the objection of their state legislatures. Ten states have never adopted ACA Medicaid expansion. Did expansion states see a differential change in the share of adults reporting frequent mental distress (FMD), relative to non-expansion states, after 2021?

---

## Data

- **Outcome**: Frequent Mental Distress (FMD), the share of adults reporting 14+ of the past 30 days with poor mental health. State-year prevalence estimates from the CDC's [BRFSS Prevalence & Trends dataset](https://data.cdc.gov/resource/dttw-5yxu) (Behavioral Risk Factor Surveillance System), 2019-2024.
- **Treatment assignment**: Medicaid expansion status and effective dates from [KFF's Status of State Medicaid Expansion Decisions](https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/).
- **Sample**: 12 states, 6 years (2019-2024), unbalanced panel (Florida 2021 and Tennessee 2024 are missing from the source data). No individual-level or PHI data; everything here is public, state-level aggregate surveillance data.

| Group | States |
|---|---|
| Treatment (expanded July 2021) | Missouri, Oklahoma |
| Control (never expanded) | Alabama, Florida, Georgia, Kansas, Mississippi, South Carolina, Tennessee, Texas, Wisconsin, Wyoming |

---

## Method

Two-way fixed effects (state + year) regression, with 2021 dropped as a transition year (expansion took effect mid-year), and standard errors clustered by state:

```
fmd_pct ~ treated_post + state_FE + year_FE
```

**Design choice**: this uses a single treatment wave (MO/OK) against never-treated controls, rather than pooling all Medicaid expansion cohorts (Idaho/Nebraska/Utah in 2020, South Dakota/North Carolina in 2023) into one regression. With staggered adoption, a standard TWFE regression can implicitly use already-treated units as controls for later-treated ones, which is a known source of bias (Goodman-Bacon, 2021). Restricting to one clean wave with never-treated controls avoids that problem, at the cost of a smaller, lower-powered sample. See Next Steps.

An event-study specification (treated x year, relative to 2019) is used to check for pre-trends before treating the DiD estimate as credible.

---

## Key Findings

**1. No statistically significant effect on Frequent Mental Distress.** The DiD coefficient is +0.20 percentage points (SE 0.54, p=0.71, 95% CI [-0.85, +1.26]). That interval is too narrow: clustered standard errors are unreliable with only 2 treated states. As a check, the same model was run for all 66 possible pairs of states: MO + OK is unremarkable (randomization p=0.83), and 95% of the pairs land between -2.05 and +1.78 points. So differences of up to about 2 points arise by chance here, and only an effect larger than that would have been detectable.

**2. The naive pre/post comparison is misleading.** FMD rose in both expansion and non-expansion states from the pre-period (2019-2020 average) to the post-period (2022-2024 average) (treatment: 15.4% to 17.55%, control: 14.2% to 16.0%), consistent with the broader, well-documented post-2020 rise in reported mental distress nationally. A simple before/after comparison in the treatment states alone would show a +2.15pp increase and could be misread as expansion making things worse. Differencing out the control group's own change (+1.84pp) leaves +0.31pp by hand; the regression gives +0.20pp because it also accounts for Tennessee's missing 2024 value. Neither is distinguishable from zero. This is the standard illustration of why DiD, not a pre/post comparison, is the right tool here.

**3. No evidence of a pre-trend violation, but the check is underpowered.** The 2020-vs-2019 event-study coefficient (+0.78pp, SE 0.51) is not statistically significant, but it is larger than the DiD estimate itself. With one pre-expansion comparison (2020 is also the first pandemic year) and only 2 treated states, parallel trends cannot be confirmed here, only not rejected.

**4. Treatment states sit at a persistently higher level of distress than controls throughout the sample**, before and after expansion (see `figures/trends.png`). Fixed effects account for this fixed gap; it does not by itself indicate anything about the effect of expansion.

---

## Known Limitations

- **Only 2 treated states.** This is the main constraint on statistical power; the confidence interval on the main estimate is wide enough that a modest true effect would not be detectable.
- **Some controls are not pure "no coverage" states.** Wisconsin covers adults up to the poverty line without having adopted the ACA expansion, and Georgia started a limited program with work requirements in July 2023. Both could pull the estimate toward zero.
- **State-level aggregate data, not individual-level.** This estimates a population-average effect and cannot say anything about effects for the specific population that gained coverage (a classic ecological-inference caveat).
- **FMD is a general mental health indicator**, not a measure of treatment access or utilization specifically. A null effect on population-level distress does not mean expansion had no effect on, e.g., depression diagnosis rates or unmet treatment need (see Next Steps).
- **2021 is dropped, not modeled.** Expansion took effect mid-year, so treating 2021 as fully "pre" or fully "post" would bias the estimate; dropping it is simple but throws away information.

---

## Next Steps

1. **Extend to all staggered expansion waves** (2020: ID, NE, UT; 2023: SD, NC) using a staggered-DiD estimator designed for this setting (Callaway & Sant'Anna, 2021) instead of pooling cohorts into a naive TWFE regression, to recover more power without reintroducing the staggered-adoption bias this design was built to avoid.
2. **Add an individual-level analysis** using NSDUH or BRFSS microdata with propensity score matching on demographics, to complement this state-level result with a person-level estimate and address the ecological-inference limitation above.
3. **Swap in access/utilization outcomes** (e.g., "could not see a doctor due to cost," self-reported unmet mental health treatment need) alongside FMD, since expansion's most direct mechanism is coverage and access, not distress itself.

---

## Stack

- **pandas** — data processing
- **requests** — CDC Socrata API client
- **statsmodels** — fixed-effects OLS, cluster-robust standard errors
- **matplotlib, seaborn** — visualization

---

## Project Structure

```
medicaid-mental-health-did/
├── data/
│   ├── raw/
│   │   └── medicaid_expansion_states.csv   # treatment/control assignment (KFF)
│   └── processed/
│       └── brfss_fmd_panel.csv             # state-year FMD panel (CDC BRFSS)
├── figures/
│   ├── trends.png
│   └── event_study.png
├── src/
│   ├── ingest.py          # pulls BRFSS data from the CDC Socrata API
│   └── did_analysis.py    # 2x2 DiD, TWFE regression, randomization inference, event study, figures
├── requirements.txt
└── README.md
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# optional: re-pull BRFSS data from the CDC API (already committed to data/processed/)
python src/ingest.py

python src/did_analysis.py
```

---

## Development Approach

This project was built using an AI-native development workflow. Claude (claude.ai) generated the initial ingestion and analysis code and pulled the source data from the CDC's public API. The research design (treatment/control definition, choice of a single clean expansion wave over pooled staggered adoption, the pre-trends check), interpretation of the results, and the honesty of reporting a null result rather than reframing it, were the developer's.

---

## Author

Raquel (Kely) Norel, PhD
Domain: Causal Inference / Health Policy / Mental Health
Status: Complete
