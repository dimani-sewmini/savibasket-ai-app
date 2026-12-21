from __future__ import annotations
# pages_extra.py  --  SaviBasket AI | Part 6/7
"""Modules 5-7 + Price Trends + Food Database + About:
Why This Recommendation?, Price Shock Simulator, Resilience Report,
Price Trends (forecast benchmark), Food Database, About & Limitations."""

import numpy as np
import pandas as pd
import streamlit as st

from nutrition_data import GROUP_LABELS, PRICE_SOURCE, PRICE_DATE
from optimizer import effective_price, plan_basket
from analysis import (explain_plan, constraint_notes, run_scenarios, resilience_from_scenarios,
                      breaking_point, short_text, short_label, DEFAULT_SCENARIOS)
from ui_common import (tr, is_si, lkr, wkey, get_items, get_forecast, current_plan, go_to,
                       show_cards, photo_frame, status_badge, price_display, unit_label)


def nm(row) -> str:
    return row["si"] if is_si() else row["en"]


def glabel(g) -> str:
    return GROUP_LABELS[g][1 if is_si() else 0]


def shortfall_block(res):
    if res.ev["short"]:
        lines = [short_text(k, a, is_si()) for k, a in res.ev["short"].items()]
        msg = tr("⚠️ The budget is too tight to meet every nutrition target. Flagged shortfalls: ",
                 "⚠️ සියලු පෝෂණ ඉලක්ක සපුරන්න අයවැය මදි. හඳුනාගත් හිඟ: ") + " · ".join(lines)
        if res.min_budget:
            msg += tr(f" — cheapest adequate basket needs about {lkr(res.min_budget)}.",
                      f" — ප්‍රමාණවත් අඩුම වියදම් කූඩයට රු. {res.min_budget:,.0f} පමණ අවශ්‍යයි.")
        st.warning(msg)


