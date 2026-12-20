# analysis.py  --  SaviBasket AI | Part 3/7
"""Substitution scoring, explanations, stress-test resilience score and price-forecast benchmark."""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from nutrition_data import GROUP_LABELS
from optimizer import plan_basket, effective_price

# Which nutrient defines "equivalent" for each culinary role
ROLE_BASIS = {"staple": "kcal_kg", "fat": "kcal_kg", "curry_protein": "prot_kg",
              "dairy": "prot_kg", "veg_curry": None, "fruit": None}
SUB_WEIGHTS = {"nutrition": 0.35, "group": 0.20, "cost": 0.30, "culinary": 0.15}
SUB_COLS = ["id", "name", "name_si", "eq_qty", "cost", "saving", "saving_pct", "nutrition",
            "culinary", "suitability", "kcal100", "prot100", "price_kg"]


def _t(si, en, sin):
    return sin if si else en


def _nm(row, si):
    return row["si"] if si else row["en"]


def _ratio(a, b):
    a, b = float(a), float(b)
    return 1.0 if max(a, b) <= 0 else min(a, b) / max(a, b)


def unit_cost(items, iid, price):
    r = items.loc[iid]
    b = ROLE_BASIS.get(r["role"])
    if b == "prot_kg" and r["prot_kg"] > 0:
        return float(price[iid]) * 100.0 / r["prot_kg"], "LKR/100 g protein"
    if b == "kcal_kg" and r["kcal_kg"] > 0:
        return float(price[iid]) * 1000.0 / r["kcal_kg"], "LKR/1000 kcal"
    return float(price[iid]), "LKR/kg"


# ---------------------------------------------------------------- substitution
def rank_substitutes(items, item_id, qty_kg=1.0, price_mult=1.0, top_n=5, only_cheaper=True):
    """Multi-criteria ranking: nutrition equivalence, food-group alignment, cost reduction, culinary role."""
    price = pd.Series(effective_price(items, price_mult), index=items.index)
    src = items.loc[item_id]
    basis = ROLE_BASIS.get(src["role"])
    src_cost = float(price[item_id]) * qty_kg
    src_e, src_p = src["kcal_kg"] * qty_kg, src["prot_kg"] * qty_kg
    rows = []
    for jid, c in items.iterrows():
        if jid == item_id or c["role"] != src["role"]:
            continue
        eq = qty_kg * src[basis] / c[basis] if basis and c[basis] > 0 else qty_kg
        cost = float(price[jid]) * eq
        saving = src_cost - cost
        if only_cheaper and saving <= 0:
            continue
        e_c, p_c = c["kcal_kg"] * eq, c["prot_kg"] * eq
        if basis == "prot_kg":
            other = _ratio(src_e, e_c)
        elif basis == "kcal_kg":
            other = _ratio(src_p, p_c)
        else:
            other = (_ratio(src_e, e_c) + _ratio(src_p, p_c)) / 2
        nut = other if basis is None else (1.0 + other) / 2
        grp = 1.0 if c["group"] == src["group"] else 0.6
        cost_s = float(np.clip(saving / src_cost, 0, 1)) if src_cost > 0 else 0.0
        union = len(src["tags"] | c["tags"])
        cul = len(src["tags"] & c["tags"]) / union if union else 0.0
        suit = (SUB_WEIGHTS["nutrition"] * nut + SUB_WEIGHTS["group"] * grp
                + SUB_WEIGHTS["cost"] * cost_s + SUB_WEIGHTS["culinary"] * cul)
        rows.append({"id": jid, "name": c["en"], "name_si": c["si"], "eq_qty": eq, "cost": cost,
                     "saving": saving, "saving_pct": 100.0 * saving / src_cost if src_cost else 0.0,
                     "nutrition": nut, "culinary": cul, "suitability": suit,
                     "kcal100": c["kcal_kg"] / 10.0, "prot100": c["prot_kg"] / 10.0,
                     "price_kg": float(price[jid])})
    if not rows:
        return pd.DataFrame(columns=SUB_COLS)
    return pd.DataFrame(rows)[SUB_COLS].sort_values("suitability", ascending=False).head(top_n).reset_index(drop=True)


