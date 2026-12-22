"""
Difference-in-differences: effect of Medicaid expansion on Frequent Mental
Distress (FMD), the share of adults reporting 14+ days of poor mental health
in the past 30 days (BRFSS).

Design
------
Treatment: Missouri and Oklahoma, both of which expanded Medicaid effective
July 2021 via voter-approved ballot measures.
Control: 10 states that had not adopted ACA Medicaid expansion as of the end
of the sample window (2024).
2021 is dropped as a transition year (expansion took effect mid-year, so FMD
observed in 2021 is a mix of pre- and post-expansion conditions).

This uses a single treatment wave against never-treated controls rather than
pooling multiple expansion cohorts together. That's a deliberate choice: with
several states expanding in different years, a standard two-way-fixed-effects
regression can implicitly use already-treated states as controls for later
adopters, which is a known source of bias in staggered-adoption designs
(Goodman-Bacon 2021). Restricting to one wave with never-treated controls
sidesteps that problem, at the cost of a smaller sample. Extending this to
the other expansion waves (Idaho/Nebraska/Utah 2020, South Dakota/North
Carolina 2023) with a proper staggered estimator is listed under Next Steps.

Usage:
    python src/did_analysis.py
"""

from itertools import combinations

import pandas as pd
import numpy as np
import statsmodels.formula.api as smf
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_style("whitegrid")

PANEL_PATH = "data/processed/brfss_fmd_panel.csv"
STATES_PATH = "data/raw/medicaid_expansion_states.csv"
TRANSITION_YEAR = 2021


def load_data():
    panel = pd.read_csv(PANEL_PATH)
    states = pd.read_csv(STATES_PATH)
    df = panel.merge(states[["state_abbr", "group"]], on="state_abbr", how="left")
    df["treated"] = (df["group"] == "treatment").astype(int)
    df["post"] = (df["year"] >= 2022).astype(int)
    df["treated_post"] = df["treated"] * df["post"]
    return df.dropna(subset=["fmd_pct"])


def simple_2x2(df: pd.DataFrame):
    """Hand-computed DiD, as a sanity check on the regression coefficient."""
    pre = df[df["year"] <= 2020]
    post = df[df["year"] >= 2022]

    t_pre = pre.loc[pre.treated == 1, "fmd_pct"].mean()
    t_post = post.loc[post.treated == 1, "fmd_pct"].mean()
    c_pre = pre.loc[pre.treated == 0, "fmd_pct"].mean()
    c_post = post.loc[post.treated == 0, "fmd_pct"].mean()

    did = (t_post - t_pre) - (c_post - c_pre)
    print("\n=== Simple 2x2 DiD ===")
    print(f"Treatment (MO, OK):  pre={t_pre:.2f}  post={t_post:.2f}  change={t_post - t_pre:+.2f}")
    print(f"Control (10 states): pre={c_pre:.2f}  post={c_post:.2f}  change={c_post - c_pre:+.2f}")
    print(f"DiD estimate: {did:+.2f} percentage points")
    return did


def twfe_regression(df: pd.DataFrame):
    """Two-way fixed effects regression, excluding the transition year,
    with standard errors clustered by state."""
    reg_df = df[df["year"] != TRANSITION_YEAR].copy()
    model = smf.ols(
        "fmd_pct ~ treated_post + C(state_abbr) + C(year)", data=reg_df
    ).fit(cov_type="cluster", cov_kwds={"groups": reg_df["state_abbr"]})

    print("\n=== Two-Way Fixed Effects DiD (state + year FE, SE clustered by state) ===")
    coef = model.params["treated_post"]
    se = model.bse["treated_post"]
    pval = model.pvalues["treated_post"]
    ci_low, ci_high = model.conf_int().loc["treated_post"]
    print(f"treated_post coefficient: {coef:+.3f} pp  (SE={se:.3f}, p={pval:.3f})")
    print(f"95% CI: [{ci_low:+.3f}, {ci_high:+.3f}]")
    return model