# ------------------------------------------------------------------ 5. Why This Recommendation?
def render_why():
    h, res, base = current_plan()
    items, q, p, req = h["items"], h["q"], h["p"], h["req"]
    st.title(tr("💡 Why This Recommendation?", "💡 මෙම නිර්දේශය ඇයි?"))
    st.caption(tr("Every change is linked to an active constraint (budget, energy, protein, food group) or a substitution score.",
                  "සෑම වෙනසක්ම සක්‍රිය සීමාවකට (අයවැය, ශක්තිය, ප්‍රෝටීන්, ආහාර කාණ්ඩය) හෝ ආදේශක ලකුණු වලට සම්බන්ධ වේ."))

    st.subheader(tr("Active constraints", "සක්‍රිය සීමාවන්"))
    notes = constraint_notes(res, req, is_si())
    for n in notes:
        st.markdown(f'<div class="why-box">• {n}</div>', unsafe_allow_html=True)

    st.subheader(tr("Item-by-item explanations", "ආහාර අනුව පැහැදිලි කිරීම්"))
    exp = explain_plan(items, q, p, res, req, h["mult"], is_si())
    if exp.empty:
        st.info(tr("No items to explain.", "පැහැදිලි කිරීමට ආහාර නැත."))
        return

    act_filter = st.multiselect(tr("Filter by action", "ක්‍රියාව අනුව පෙරහන් කරන්න"),
                                options=sorted(exp["action"].unique().tolist()),
                                default=sorted(exp["action"].unique().tolist()),
                                key="why_filter")
    exp = exp[exp["action"].isin(act_filter)]

    for _, r in exp.iterrows():
        with st.container(border=True):
            c1, c2 = st.columns([1, 5])
            with c1:
                st.markdown(photo_frame(items.at[r["id"], "image"], r["item"], 110), unsafe_allow_html=True)
            with c2:
                st.markdown(f"**{r['item']}** · `{r['action']}`")
                st.caption(tr(f"Old {r['old_kg']:.2f} kg → Final {r['final_kg']:.2f} kg (change {r['change_kg']:+.2f} kg) · "
                              f"Pantry {r['pantry_kg']:.2f} kg · Buy {r['buy_kg']:.2f} kg",
                              f"පරණ {r['old_kg']:.2f} kg → අවසාන {r['final_kg']:.2f} kg (වෙනස {r['change_kg']:+.2f} kg) · "
                              f"තොගය {r['pantry_kg']:.2f} kg · ගන්නා {r['buy_kg']:.2f} kg"))
                st.markdown(f'<div class="why-box">💡 {r["reason"]}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ 6. Price Shock Simulator
def render_shock():
    ss = st.session_state
    h, res0, base = current_plan()
    items = h["items"]
    st.title(tr("📈 Price Shock Simulator", "📈 මිල කම්පන අනුකාරකය"))
    st.caption(tr("Raise prices or cut the budget and watch every panel re-optimise in real time.",
                  "මිල ඉහළ දමන්න හෝ අයවැය කපන්න - සියලු පැනල් සජීවීව නැවත ප්‍රශස්ත වේ."))

    c1, c2 = st.columns(2)
    with c1:
        ss["shock_pct"] = st.slider(tr("All-item price rise (%)", "සියලු ආහාර මිල ඉහළ යාම (%)"),
                                    0, 60, int(ss.get("shock_pct", 0)), 5, key="shock_slider")
    with c2:
        ss["budget_cut"] = st.slider(tr("Budget cut (%)", "අයවැය කැපීම (%)"),
                                     0, 50, int(ss.get("budget_cut", 0)), 5, key="cut_slider")

    with st.expander(tr("Custom item-level price changes (optional)", "ආහාර මට්ටමින් මිල වෙනස්කම් (අත්‍යවශ්‍ය නොවේ)")):
        opts = list(items.index)
        sel = st.multiselect(tr("Pick items", "ආහාර තෝරන්න"), opts,
                             format_func=lambda k: nm(items.loc[k]), key="custom_pick")
        for k in sel:
            ss["custom_mult"][k] = st.number_input(
                f"{nm(items.loc[k])} +%", 0, 200, int(ss["custom_mult"].get(k, 0)), 5,
                key=f"cm_{k}")
        if ss["custom_mult"] and st.button(tr("Clear custom changes", "අභිරුචි වෙනස්කම් ඉවත් කරන්න"), key="clear_custom"):
            ss["custom_mult"] = {}
            st.rerun()

    if st.button(tr("Reset all shocks", "සියලු කම්පන යළි පිහිටුවන්න"), key="reset_shock"):
        ss["shock_pct"], ss["budget_cut"], ss["custom_mult"] = 0, 0, {}
        st.rerun()

    h, res, base = current_plan()
    saving = base["cost_full"] - res.cost
    pct = 100.0 * saving / base["cost_full"] if base["cost_full"] > 0 else 0.0
    st.subheader(tr("Re-optimised basket under current shock", "වත්මන් කම්පනය යටතේ නැවත ප්‍රශස්ත කළ කූඩය"))
    show_cards([
        (tr("Effective budget", "ඵලදායී අයවැය"), lkr(h["eff_budget"]), tr(f"Original {lkr(h['budget'])}", f"මුල් {lkr(h['budget'])}")),
        (tr("New basket cost", "නව කූඩ වියදම"), lkr(res.cost), tr(f"{int((res.qty > 0).sum())} items", f"ආහාර {int((res.qty > 0).sum())}")),
        (tr("Saved vs repeat", "පරණ ලැයිස්තුවට සාපේක්ෂව"), lkr(saving), f"{pct:.0f}%", "#0f766e"),
        (tr("Status", "තත්ත්වය"), res.status.upper(), tr("Feasible" if res.status == "optimal" else "Shortfall", "හැකි" if res.status == "optimal" else "හිඟයක්")),
    ])
    st.markdown(status_badge(res.status), unsafe_allow_html=True)
    shortfall_block(res)

    st.subheader(tr("Scenario grid (price rise × budget cut)", "සිද්ධි දැලිකය (මිල ඉහළ යාම × අයවැය කැපීම)"))
    scenarios = [(0, 0), (10, 0), (20, 0), (20, 10), (30, 0), (30, 10)]
    df, _ = run_scenarios(items, h["q"], h["p"], h["req"], h["budget"], scenarios, h["flex"], h["mult"])
    show_df = pd.DataFrame({
        tr("Scenario", "සිද්ධිය"): df["label"],
        tr("Budget", "අයවැය"): df["budget"].map(lambda x: lkr(x)),
        tr("Cost", "වියදම"): df["cost"].map(lambda x: lkr(x)),
        tr("Feasible", "හැකිද"): df["feasible"].map(lambda x: "✅" if x else "⚠️"),
        tr("Shortfalls", "හිඟ"): df["short"].map(lambda s: ", ".join(short_label(k, is_si()) for k in s) or "—"),
    })
    st.dataframe(show_df, use_container_width=True, hide_index=True)

    st.subheader(tr("When does it break?", "කවදාද කැඩෙන්නේ?"))
    bp = breaking_point(items, h["q"], h["p"], h["req"], h["eff_budget"], h["flex"], max_pct=60, step=5)
    if bp is None:
        st.success(tr("The household can absorb price rises up to 60% without failing constraints.",
                      "සීමා බිඳ නොවැටී 60% දක්වා මිල ඉහළ යාම දරාගත හැක."))
    else:
        st.warning(tr(f"Breaking point: about +{bp}% price rise makes the basket infeasible at the current budget.",
                      f"බිඳවැටීමේ ලක්ෂ්‍යය: දැනට ඇති අයවැයෙන් +{bp}%ක මිල ඉහළ යාමකදී කූඩය කළ නොහැකි වේ."))


# ------------------------------------------------------------------ 7. Resilience Report
def render_resilience():
    h, res0, base = current_plan()
    items, q, p, req = h["items"], h["q"], h["p"], h["req"]
    st.title(tr("🛡️ Resilience Report", "🛡️ ඔරොත්තු දීමේ වාර්තාව"))
    st.caption(tr("Household Food Basket Resilience Score = 50% feasible scenarios + 30% budget headroom + 20% nutrition satisfaction.",
                  "ඔරොත්තු දීමේ ලකුණු = 50% හැකි සිද්ධි + 30% අයවැය ඉඩ + 20% පෝෂණ තෘප්තිය."))

    df, results = run_scenarios(items, q, p, req, h["budget"], DEFAULT_SCENARIOS, h["flex"], h["mult"])
    info = resilience_from_scenarios(df, req, is_si())
    bp = breaking_point(items, q, p, req, h["budget"], h["flex"], max_pct=60, step=5)

    st.markdown(f'<div class="resilience-banner" style="border-left-color:{info["color"]};">'
                f'<div style="font-size:13px;font-weight:800;color:#0f766e;letter-spacing:1px;">'
                f'{tr("HOUSEHOLD FOOD BASKET RESILIENCE SCORE", "පවුලේ ආහාර කූඩ ඔරොත්තු දීමේ ලකුණු")}</div>'
                f'<div style="font-size:44px;font-weight:900;color:{info["color"]};line-height:1.1;">{info["score"]} / 100</div>'
                f'<div style="font-size:16px;font-weight:800;color:{info["color"]};">{info["label"]}</div></div>',
                unsafe_allow_html=True)

    show_cards([
        (tr("Feasible scenarios", "හැකි සිද්ධි"), f"{info['feasible_share'] * 100:.0f}%", tr("Under 10-20% shocks", "10-20% කම්පන යටතේ")),
        (tr("Budget headroom", "අයවැය ඉඩ"), f"{info['headroom'] * 100:.0f}%", tr("Room above minimum cost", "අවම වියදමට ඉහළින් ඉඩ")),
        (tr("Nutrition satisfaction", "පෝෂණ තෘප්තිය"), f"{info['satisfaction'] * 100:.0f}%", tr("Across all scenarios", "සියලු සිද්ධි අනුව")),
        (tr("Breaking point", "බිඳවැටීමේ ලක්ෂ්‍යය"), "—" if bp is None else f"+{bp}%", tr("Price rise that breaks feasibility", "හැකියාව බිඳෙන මිල ඉහළ යාම")),
    ])

    st.subheader(tr("Scenario results", "සිද්ධි ප්‍රතිඵල"))
    show_df = pd.DataFrame({
        tr("Scenario", "සිද්ධිය"): df["label"],
        tr("Budget", "අයවැය"): df["budget"].map(lambda x: lkr(x)),
        tr("Cost", "වියදම"): df["cost"].map(lambda x: lkr(x)),
        tr("Minimum adequate budget", "අවම ප්‍රමාණවත් අයවැය"): df["min_budget"].map(lambda x: "—" if pd.isna(x) else lkr(x)),
        tr("Feasible", "හැකිද"): df["feasible"].map(lambda x: "✅" if x else "⚠️"),
        tr("Shortfalls", "හිඟ"): df["short"].map(lambda s: ", ".join(short_label(k, is_si()) for k in s) or "—"),
    })
    st.dataframe(show_df, use_container_width=True, hide_index=True)

    if info["vulnerable"]:
        st.subheader(tr("Most vulnerable categories", "වඩාත් අවදානම් කාණ්ඩ"))
        for k in info["vulnerable"]:
            st.markdown(f'<div class="swap-box">⚠️ {short_label(k, is_si())}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ Price Trends
def render_trends():
    st.title(tr("📊 Price Trends", "📊 මිල ප්‍රවණතා"))
    hist, src, fc, summ = get_forecast()
    st.caption(src)
    if fc is None:
        st.warning(summ.get("note", "No forecast available."))
        return

    m = summ.get("mae", {})
    show_cards([
        (tr("Random Forest MAE", "Random Forest MAE"), f"{m.get('rf', 0):.1f}", "LKR"),
        (tr("Last price MAE", "අවසන් මිල MAE"), f"{m.get('last', 0):.1f}", "LKR"),
        (tr("3-month average MAE", "මාස 3 සාමාන්‍යය MAE"), f"{m.get('ma3', 0):.1f}", "LKR"),
        (tr("Forecast used?", "පුරෝකථනය භාවිතද?"), tr("Yes", "ඔව්") if summ.get("use_rf") else tr("No", "නැත"),
         summ.get("note", "")),
    ])

    items = get_items()
    opts = [i for i in fc["item_id"] if i in items.index]
    sel = st.selectbox(tr("Pick an item to view its price history", "මිල ඉතිහාසය බැලීමට ආහාරයක් තෝරන්න"),
                       opts, format_func=lambda k: nm(items.loc[k]), key="trend_item")
    g = hist[hist["item_id"] == sel].sort_values("date")
    st.line_chart(g.set_index("date")["price"])

    st.subheader(tr("Forecast comparison table", "පුරෝකථන සංසන්දන වගුව"))
    tbl = pd.DataFrame({
        tr("Food", "ආහාරය"): [nm(items.loc[i]) for i in fc["item_id"] if i in items.index],
        tr("Latest price", "අවසන් මිල"): fc["latest"].round(1),
        tr("RF forecast", "RF පුරෝකථනය"): fc["rf_next"].round(1),
        tr("RF MAE", "RF MAE"): fc["mae_rf"].round(1),
        tr("Last-price MAE", "අවසන් මිල MAE"): fc["mae_last"].round(1),
        tr("MA3 MAE", "MA3 MAE"): fc["mae_ma3"].round(1),
    })
    st.dataframe(tbl, use_container_width=True, hide_index=True, column_config={"Photo": st.column_config.ImageColumn("📷", width="small")})

    if st.button(tr("Use forecasts in the basket plan", "පුරෝකථන සැලැස්මේ භාවිත කරන්න"), key="use_fc"):
        st.session_state["use_forecast"] = True
        st.success(tr("Forecasts will now influence the basket plan (if RF beat the baselines).",
                      "පුරෝකථන දැන් සැලැස්මට බලපායි (RF පදනම් පරදවා ඇත්නම්)."))
    if st.button(tr("Back to latest verified prices", "අවසන් තහවුරු කළ මිලවලට"), key="off_fc"):
        st.session_state["use_forecast"] = False
        st.info(tr("Using latest verified prices.", "අවසන් තහවුරු කළ මිල භාවිත කරයි."))


# ------------------------------------------------------------------ Food Database
def render_database():
    items = get_items()
    st.title(tr("🥗 Food Database", "🥗 ආහාර දත්ත ගබඩාව"))
    st.caption(f"{PRICE_SOURCE} · {PRICE_DATE}")

    grp_filter = st.multiselect(tr("Filter by food group", "ආහාර කාණ්ඩය අනුව"), options=list(GROUP_LABELS),
                                format_func=glabel, key="db_group")
    search = st.text_input(tr("Search by name", "නම අනුව සොයන්න"), key="db_search").strip().lower()

    df = items.reset_index()
    if grp_filter:
        df = df[df["group"].isin(grp_filter)]
    if search:
        df = df[df["en"].str.lower().str.contains(search) | df["si"].str.lower().str.contains(search)]

    st.dataframe(pd.DataFrame({
        "Photo": df["image"].tolist(),
        tr("Food", "ආහාරය"): df["si"] if is_si() else df["en"],
        "Photo": df["image"].tolist(),
        tr("Group", "කාණ්ඩය"): df["group"].map(glabel),
        "Unit": df["unit"],
        tr("Price", "මිල"): [price_display(items, i, 1.0) for i in df["id"]],
        "kcal/100g": (df["kcal_kg"] / 10).round(1),
        tr("Protein g/100g", "ප්‍රෝටීන් g/100g"): (df["prot_kg"] / 10).round(1),
        tr("Max / person / month", "උපරිම / පුද්ගලයා / මාසය"): df["max_pp"],
    }), use_container_width=True, hide_index=True, height=460, column_config={"Photo": st.column_config.ImageColumn("📷", width="small")})


# ------------------------------------------------------------------ About & Limitations
def render_about():
    st.title(tr("ℹ️ About & Limitations", "ℹ️ විස්තර සහ සීමාවන්"))
    st.markdown(tr("""
### What SaviBasket AI does
- Re-plans a household's monthly food basket when prices, budgets or needs change
- Deducts existing pantry stock to compute the true net purchase quantity
- Ranks nutrition-preserving substitutes with the same culinary role
- Explains every change (linked to active constraints)
- Stress-tests the basket against 10%-20% price hikes and budget cuts
- Scores household food basket resilience

### What is NOT in the MVP
- Live supermarket APIs and automated receipt OCR
- All-district real-time price feeds
- Clinical diet prescriptions and daily meal plans
- Items outside the 30 core foods (sugar, oil, bread, tea, etc.)
- Forecasts are used only if Random Forest beats simple baselines

### Data & ethics
- Household profiles used for testing are synthetic or anonymised (no PII)
- Prices and nutrient values are sample data — replace with verified HARTI / World Bank values before final demo

### Important disclaimer
SaviBasket AI is a decision-support prototype, not a substitute for professional medical or clinical nutrition advice.
""", """
### SaviBasket AI කරන්නේ මොකද්ද
- මිල, අයවැය හෝ අවශ්‍යතා වෙනස් වන විට පවුලේ මාසික ආහාර කූඩය නැවත සැලසුම් කරයි
- ගෙදර තොගය අඩු කර ඇත්තටම මිලදී ගත යුතු ප්‍රමාණය ගණනය කරයි
- එකම ආහාර භූමිකාවක් ඇති, පෝෂණය රකින ආදේශක ශ්‍රේණිගත කරයි
- සෑම වෙනසක්ම පැහැදිලි කරයි (සක්‍රිය සීමාවන්ට සම්බන්ධව)
- 10%-20% මිල ඉහළ යාම් සහ අයවැය කැපීම් සමඟ පරීක්ෂා කරයි
- පවුලේ ආහාර කූඩ ඔරොත්තු දීමේ ලකුණු ගණනය කරයි

### MVP එකේ නැති දේ
- සජීවී සුපිරි වෙළඳසැල් API සහ රසීදු OCR
- සියලු දිස්ත්‍රික් සජීවී මිල පෝෂක
- සායනික ආහාර වට්ටෝරු සහ දෛනික ආහාර සැලසුම්
- ප්‍රධාන ආහාර 30න් පිටත අයිතම (සීනි, තෙල්, පාන්, තේ ආදිය)
- Random Forest පදනම් පරදවා ඇත්නම් පමණක් පුරෝකථන භාවිත වේ

### දත්ත සහ ආචාරධර්ම
- පරීක්ෂණ සඳහා භාවිත පවුල් පැතිකඩ කෘත්‍රිම හෝ නිර්නාමිකයි (PII නැත)
- මිල සහ පෝෂක අගයන් නියැදි දත්ත — අවසාන ප්‍රදර්ශනයට පෙර HARTI / ලෝක බැංකු අගයන් භාවිත කරන්න

### වැදගත් වියාජනය
SaviBasket AI යනු තීරණ ගැනීමට සහාය වන මූලාකෘතියකි. එය වෘත්තීය වෛද්‍ය හෝ සායනික පෝෂණ උපදෙස් වෙනුවට නොවේ.
"""), unsafe_allow_html=True)

    st.caption(f"{PRICE_SOURCE} · {PRICE_DATE}")