def spend_ranking(items, qprev, pantry, price_mult=1.0):
    """Net spend per item (old basket minus pantry) - the budget bottlenecks."""
    q = qprev.reindex(items.index).fillna(0.0).to_numpy(float)
    p = pantry.reindex(items.index).fillna(0.0).to_numpy(float)
    s = pd.Series(effective_price(items, price_mult) * np.maximum(q - p, 0.0), index=items.index)
    return s[s > 0].sort_values(ascending=False)


# ---------------------------------------------------------------- explanations
def short_text(key, amt, si=False):
    if key == "energy":
        return _t(si, f"Energy short by {amt:,.0f} kcal", f"ශක්තිය kcal {amt:,.0f}ක් අඩුයි")
    if key == "protein":
        return _t(si, f"Protein short by {amt:,.0f} g", f"ප්‍රෝටීන් ග්‍රෑම් {amt:,.0f}ක් අඩුයි")
    if key == "budget":
        return _t(si, f"Over budget by LKR {amt:,.0f}", f"අයවැයට වඩා රු. {amt:,.0f}ක් වැඩියි")
    g = key.split(":", 1)[1]
    lab = GROUP_LABELS.get(g, (g, g))[1 if si else 0]
    return _t(si, f"{lab} short by {amt:,.1f} kg", f"{lab} කි.ග්‍රෑ. {amt:,.1f}ක් අඩුයි")


def short_label(key, si=False):
    if key == "energy":
        return _t(si, "Energy", "ශක්තිය")
    if key == "protein":
        return _t(si, "Protein", "ප්‍රෝටීන්")
    if key == "budget":
        return _t(si, "Budget", "අයවැය")
    g = key.split(":", 1)[1]
    return GROUP_LABELS.get(g, (g, g))[1 if si else 0]


def constraint_notes(res, req, si=False):
    """Human-readable list of the constraints that are active (tight) or unmet."""
    ev, notes = res.ev, []
    if "budget" in ev["binding"]:
        notes.append(_t(si, f"Budget cap is active: LKR {res.cost:,.0f} of LKR {res.budget:,.0f} used.",
                        f"අයවැය සීමාව සක්‍රියයි: රු. {res.cost:,.0f} / රු. {res.budget:,.0f} භාවිත කර ඇත."))
    if "energy" in ev["binding"]:
        notes.append(_t(si, f"Energy floor is active: {ev['energy']:,.0f} kcal vs minimum {req['energy_min']:,.0f}.",
                        f"ශක්ති අවම මට්ටම සක්‍රියයි: {ev['energy']:,.0f} kcal (අවම {req['energy_min']:,.0f})."))
    if "protein" in ev["binding"]:
        notes.append(_t(si, f"Protein floor is active: {ev['protein']:,.0f} g vs minimum {req['protein_min']:,.0f}.",
                        f"ප්‍රෝටීන් අවම මට්ටම සක්‍රියයි: {ev['protein']:,.0f} g (අවම {req['protein_min']:,.0f})."))
    for k in ev["binding"]:
        if k.startswith("group:"):
            g = k.split(":", 1)[1]
            lab = GROUP_LABELS[g][1 if si else 0]
            notes.append(_t(si, f"Food-group minimum is active: {lab} {ev['groups'][g]:,.1f} kg (min {req['group_min'][g]:,.1f}).",
                            f"ආහාර කාණ්ඩ අවම ප්‍රමාණය සක්‍රියයි: {lab} {ev['groups'][g]:,.1f} kg (අවම {req['group_min'][g]:,.1f})."))
    for k, amt in ev["short"].items():
        notes.append(_t(si, "UNMET: ", "සපුරාගත නොහැක: ") + short_text(k, amt, si))
    if not notes:
        notes.append(_t(si, "No constraint is tight - the plan has room to spare.",
                        "කිසිදු සීමාවක් තද වී නැත - සැලැස්මට ඉඩක් ඇත."))
    return notes


