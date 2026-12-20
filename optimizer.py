# optimizer.py  --  SaviBasket AI | Part 2/7
"""Constraint-based basket optimizer (SciPy MILP, with LP fallback).

Decision variable: net purchase quantity x_i (kg) in steps of 0.25 kg. Available = pantry_i + x_i.
Minimise   price*x  +  lambda * |available - previous basket|     (stay close to household habits)
subject to budget cap, energy floor, protein floor, food-group minimums / maximums, item caps.
If nutrition cannot be met within the budget, the soft model reports the exact shortfalls.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog

try:
    from scipy.optimize import milp, LinearConstraint, Bounds
    HAS_MILP = True
except ImportError:  # very old SciPy
    HAS_MILP = False

from nutrition_data import GROUP_MIN_PP, GROUP_MAX_PP

STEP_KG = 0.25
PEN_ENERGY, PEN_PROTEIN, PEN_GROUP = 1.0, 30.0, 500.0   # penalties used only in the soft model


def build_requirements(members, energy_pp_day, protein_pp_day, days=30) -> dict:
    members = max(1, int(members))
    return {
        "members": members,
        "energy_min": float(energy_pp_day) * members * days,
        "protein_min": float(protein_pp_day) * members * days,
        "group_min": {g: v * members for g, v in GROUP_MIN_PP.items()},
        "group_max": {g: v * members for g, v in GROUP_MAX_PP.items()},
    }


def effective_price(items: pd.DataFrame, price_mult=1.0) -> np.ndarray:
    """price_mult can be a number (all items) or a Series of multipliers per item id."""
    if isinstance(price_mult, pd.Series):
        price_mult = price_mult.reindex(items.index).fillna(1.0).to_numpy(float)
    return items["price"].to_numpy(float) * price_mult


def flexibility_to_lambda(flexibility: float) -> float:
    """0 = keep the old basket as much as possible, 1 = maximum savings."""
    return 100.0 + (1.0 - float(flexibility)) * 4000.0


def evaluate(items, avail, req, cost=0.0, budget=np.inf) -> dict:
    a = np.asarray(avail, float)
    energy = float(items["kcal_kg"].to_numpy(float) @ a)
    protein = float(items["prot_kg"].to_numpy(float) @ a)
    grp = items["group"].to_numpy()
    groups = {g: float(a[grp == g].sum()) for g in sorted(set(grp))}
    short, binding, tol = {}, [], 1e-4

    if energy < req["energy_min"] * (1 - tol):
        short["energy"] = req["energy_min"] - energy
    elif energy <= req["energy_min"] * 1.03:
        binding.append("energy")
    if protein < req["protein_min"] * (1 - tol):
        short["protein"] = req["protein_min"] - protein
    elif protein <= req["protein_min"] * 1.03:
        binding.append("protein")
    for g, gm in req["group_min"].items():
        have = groups.get(g, 0.0)
        if have < gm * (1 - tol):
            short["group:" + g] = gm - have
        elif have <= gm * 1.05:
            binding.append("group:" + g)
    if np.isfinite(budget):
        if cost > budget + 0.5:
            short["budget"] = cost - budget
        elif cost >= budget * 0.98:
            binding.append("budget")
    return {"energy": energy, "protein": protein, "groups": groups,
            "short": short, "binding": binding, "ok": not short}


def _solve(c, A, b, lb, ub, int_idx):
    """Returns (solution or None, integer_used)."""
    int_idx = list(int_idx)
    if HAS_MILP:
        try:
            integrality = np.zeros(len(c))
            integrality[int_idx] = 1
            res = milp(c=c, constraints=LinearConstraint(A, -np.inf, b), integrality=integrality,
                       bounds=Bounds(lb, ub), options={"time_limit": 8})
            if res.x is not None:
                return np.asarray(res.x, float), len(int_idx) > 0
            return None, False
        except Exception:
            pass
    bounds = [(l, None if np.isinf(u) else u) for l, u in zip(lb, ub)]
    res = linprog(c, A_ub=A, b_ub=b, bounds=bounds, method="highs")
    return (np.asarray(res.x, float), False) if res.success else (None, False)


def _core(items, q, p, req, price, budget, lam, soft, integer):
    n = len(items)
    S = STEP_KG
    grp = items["group"].to_numpy()
    e = items["kcal_kg"].to_numpy(float)
    pr = items["prot_kg"].to_numpy(float)
    gmin_list = list(req["group_min"])
    K = len(gmin_list)
    nv = 2 * n + 2 + K                       # x (n) | d (n) | slack energy, protein, groups
    hi_avail = np.maximum.reduce([items["max_pp"].to_numpy(float) * req["members"], q, p])

    c = np.zeros(nv)
    c[:n] = price * S
    c[n:2 * n] = lam
    c[2 * n], c[2 * n + 1], c[2 * n + 2:] = PEN_ENERGY, PEN_PROTEIN, PEN_GROUP

    rows, rhs = [], []

    def add(row, val):
        rows.append(row)
        rhs.append(val)

    for i in range(n):                        # d_i >= |p_i + x_i - q_i|
        r = np.zeros(nv); r[i] = S; r[n + i] = -1; add(r, q[i] - p[i])
        r = np.zeros(nv); r[i] = -S; r[n + i] = -1; add(r, p[i] - q[i])
    r = np.zeros(nv); r[:n] = -e * S; r[2 * n] = -1
    add(r, float(e @ p) - req["energy_min"])
    r = np.zeros(nv); r[:n] = -pr * S; r[2 * n + 1] = -1
    add(r, float(pr @ p) - req["protein_min"])
    for k, g in enumerate(gmin_list):
        mask = (grp == g).astype(float)
        r = np.zeros(nv); r[:n] = -mask * S; r[2 * n + 2 + k] = -1
        add(r, float(mask @ p) - req["group_min"][g])
    for g, gmax in req["group_max"].items():
        mask = (grp == g).astype(float)
        cap = max(gmax, float(mask @ p), float(mask @ q))
        r = np.zeros(nv); r[:n] = mask * S
        add(r, cap - float(mask @ p))
    if np.isfinite(budget):
        r = np.zeros(nv); r[:n] = price * S
        add(r, float(budget))

    lb = np.zeros(nv)
    ub = np.full(nv, np.inf)
    ub[:n] = np.floor(np.maximum(0.0, hi_avail - p) / S + 1e-9)
    if not soft:
        ub[2 * n:] = 0.0

    sol, used_int = _solve(c, np.vstack(rows), np.array(rhs, float), lb, ub, range(n) if integer else [])
    if sol is None:
        return None
    x = sol[:n]
    qty = (np.round(x) if used_int else x) * S
    qty[qty < 1e-9] = 0.0
    return qty


@dataclass
class BasketResult:
    status: str                  # "optimal" | "relaxed" (nutrition shortfall) | "infeasible"
    qty: pd.Series               # net purchase kg
    avail: pd.Series             # pantry + purchase kg
    cost: float
    budget: float
    ev: dict
    min_budget: float | None = None
    lam: float = 0.0


def plan_basket(items, qprev, pantry, req, budget, price_mult=1.0, flexibility=0.3,
                integer=True, with_min_budget=True) -> BasketResult:
    q = qprev.reindex(items.index).fillna(0.0).to_numpy(float)
    p = pantry.reindex(items.index).fillna(0.0).to_numpy(float)
    price = effective_price(items, price_mult)
    lam = flexibility_to_lambda(flexibility)

    status = "optimal"
    qty = _core(items, q, p, req, price, float(budget), lam, False, integer)
    if qty is None:
        status = "relaxed"
        qty = _core(items, q, p, req, price, float(budget), lam, True, integer)
    if qty is None:
        status, qty = "infeasible", np.zeros(len(items))

    min_budget = None
    if with_min_budget:                       # cheapest basket that meets every nutrition constraint
        mq = _core(items, q, p, req, price, np.inf, 0.0, False, False)
        if mq is not None:
            min_budget = float(price @ mq)

    cost = float(price @ qty)
    avail = p + qty
    ev = evaluate(items, avail, req, cost, float(budget))
    return BasketResult(status, pd.Series(qty, index=items.index), pd.Series(avail, index=items.index),
                        cost, float(budget), ev, min_budget, lam)


def repeat_baseline(items, qprev, pantry, req, price_mult=1.0, budget=np.inf) -> dict:
    """Static 'repeat previous list' baseline: buy the whole old list again, ignoring the pantry."""
    q = qprev.reindex(items.index).fillna(0.0).to_numpy(float)
    p = pantry.reindex(items.index).fillna(0.0).to_numpy(float)
    price = effective_price(items, price_mult)
    cost_full = float(price @ q)
    return {
        "cost_full": cost_full,
        "cost_net": float(price @ np.maximum(q - p, 0.0)),
        "dup_avoided": float(price @ np.minimum(q, p)),
        "avail": pd.Series(q + p, index=items.index),
        "ev": evaluate(items, q + p, req, cost_full, budget),
    }
