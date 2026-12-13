# Statistics for the research part (notebook 03).
#
# The main problem: France played Namibia and Uruguay but also New Zealand and South
# Africa. A plain average mixes France's quality with who they played. So I compare
# France with what OTHER teams did against the SAME opponents.
#
# Opponent adjustment
# -------------------
# For a team playing opponent O in match M:
#     expected = average of the other teams that played O, leaving match M out
#     residual = value - expected
# +1.0 metres per carry means "1 metre per carry more than teams usually made against O".
# Leaving match M out matters: otherwise France's own match would be part of its own baseline.
#
# Own-baseline adjustment (for defence)
# -------------------------------------
# To see what France did to its opponents, I compare each opponent with ITSELF:
#     residual = opponent's value against France - opponent's average in its other matches
# Negative = France kept them below their usual level.
#
# Limits: each team only played 4 to 7 matches, so the baselines are noisy, and they
# depend on each team's schedule.

import numpy as np
import pandas as pd
from scipy import stats

# The metrics of France's profile, and the direction that counts as better.
PROFILE_METRICS = {
    "points": "higher", "carries": "higher", "metres_per_carry": "higher", "gainline_success": "higher",
    "clean_breaks": "higher", "defenders_beaten": "higher", "offload_rate": "higher", "passes": "higher",
    "quick_ruck_share": "higher",
    "possession": "higher", "territory": "higher", "territory_minus_possession": "higher",
    "opp22_event_share": "higher", "points_per_10_opp22_events": "higher",
    "kicks_from_hand": "higher", "kick_pass_ratio": "higher", "metres_per_kick": "higher", "kick_retention": "higher",
    "tackle_completion": "higher", "dominant_tackle_share": "higher", "turnovers_won": "higher",
    "penalties_conceded": "lower", "scrum_success": "higher", "lineout_success": "higher",
}


# ---------------------------------------------------------------------------
# Adjustments
# ---------------------------------------------------------------------------
def opponent_adjusted(df, metric):
    residuals = []
    for _, row in df.iterrows():
        others = df[(df["opponent"] == row["opponent"]) & (df["match_id"] != row["match_id"])]
        residuals.append(row[metric] - others[metric].mean())
    return pd.Series(residuals, index=df.index)


def own_baseline_adjusted(df, metric):
    residuals = []
    for _, row in df.iterrows():
        others = df[(df["team"] == row["team"]) & (df["match_id"] != row["match_id"])]
        residuals.append(row[metric] - others[metric].mean())
    return pd.Series(residuals, index=df.index)