def randomization_inference(df: pd.DataFrame):
    """Placebo test: re-estimate the DiD for every possible pair of "treated" states.

    Cluster-robust standard errors are too small when only a few clusters are
    treated (here 2 of 12), so the regression's CI looks more precise than it is.
    Comparing MO + OK with all 66 possible pairs needs no such standard error."""
    reg_df = df[df["year"] != TRANSITION_YEAR]

    def did(pair):
        d = reg_df.assign(tp=(reg_df["state_abbr"].isin(pair) & (reg_df["year"] >= 2022)).astype(int))
        return smf.ols("fmd_pct ~ tp + C(state_abbr) + C(year)", data=d).fit().params["tp"]

    actual = did(df.loc[df["treated"] == 1, "state_abbr"].unique())
    placebo = np.array([did(p) for p in combinations(sorted(df["state_abbr"].unique()), 2)])
    # 1e-9: the actual pair is one of the 66 and must count as a tie with itself
    pval = np.mean(np.abs(placebo) >= abs(actual) - 1e-9)
    low, high = np.percentile(placebo, [2.5, 97.5])
    print(f"\n=== Randomization inference ({len(placebo)} possible pairs of states) ===")
    print(f"actual {actual:+.2f} pp, p={pval:.2f}; 95% of pairs fall in [{low:+.2f}, {high:+.2f}]")
    return actual, pval, (low, high)


def event_study(df: pd.DataFrame):
    """Year-by-year treated x year interaction, relative to 2019 baseline,
    to check for pre-trends and trace out the dynamic effect."""
    reg_df = df.copy()
    reg_df["year"] = reg_df["year"].astype(int)
    years = sorted(reg_df["year"].unique())
    base_year = 2019

    for y in years:
        if y == base_year:
            continue
        reg_df[f"treated_x_{y}"] = reg_df["treated"] * (reg_df["year"] == y).astype(int)

    interaction_terms = [f"treated_x_{y}" for y in years if y != base_year]
    formula = "fmd_pct ~ " + " + ".join(interaction_terms) + " + C(state_abbr) + C(year)"
    model = smf.ols(formula, data=reg_df).fit(
        cov_type="cluster", cov_kwds={"groups": reg_df["state_abbr"]}
    )

    print("\n=== Event Study (relative to 2019) ===")
    rows = []
    for y in years:
        if y == base_year:
            rows.append((y, 0.0, 0.0, 0.0, 0.0))
            continue
        term = f"treated_x_{y}"
        coef = model.params[term]
        se = model.bse[term]
        ci_low, ci_high = model.conf_int().loc[term]
        print(f"{y}: {coef:+.2f} pp (SE={se:.2f})")
        rows.append((y, coef, se, ci_low, ci_high))

    event_df = pd.DataFrame(rows, columns=["year", "coef", "se", "ci_low", "ci_high"])
    return event_df


def plot_trends(df: pd.DataFrame):
    avg = df.groupby(["year", "group"])["fmd_pct"].mean().reset_index()
    fig, ax = plt.subplots(figsize=(8, 5))
    for group, label, color in [("treatment", "MO + OK (expanded July 2021)", "#1f77b4"),
                                  ("control", "10 non-expansion states (avg)", "#888888")]:
        sub = avg[avg["group"] == group]
        ax.plot(sub["year"], sub["fmd_pct"], marker="o", label=label, color=color)
    ax.axvline(2021, color="red", linestyle="--", alpha=0.5, label="Expansion (July 2021)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Frequent Mental Distress (% of adults, 14+ days)")
    ax.set_title("Frequent Mental Distress: Expansion vs. Non-Expansion States")
    ax.legend()
    fig.tight_layout()
    fig.savefig("figures/trends.png", dpi=150)
    print("\nSaved figures/trends.png")


def plot_event_study(event_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(
        event_df["year"], event_df["coef"],
        yerr=[event_df["coef"] - event_df["ci_low"], event_df["ci_high"] - event_df["coef"]],
        fmt="o-", capsize=4, color="#1f77b4",
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(2021, color="red", linestyle="--", alpha=0.5, label="Expansion (July 2021)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Treated x Year coefficient (pp, relative to 2019)")
    ax.set_title("Event Study: Pre-Trends and Dynamic Effect")
    ax.legend()
    fig.tight_layout()
    fig.savefig("figures/event_study.png", dpi=150)
    print("Saved figures/event_study.png")


def main():
    df = load_data()
    simple_2x2(df)
    twfe_regression(df)
    randomization_inference(df)
    event_df = event_study(df)
    plot_trends(df)
    plot_event_study(event_df)


if __name__ == "__main__":
    main()