def explain_plan(items, qprev, pantry, res, req, price_mult=1.0, si=False):
    """One row per item with a plain-language reason linked to costs and active constraints."""
    q = qprev.reindex(items.index).fillna(0.0)
    p = pantry.reindex(items.index).fillna(0.0)
    price = pd.Series(effective_price(items, price_mult), index=items.index)
    final = res.avail
    delta = final - q
    binding = res.ev["binding"]
    rows = []
    for iid in items.index:
        qi, pi, ai = float(q[iid]), float(p[iid]), float(final[iid])
        xi, di = float(res.qty[iid]), float(delta[iid])
        if max(qi, pi, ai) <= 0:
            continue
        row = items.loc[iid]
        uc, unit = unit_cost(items, iid, price)
        mates = [m for m in items.index if m != iid and items.at[m, "role"] == row["role"]]
        notes = []
        if qi <= 0.01 and xi <= 0.01:
            action = _t(si, "In pantry only", "ගෙදර තොගයේ පමණි")
            notes.append(_t(si, "Already at home - nothing to buy.", "දැනටමත් ගෙදර ඇත - මිලදී ගැනීමක් අවශ්‍ය නැත."))
        elif abs(di) <= 0.01:
            if xi <= 0.01 and pi >= qi - 0.01:
                action = _t(si, "Covered by pantry", "ගෙදර තොගයෙන් ආවරණය")
                notes.append(_t(si, "Pantry already covers the whole quantity - nothing to buy.",
                                "ගෙදර තොගයෙන්ම සම්පූර්ණ ප්‍රමාණය ආවරණය වේ - මිලදී ගැනීමක් අවශ්‍ය නැත."))
            else:
                action = _t(si, "Retained", "නොවෙනස්")
                notes.append(_t(si, "Same total quantity as last month.", "පසුගිය මාසයේ ම මුළු ප්‍රමාණයම."))
        elif di < 0:
            takers = [m for m in mates if delta[m] > 0.01]
            if takers:
                tk = max(takers, key=lambda m: delta[m])
                tu, _ = unit_cost(items, tk, price)
                tname = _nm(items.loc[tk], si)
                action = _t(si, "Substituted", "ආදේශ කළා")
                notes.append(_t(si, f"Partly replaced by {tname} (LKR {tu:,.0f} vs LKR {uc:,.0f} {unit}).",
                                f"{tname} වෙත ආදේශ කළා (රු. {tu:,.0f} vs රු. {uc:,.0f} {unit})."))
            else:
                action = _t(si, "Reduced", "අඩු කළා")
                notes.append(_t(si, f"Reduced - weakest value for money at current prices (LKR {uc:,.0f} {unit}).",
                                f"අඩු කළා - වත්මන් මිලට අඩුම වටිනාකම (රු. {uc:,.0f} {unit})."))
            if "budget" in binding:
                notes.append(_t(si, "The budget cap is active.", "අයවැය සීමාව සක්‍රියයි."))
        else:
            action = _t(si, "Increased", "වැඩි කළා")
            givers = [m for m in mates if delta[m] < -0.01]
            protect = []
            if "protein" in binding and row["role"] in ("curry_protein", "dairy"):
                protect.append(_t(si, "protein minimum", "ප්‍රෝටීන් අවම මට්ටම"))
            if "energy" in binding and row["role"] in ("staple", "fat"):
                protect.append(_t(si, "energy minimum", "ශක්ති අවම මට්ටම"))
            if ("group:" + row["group"]) in binding:
                protect.append(_t(si, "food-group minimum", "ආහාර කාණ්ඩ අවම ප්‍රමාණය"))
            if givers:
                gv = min(givers, key=lambda m: delta[m])
                gu, _ = unit_cost(items, gv, price)
                gname = _nm(items.loc[gv], si)
                notes.append(_t(si, f"Takes over from {gname} (LKR {uc:,.0f} vs LKR {gu:,.0f} {unit}).",
                                f"{gname} වෙනුවට (රු. {uc:,.0f} vs රු. {gu:,.0f} {unit})."))
            if protect:
                notes.append(_t(si, "Increased to protect the " + " & ".join(protect) + ".",
                                " & ".join(protect) + " රැකගැනීමට වැඩි කළා."))
            elif not givers:
                notes.append(_t(si, f"Increased - cost-effective source (LKR {uc:,.0f} {unit}).",
                                f"වැඩි කළා - ලාභදායී මූලාශ්‍රයක් (රු. {uc:,.0f} {unit})."))
        if pi > 0.01 and qi > 0.01:
            notes.append(_t(si, f"Pantry {pi:.2f} kg deducted.", f"ගෙදර තොගය {pi:.2f} kg අඩු කළා."))
        rows.append({"id": iid, "item": _nm(row, si), "old_kg": qi, "pantry_kg": pi, "buy_kg": xi,
                     "final_kg": ai, "change_kg": di, "action": action, "reason": " ".join(notes)})
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["_abs"] = out["change_kg"].abs()
    return out.sort_values("_abs", ascending=False, kind="stable").drop(columns="_abs").reset_index(drop=True)