# ---------------------------------------------------------------------------
# Uncertainty and tests
# ---------------------------------------------------------------------------
def t_interval(values):
    # Mean, 95% confidence interval and p-value (test: is the true mean 0?).
    # Interval = mean +/- t * s / sqrt(n), where t comes from the t distribution with n - 1
    # degrees of freedom. With 5 values, t = 2.78 instead of the usual 1.96.
    x = np.asarray(values, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    mean = x.mean()
    standard_error = x.std(ddof=1) / np.sqrt(n)
    t = stats.t.ppf(0.975, df=n - 1)
    p_value = stats.ttest_1samp(x, 0.0).pvalue
    return mean, mean - t * standard_error, mean + t * standard_error, p_value


def benjamini_hochberg(p_values):
    # Correction for testing many metrics at once.
    # With 24 tests at 5%, about 1 looks "significant" by pure chance.
    # Method: sort the p-values, multiply the k-th smallest by m / k, then make sure the
    # results never go down when going back up the list. A q-value below 0.10 means that
    # at most about 10% of results this strong are expected to be false alarms.
    p = np.asarray(p_values, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q_sorted = np.zeros(m)
    for k in range(m):
        q_sorted[k] = p[order[k]] * m / (k + 1)
    for k in range(m - 2, -1, -1):
        q_sorted[k] = min(q_sorted[k], q_sorted[k + 1])
    q = np.zeros(m)
    for k in range(m):
        q[order[k]] = min(q_sorted[k], 1.0)
    return q


def spearman_bootstrap(x, y, repeats=5000, seed=0):
    # Spearman correlation compares RANKS, so a 96-0 score does not dominate it.
    # Bootstrap: draw the matches again at random (with replacement) many times,
    # recompute the correlation each time, and read the 95% interval from the spread.
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    rho, p_value = stats.spearmanr(x, y)
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(repeats):
        pick = rng.integers(0, len(x), len(x))
        if len(np.unique(x[pick])) > 1 and len(np.unique(y[pick])) > 1:
            values.append(stats.spearmanr(x[pick], y[pick])[0])
    low, high = np.percentile(values, [2.5, 97.5])
    return {"rho": rho, "ci_low": low, "ci_high": high, "p_value": p_value, "n": len(x)}


def ols(y, X):
    # Linear regression (ordinary least squares), written with the textbook formulas:
    #   beta = (X'X)^-1 X'y          the coefficients
    #   s2   = residuals^2 / (n - k) the variance of the errors
    #   SE   = sqrt(diagonal of s2 (X'X)^-1)
    #   t    = beta / SE, and the p-value comes from the t distribution
    X_with_intercept = np.column_stack([np.ones(len(X)), X.to_numpy(dtype=float)])
    y = np.asarray(y, dtype=float)
    n, k = X_with_intercept.shape
    XtX_inverse = np.linalg.inv(X_with_intercept.T @ X_with_intercept)
    beta = XtX_inverse @ X_with_intercept.T @ y
    residuals = y - X_with_intercept @ beta
    s2 = (residuals ** 2).sum() / (n - k)
    se = np.sqrt(np.diag(s2 * XtX_inverse))
    t = beta / se
    p_values = 2 * stats.t.sf(np.abs(t), df=n - k)
    r2 = 1 - (residuals ** 2).sum() / ((y - y.mean()) ** 2).sum()
    table = pd.DataFrame({"coef": beta, "se": se, "t": t, "p_value": p_values},
                         index=["intercept"] + list(X.columns))
    table.attrs["r2"] = r2
    table.attrs["n"] = n
    return table


# ---------------------------------------------------------------------------
# Tables used in notebook 03
# ---------------------------------------------------------------------------
def match_level(team_features, matches, rankings):
    # One line per match, seen from the first team listed.
    # I keep one line, not two: the two lines of a match are mirror images
    # (60% / 40% possession, +7 / -7), so keeping both would double n for nothing.
    rating = rankings.set_index("team")["rating_points"]
    lines = []
    for _, match in matches.iterrows():
        this_match = team_features[team_features["match_id"] == match["match_id"]]
        a = this_match[this_match["team"] == match["team_1"]].iloc[0]
        b = this_match[this_match["team"] == match["team_2"]].iloc[0]
        lines.append({
            "match_id": match["match_id"], "stage": match["stage"],
            "team": match["team_1"], "opponent": match["team_2"],
            "margin": a["points"] - b["points"],
            "possession_diff": a["possession"] - b["possession"],
            "territory_diff": a["territory"] - b["territory"],
            "rating_gap": rating[match["team_1"]] - rating[match["team_2"]],
            "france_match": match["team_1"] == "France" or match["team_2"] == "France",
        })
    return pd.DataFrame(lines)


def france_profile(df, metrics):
    # For each metric: France's average and rank among the 20 teams, raw and opponent-adjusted.
    # Rank 1 = best (for penalties conceded, fewer is better).
    lines = []
    for metric, better in metrics.items():
        adjusted = opponent_adjusted(df, metric)
        team_raw = df.groupby("team")[metric].mean()
        team_adjusted = adjusted.groupby(df["team"]).mean()
        lower_is_better = better == "lower"
        mean, low, high, p_value = t_interval(adjusted[df["team"] == "France"])
        lines.append({
            "metric": metric, "better": better,
            "france_raw": team_raw["France"],
            "tournament_mean": df[metric].mean(),
            "rank_raw": int(team_raw.rank(ascending=lower_is_better)["France"]),
            "france_adjusted": mean, "ci_low": low, "ci_high": high, "p_value": p_value,
            "rank_adjusted": int(team_adjusted.rank(ascending=lower_is_better)["France"]),
        })
    table = pd.DataFrame(lines)
    table["q_value"] = benjamini_hochberg(table["p_value"])
    return table


def france_defensive_effect(df, metrics):
    # How far France kept its opponents below their own usual level.
    # metrics: {metric: "lower" or "higher"} = the direction that is good for France.
    lines = []
    for metric, better in metrics.items():
        residuals = own_baseline_adjusted(df, metric)
        by_defending_team = residuals.groupby(df["opponent"]).mean()
        lower_is_better = better == "lower"
        mean, low, high, p_value = t_interval(residuals[df["opponent"] == "France"])
        lines.append({"opponent_metric": metric, "better_for_france": better,
                      "france_effect": mean, "ci_low": low, "ci_high": high, "p_value": p_value,
                      "rank_among_20": int(by_defending_team.rank(ascending=lower_is_better)["France"])})
    table = pd.DataFrame(lines)
    table["q_value"] = benjamini_hochberg(table["p_value"])
    return table