# ---------------------------------------------------------------- stress test / resilience
DEFAULT_SCENARIOS = [(0, 0), (10, 0), (20, 0), (20, 10)]          # (price rise %, budget cut %)
SCENARIO_WEIGHTS = {(0, 0): 0.15, (10, 0): 0.25, (20, 0): 0.35, (20, 10): 0.25}


def run_scenarios(items, qprev, pantry, req, budget, scenarios=None, flexibility=0.3, extra_mult=None):
    """Re-optimise the basket under each (price rise %, budget cut %) scenario."""
    scenarios = scenarios or DEFAULT_SCENARIOS
    rows, results = [], []
    for pp, bc in scenarios:
        b = float(budget) * (1 - bc / 100.0)
        mult = 1 + pp / 100.0
        if extra_mult is not None:
            mult = extra_mult.reindex(items.index).fillna(1.0) * mult
        res = plan_basket(items, qprev, pantry, req, b, price_mult=mult, flexibility=flexibility)
        if pp == 0 and bc == 0:
            label = "Today (no shock)"
        else:
            label = f"+{pp}% price" + (f", -{bc}% budget" if bc else "")
        rows.append({"label": label, "price_pct": pp, "budget_cut": bc, "budget": b, "status": res.status,
                     "feasible": res.status == "optimal", "cost": res.cost,
                     "min_budget": res.min_budget if res.min_budget is not None else np.nan,
                     "short": res.ev["short"]})
        results.append(res)
    return pd.DataFrame(rows), results


def resilience_label(score, si=False):
    if score >= 78:
        return _t(si, "Strong Resilience", "ඉතා ශක්තිමත්"), "#1e6b3b"
    if score >= 55:
        return _t(si, "Moderate Resilience", "සමබරයි"), "#9a6700"
    return _t(si, "Needs Attention", "අවධානය අවශ්‍යයි"), "#b42318"


def resilience_from_scenarios(df, req, si=False):
    """Score 0-100 = 50% feasible scenarios + 30% budget headroom + 20% nutrition satisfaction."""
    recs = df.to_dict("records")
    w = np.array([SCENARIO_WEIGHTS.get((int(r["price_pct"]), int(r["budget_cut"])), 0.25) for r in recs])
    w = w / w.sum()
    feas, head, sat, vuln = [], [], [], {}
    for r in recs:
        feas.append(1.0 if r["feasible"] else 0.0)
        if pd.isna(r["min_budget"]):
            head.append(0.0)
        else:
            head.append(float(np.clip((r["budget"] - r["min_budget"]) / max(r["budget"], 1.0) / 0.30, 0, 1)))
        s = r["short"]
        fr = [1 - min(1.0, s.get("energy", 0.0) / req["energy_min"]),
              1 - min(1.0, s.get("protein", 0.0) / req["protein_min"])]
        for g, gm in req["group_min"].items():
            fr.append(1 - min(1.0, s.get("group:" + g, 0.0) / gm))
        sat.append(float(np.mean(fr)))
        for k in s:
            vuln[k] = vuln.get(k, 0) + 1
    f, h, n = float(w @ np.array(feas)), float(w @ np.array(head)), float(w @ np.array(sat))
    score = int(round(100 * (0.5 * f + 0.3 * h + 0.2 * n)))
    score = max(0, min(100, score))
    label, color = resilience_label(score, si)
    return {"score": score, "label": label, "color": color, "feasible_share": f, "headroom": h,
            "satisfaction": n, "vulnerable": sorted(vuln, key=vuln.get, reverse=True)}


def breaking_point(items, qprev, pantry, req, budget, flexibility=0.3, max_pct=60, step=5):
    """Smallest price rise (%) at which the household can no longer meet every constraint."""
    for pct in range(0, max_pct + 1, step):
        res = plan_basket(items, qprev, pantry, req, budget, price_mult=1 + pct / 100.0,
                          flexibility=flexibility, with_min_budget=False)
        if res.status != "optimal":
            return pct
    return None


# ---------------------------------------------------------------- price trend + forecast benchmark
def synthetic_price_history(items, months=48, seed=7):
    """DEMO ONLY - replace with HARTI / World Bank data (price_history.csv: date,item_id,price)."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end="2026-12-01", periods=months, freq="MS")
    t = np.arange(months)
    frames = []
    for iid, row in items.iterrows():
        phase = rng.uniform(0, 2 * np.pi)
        walk = np.cumsum(rng.normal(0.004, 0.025, months))
        level = np.exp(walk + 0.05 * np.sin(2 * np.pi * t / 12 + phase))
        level = level / level[-1] * row["price"]
        frames.append(pd.DataFrame({"date": dates, "item_id": iid, "price": level.round(2)}))
    return pd.concat(frames, ignore_index=True)


def load_price_history(items, path="price_history.csv"):
    if os.path.exists(path):
        try:
            df = pd.read_csv(path, parse_dates=["date"])
            if {"date", "item_id", "price"} <= set(df.columns):
                return df, f"Loaded from {path}"
        except Exception:
            pass
    return synthetic_price_history(items), "SYNTHETIC DEMO DATA (replace with HARTI / World Bank CSV: date,item_id,price)"


def evaluate_forecasts(history, n_lags=3, test_frac=0.25):
    """Chronological hold-out: Random Forest vs 'last price' and 'moving average' baselines."""
    try:
        from sklearn.ensemble import RandomForestRegressor
    except ImportError:
        return None, {"use_rf": False, "note": "scikit-learn is not installed"}
    rows = []
    for iid, g in history.sort_values("date").groupby("item_id"):
        s = g["price"].to_numpy(float)
        if len(s) < n_lags + 8:
            continue
        X = np.array([s[i - n_lags:i] for i in range(n_lags, len(s))])
        y = s[n_lags:]
        cut = int(len(y) * (1 - test_frac))
        Xtr, ytr, Xte, yte = X[:cut], y[:cut], X[cut:], y[cut:]
        mae_last = float(np.mean(np.abs(Xte[:, -1] - yte)))
        mae_ma = float(np.mean(np.abs(Xte.mean(axis=1) - yte)))
        rf = RandomForestRegressor(n_estimators=40, min_samples_leaf=2, random_state=0).fit(Xtr, ytr)
        mae_rf = float(np.mean(np.abs(rf.predict(Xte) - yte)))
        rf_all = RandomForestRegressor(n_estimators=40, min_samples_leaf=2, random_state=0).fit(X, y)
        nxt = float(rf_all.predict(s[-n_lags:].reshape(1, -1))[0])
        rows.append({"item_id": iid, "latest": float(s[-1]), "mae_last": mae_last, "mae_ma3": mae_ma,
                     "mae_rf": mae_rf, "rf_next": nxt})
    df = pd.DataFrame(rows)
    if df.empty:
        return None, {"use_rf": False, "note": "not enough history"}
    m = {"last": float(df["mae_last"].mean()), "ma3": float(df["mae_ma3"].mean()), "rf": float(df["mae_rf"].mean())}
    use_rf = m["rf"] < min(m["last"], m["ma3"])
    note = ("Random Forest beat both baselines, so forecasts are used." if use_rf else
            "Random Forest did NOT beat the baselines, so the latest verified prices are used.")
    return df, {"use_rf": use_rf, "mae": m, "note": note}


def forecast_multipliers(fc_df, items, use_rf):
    """Price multipliers per item (next-month forecast / latest price) - all 1.0 unless RF wins."""
    mult = pd.Series(1.0, index=items.index)
    if use_rf and fc_df is not None:
        for r in fc_df.itertuples():
            if r.item_id in mult.index and r.latest > 0:
                mult[r.item_id] = r.rf_next / r.latest
    return mult