from __future__ import annotations
# pages_main.py  --  SaviBasket AI | Part 5/7 (UPDATED: LKR/kg vs LKR/pcs)
"""Modules 1-4: Household Dashboard, Pantry Stock Manager, Smart Substitution Panel, Basket Comparison."""

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from nutrition_data import PROFILES, GROUP_LABELS
from optimizer import effective_price
from analysis import rank_substitutes, spend_ranking, short_text
from ui_common import (tr, is_si, lkr, wkey, load_profile, get_items, current_plan, go_to,
                       show_cards, photo_frame, status_badge, price_display, unit_label)

SLIDER_HTML = """
<div style="position:relative;width:100%;height:260px;border-radius:24px;overflow:hidden;box-shadow:0 10px 26px rgba(20,59,41,0.12);">
<img id="si" src="" style="width:100%;height:100%;object-fit:cover;">
<div id="sc" style="position:absolute;bottom:0;left:0;right:0;padding:14px 20px;background:linear-gradient(transparent,rgba(12,38,24,0.88));text-align:center;color:white;font-family:Arial,sans-serif;font-size:13.5px;"></div></div>
<script>
const S = [
 ["https://images.unsplash.com/photo-1490645935967-10de6ba17061?w=1400", "FRESH FOOD - Balance vegetables, grains and protein in every meal."],
 ["https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=1400", "LEAFY GREENS & MALLUM - Local greens boost micronutrients at low cost."],
 ["https://images.unsplash.com/photo-1547592180-85f173990554?w=1400", "SMART PANTRY PLANNING - Check home stock first to avoid duplicate purchases."],
 ["https://images.unsplash.com/photo-1511690743698-d9d85f2fbf38?w=1400", "PROTEIN & PULSES - Dhal, eggs, fish and legumes keep protein steady."]
];
let i = 0;
function show() { document.getElementById("si").src = S[i][0]; document.getElementById("sc").innerText = S[i][1]; }
show();
setInterval(function () { i = (i + 1) % S.length; show(); }, 5000);
</script>
"""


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


# ------------------------------------------------------------------ 1. dashboard
def render_dashboard():
    ss, items = st.session_state, get_items()
    badges = [tr("🥗 Nutrition-First", "🥗 පෝෂණය මුල් තැනට"), tr("🏠 Pantry-Aware", "🏠 ගෙදර තොගය අනුව"),
              tr("📉 Price Shock Ready", "📉 මිල උච්චාවචනවලට සූදානම්")]
    hero = ('<div class="hero-container"><h1>' + tr("Eat Well. Live Well.", "හොඳින් කන්න. සතුටින් ජීවත් වෙන්න.") + '</h1><p>'
            + tr("Re-plan your monthly food basket when prices, budget or needs change - without losing nutrition.",
                 "මිල, අයවැය හෝ අවශ්‍යතා වෙනස් වන විට පෝෂණය නොසැලී මාසික ආහාර කූඩය නැවත සැලසුම් කරන්න.")
            + '</p>' + "".join('<span class="hero-badge">' + b + '</span>' for b in badges) + '</div>')
    st.markdown(hero, unsafe_allow_html=True)

    names = list(PROFILES)
    c1, c2 = st.columns([3, 1])
    with c1:
        sel = st.selectbox(tr("Sample household profile", "නියැදි පවුල් පැතිකඩ"), names,
                           index=names.index(ss["profile_name"]), key="profile_select")
    with c2:
        st.write("")
        st.write("")
        if st.button(tr("Load profile", "පැතිකඩ පූරණය"), use_container_width=True, key="load_profile_btn"):
            load_profile(sel)
            st.rerun()

    st.subheader(tr("👨‍👩‍👧‍👦 Household details", "👨‍👩‍👧‍👦 පවුලේ විස්තර"))
    a, b, c = st.columns(3)
    with a:
        ss["members"] = int(st.number_input(tr("Family members", "පවුලේ සාමාජිකයන්"), min_value=1, max_value=20,
                                            value=int(ss["members"]), step=1, key=wkey("in_members")))
    with b:
        ss["budget"] = float(st.number_input(tr("Monthly food budget (LKR)", "මාසික ආහාර අයවැය (රු.)"),
                                             min_value=1000.0, max_value=1000000.0, value=float(ss["budget"]),
                                             step=1000.0, key=wkey("in_budget")))
    with c:
        ss["flexibility"] = st.slider(tr("Flexibility (0 = keep my old basket, 100 = maximum savings)",
                                         "නම්‍යශීලීභාවය (0 = පරණ කූඩය තබාගන්න, 100 = උපරිම ඉතිරිය)"),
                                      0, 100, int(round(ss["flexibility"] * 100)), key=wkey("in_flex")) / 100.0
    d, e = st.columns(2)
    with d:
        ss["energy_pp"] = int(st.number_input(tr("Energy floor per person/day (kcal, core items)", "පුද්ගලයෙකුට දිනකට ශක්ති අවම (kcal)"),
                                              min_value=800, max_value=3500, value=int(ss["energy_pp"]), step=50,
                                              key=wkey("in_energy"),
                                              help=tr("Covers only the modelled core foods (sugar, oil, bread, tea are outside the MVP).",
                                                      "මාදිලිගත ප්‍රධාන ආහාර සඳහා පමණි.")))
    with e:
        ss["protein_pp"] = int(st.number_input(tr("Protein floor per person/day (g, core items)", "පුද්ගලයෙකුට දිනකට ප්‍රෝටීන් අවම (g)"),
                                               min_value=10, max_value=120, value=int(ss["protein_pp"]), step=5,
                                               key=wkey("in_protein")))
    ss["excluded"] = st.multiselect(tr("Dietary preference: foods to exclude from the plan", "ආහාර මනාපය: සැලැස්මෙන් බැහැර කරන ආහාර"),
                                    options=list(items.index), default=[k for k in ss.get("excluded", []) if k in items.index],
                                    format_func=lambda k: nm(items.loc[k]), key=wkey("in_excl"))

    st.subheader(tr("🧺 Previous month's basket (quantity for the whole household)", "🧺 පසුගිය මාසයේ ආහාර කූඩය (මුළු පවුලටම ප්‍රමාණය)"))
    df = pd.DataFrame({
        "Item": [nm(r) for _, r in items.iterrows()],
        "Photo": items["image"].tolist(),
        "Group": [glabel(g) for g in items["group"]],
        "Unit": [unit_label(items, i) for i in items.index],
        "price": [price_display(items, i, 1.0) for i in items.index],
        "qty": [float(ss["baseline"].get(i, 0.0)) for i in items.index],
    }, index=items.index)
    edited = st.data_editor(
        df, key=wkey("baseline_editor"), use_container_width=True, hide_index=True, height=360,
        disabled=["Photo", "Item", "Group", "Unit", "price"],
        column_config={"Photo": st.column_config.ImageColumn("📷", width="small"),
                       "Item": st.column_config.TextColumn(tr("Food", "ආහාරය")),
                       "Group": st.column_config.TextColumn(tr("Food group", "කාණ්ඩය")),
                       "Unit": st.column_config.TextColumn("Unit"),
                       "price": st.column_config.TextColumn(tr("Price", "මිල")),
                       "qty": st.column_config.NumberColumn(tr("Old basket", "පරණ කූඩය"), min_value=0.0, step=0.25, format="%.2f")})
    ss["baseline"] = {i: float(v) for i, v in edited["qty"].fillna(0.0).items() if float(v) > 0}

    h, res, base = current_plan()
    saving = base["cost_full"] - res.cost
    pct = 100.0 * saving / base["cost_full"] if base["cost_full"] > 0 else 0.0
    st.write("")
    show_cards([
        (tr("💰 Monthly budget", "💰 මාසික අයවැය"), lkr(h["budget"]), tr(f"For {ss['members']} members", f"සාමාජිකයන් {ss['members']}ක් සඳහා")),
        (tr("🧺 Repeat old list", "🧺 පරණ ලැයිස්තුවම"), lkr(base["cost_full"]), tr("Static baseline", "ස්ථිතික පදනම")),
        (tr("✅ AI basket", "✅ AI කූඩය"), lkr(res.cost), tr(f"{int((res.qty > 0).sum())} items to buy", f"මිලදී ගන්න ආහාර {int((res.qty > 0).sum())}")),
        (tr("💚 Saved vs repeat list", "💚 ඉතිරිය"), lkr(saving), f"{pct:.0f}%", "#0f766e"),
    ])
    st.markdown(status_badge(res.status), unsafe_allow_html=True)
    shortfall_block(res)

    st.write("")
    n1, n2, n3 = st.columns(3)
    with n1:
        if st.button(tr("🏡 Add pantry stock", "🏡 ගෙදර තොගය එක් කරන්න"), use_container_width=True, key="cta_pantry"):
            go_to("pantry")
    with n2:
        if st.button(tr("⚖️ See basket comparison", "⚖️ කූඩ සංසන්දනය බලන්න"), use_container_width=True, key="cta_compare"):
            go_to("compare")
    with n3:
        if st.button(tr("📈 Test a price shock", "📈 මිල කම්පනයක් පරීක්ෂා කරන්න"), use_container_width=True, key="cta_shock"):
            go_to("shock")
    st.write("")
    components.html(SLIDER_HTML, height=276)


# ------------------------------------------------------------------ 2. pantry
def render_pantry():
    ss = st.session_state
    h0, _, _ = current_plan()
    items, q = h0["items"], h0["q"]
    st.title(tr("🏡 Pantry Stock Manager", "🏡 ගෙදර තොග කළමනාකරණය"))
    st.caption(tr("Enter what is already at home. The optimizer deducts it, so you only buy the true net quantity.",
                  "දැනටමත් ගෙදර ඇති ප්‍රමාණය ඇතුළත් කරන්න. ඒ අනුව ඇත්තටම මිලදී ගත යුතු ප්‍රමාණය පමණක් ගණනය වේ."))
    df = pd.DataFrame({"Photo": items["image"].tolist(),
                       "Item": [nm(r) for _, r in items.iterrows()],
                       "Unit": [unit_label(items, i) for i in items.index],
                       "Old": q.to_numpy(float),
                       "Pantry": [float(ss["pantry"].get(i, 0.0)) for i in items.index]}, index=items.index)
    edited = st.data_editor(
        df, key=wkey("pantry_editor"), use_container_width=True, hide_index=True, height=380,
        disabled=["Photo", "Item", "Unit", "Old"],
        column_config={"Photo": st.column_config.ImageColumn("📷", width="small"),
                       "Item": st.column_config.TextColumn(tr("Food", "ආහාරය")),
                       "Unit": st.column_config.TextColumn("Unit"),
                       "Old": st.column_config.NumberColumn(tr("Old basket", "පරණ කූඩය"), format="%.2f"),
                       "Pantry": st.column_config.NumberColumn(tr("In pantry", "ගෙදර ඇති"), min_value=0.0, step=0.25, format="%.2f")})
    ss["pantry"] = {i: float(v) for i, v in edited["Pantry"].fillna(0.0).items() if float(v) > 0}

    h, res, base = current_plan()
    p = h["p"]
    price = pd.Series(effective_price(items, h["mult"]), index=items.index)
    covered = int(((p >= q - 0.01) & (q > 0) & (p > 0)).sum())
    show_cards([
        (tr("🏡 Pantry value", "🏡 තොගයේ වටිනාකම"), lkr(float((price * p).sum())), tr("At current prices", "වත්මන් මිලට")),
        (tr("♻️ Duplicate purchase avoided", "♻️ දෙවරක් ගැනීම වළක්වා"), lkr(base["dup_avoided"]), tr("vs repeating the old list", "පරණ ලැයිස්තුවට සාපේක්ෂව"), "#0f766e"),
        (tr("✅ Items fully covered", "✅ සම්පූර්ණයෙන් ආවරණය"), str(covered), tr("Nothing to buy", "මිලදී ගැනීම අවශ්‍ය නැත")),
        (tr("🛒 Net AI purchase", "🛒 AI ශුද්ධ මිලදී ගැනීම"), lkr(res.cost), tr("After pantry deduction", "තොගය අඩු කළ පසු")),
    ])
    st.subheader(tr("Net purchase need", "ශුද්ධ මිලදී ගැනීමේ අවශ්‍යතාව"))
    hide = st.toggle(tr("Hide items fully covered by the pantry", "ගෙදර තොගයෙන් ආවරණය වූ ආහාර සඟවන්න"), key="pantry_hide")
    rows = []
    for i in items.index:
        if q[i] <= 0 and p[i] <= 0 and res.qty[i] <= 0:
            continue
        net = max(q[i] - p[i], 0.0)
        if hide and net <= 0.01 and res.qty[i] <= 0.01:
            continue
        rows.append({"Photo": items.at[i, "image"], tr("Food", "ආහාරය"): nm(items.loc[i]), "Unit": unit_label(items, i),
                     tr("Price", "මිල"): price_display(items, i, h["mult"][i]),
                     tr("Old", "පරණ"): q[i], tr("Pantry", "තොගය"): p[i],
                     tr("Net need", "ශුද්ධ අවශ්‍ය"): net, tr("AI buys", "AI මිලදී ගන්නා"): float(res.qty[i])})
    if rows:
        df_net = pd.DataFrame(rows)
        for _c in df_net.columns:
            if pd.api.types.is_numeric_dtype(df_net[_c]):
                df_net[_c] = df_net[_c].round(2)
        st.dataframe(
            df_net,
            use_container_width=True,
            hide_index=True,
            column_config={"Photo": st.column_config.ImageColumn("📷", width="small")},
        )
    else:
        st.info(tr("Nothing to show yet.", "තවම පෙන්වීමට කිසිවක් නැත."))


# ------------------------------------------------------------------ 3. substitution
def _apply_swap(src, alt, qty, eq):
    ss = st.session_state
    base = dict(ss["baseline"])
    base[src] = max(0.0, base.get(src, 0.0) - qty)
    if base[src] <= 0:
        base.pop(src)
    base[alt] = max(0.25, round((base.get(alt, 0.0) + eq) / 0.25) * 0.25)
    ss["baseline"] = base
    ss["profile_ver"] = ss.get("profile_ver", 0) + 1


def render_subs():
    h, res, base = current_plan()
    items, q, p = h["items"], h["q"], h["p"]
    si = is_si()
    st.title(tr("🔄 Smart Substitution Panel", "🔄 ස්මාර්ට් ආදේශක"))
    st.caption(tr("Ranked, nutrition-preserving alternatives with the same culinary role. Suitability = nutrition match 35% + food group 20% + cost reduction 30% + culinary fit 15%.",
                  "එකම ආහාර භූමිකාවක් ඇති, පෝෂණය රකින ආදේශක. ගැළපීම = පෝෂණය 35% + කාණ්ඩය 20% + වියදම් අඩුවීම 30% + ඉවුම් පිහුම් ගැළපීම 15%."))
    spend = spend_ranking(items, q, h["p"], h["mult"])
    if len(spend):
        st.markdown(tr("**Biggest net spend (budget bottlenecks):** ", "**වැඩිම ශුද්ධ වියදම (අයවැය අවහිර):** ")
                    + " · ".join(f"{nm(items.loc[i])} ({lkr(v)})" for i, v in spend.head(5).items()))
    options = list(items.index)
    default = spend.index[0] if len(spend) else options[0]
    c1, c2, c3 = st.columns([3, 1, 2])
    with c1:
        sel = st.selectbox(tr("Food to replace", "ආදේශ කළ යුතු ආහාරය"), options, index=options.index(default),
                           format_func=lambda k: nm(items.loc[k]), key="subs_item")
    with c2:
        qty = st.number_input(tr("Quantity", "ප්‍රමාණය"), min_value=0.25, max_value=500.0,
                              value=float(max(q[sel], 1.0)), step=0.25, key=f"subs_qty_{sel}")
    with c3:
        st.write("")
        st.write("")
        only_cheaper = st.toggle(tr("Only cheaper alternatives", "ලාභදායී විකල්ප පමණි"), value=True, key="subs_cheaper")
    src = items.loc[sel]
    with st.container(border=True):
        a, b = st.columns([1, 2])
        with a:
            st.markdown(photo_frame(src["image"], src["en"], 150), unsafe_allow_html=True)
        with b:
            st.markdown(f"### {nm(src)}")
            st.caption(f"{price_display(items, sel, h['mult'][sel])} · {src['kcal_kg'] / 10:.0f} kcal/100 g · {src['prot_kg'] / 10:.1f} g protein/100 g · {glabel(src['group'])}")
    ranked = rank_substitutes(items, sel, float(qty), h["mult"], top_n=6, only_cheaper=only_cheaper)
    if ranked.empty:
        st.info(tr("No cheaper alternative with the same culinary role was found.", "එකම භූමිකාවක් ඇති ලාභදායී විකල්පයක් හමු නොවීය."))
        return
    st.subheader(tr("Top alternatives", "හොඳම විකල්ප"))
    top = ranked.head(3)
    for col, (_, r) in zip(st.columns(len(top)), top.iterrows()):
        with col:
            with st.container(border=True):
                st.markdown(photo_frame(items.at[r["id"], "image"], r["name"], 150), unsafe_allow_html=True)
                st.markdown("**" + (r["name_si"] if si else r["name"]) + "**")
                st.markdown('<span class="nutrition-pill">' + f"{r['suitability'] * 100:.0f}% " + tr("suitable", "ගැළපේ") + '</span>', unsafe_allow_html=True)
                st.caption(tr(f"{r['eq_qty']:.2f} replaces {qty:.2f} · saves {lkr(r['saving'])} ({r['saving_pct']:.0f}%)",
                              f"{r['eq_qty']:.2f} ≈ {qty:.2f} · ඉතිරිය {lkr(r['saving'])} ({r['saving_pct']:.0f}%)"))
    show = pd.DataFrame({
        "Photo": [items.at[i, "image"] for i in ranked["id"]],
        tr("Alternative", "විකල්පය"): ranked["name_si"] if si else ranked["name"],
        tr("Equivalent qty", "සමාන ප්‍රමාණය"): ranked["eq_qty"], tr("Cost (LKR)", "වියදම (රු.)"): ranked["cost"],
        tr("Saving (LKR)", "ඉතිරිය (රු.)"): ranked["saving"], tr("Saving %", "ඉතිරිය %"): ranked["saving_pct"],
        tr("Nutrition match %", "පෝෂණ ගැළපීම %"): ranked["nutrition"] * 100, tr("Culinary fit %", "ඉවුම් ගැළපීම %"): ranked["culinary"] * 100,
        tr("Suitability %", "ගැළපීම %"): ranked["suitability"] * 100,
        "kcal/100g": ranked["kcal100"], tr("Protein g/100g", "ප්‍රෝටීන් g/100g"): ranked["prot100"],
    })
    st.dataframe(show, use_container_width=True, hide_index=True, column_config={"Photo": st.column_config.ImageColumn("📷", width="small")})
    st.caption(tr("Equivalent quantity supplies the same protein (curry/dairy roles) or energy (staples) as the original.",
                  "සමාන ප්‍රමාණය මුල් ආහාරයේ ප්‍රෝටීන් (කරි/කිරි) හෝ ශක්තිය (ප්‍රධාන ආහාර) ම සපයයි."))
    pick = st.selectbox(tr("Use this alternative in my basket", "මෙම විකල්පය මගේ කූඩයට භාවිත කරන්න"), list(ranked["id"]),
                        format_func=lambda k: nm(items.loc[k]), key=f"subs_pick_{sel}")
    if st.button(tr("✅ Apply substitution", "✅ ආදේශය යොදන්න"), key="subs_apply"):
        _apply_swap(sel, pick, float(qty), float(ranked.loc[ranked["id"] == pick, "eq_qty"].iloc[0]))
        st.rerun()


# ------------------------------------------------------------------ 4. comparison
def render_compare():
    h, res, base = current_plan()
    items, q, p, req = h["items"], h["q"], h["p"], h["req"]
    price = pd.Series(effective_price(items, h["mult"]), index=items.index)
    st.title(tr("⚖️ Basket Comparison", "⚖️ ආහාර කූඩ සංසන්දනය"))
    st.markdown(status_badge(res.status), unsafe_allow_html=True)
    shortfall_block(res)
    saving = base["cost_full"] - res.cost
    pct = 100.0 * saving / base["cost_full"] if base["cost_full"] > 0 else 0.0
    show_cards([
        (tr("🧺 Repeat old list", "🧺 පරණ ලැයිස්තුවම"), lkr(base["cost_full"]), tr("Buy everything again", "සියල්ලම නැවත ගැනීම")),
        (tr("🧺 Repeat minus pantry", "🧺 පරණ - ගෙදර තොගය"), lkr(base["cost_net"]), tr("Pantry deducted only", "තොගය පමණක් අඩු කළ")),
        (tr("✅ AI basket", "✅ AI කූඩය"), lkr(res.cost), tr("Optimised", "ප්‍රශස්ත කළ")),
        (tr("💚 Total savings", "💚 මුළු ඉතිරිය"), lkr(saving), f"{pct:.0f}% · " + tr("duplicates avoided ", "දෙවරක් ගැනීම වළක්වා ") + lkr(base["dup_avoided"]), "#0f766e"),
    ])
    st.subheader(tr("Nutrition & food-group check", "පෝෂණ සහ ආහාර කාණ්ඩ පරීක්ෂාව"))
    spec = [(tr("Energy (kcal)", "ශක්තිය (kcal)"), req["energy_min"], base["ev"]["energy"], res.ev["energy"]),
            (tr("Protein (g)", "ප්‍රෝටීන් (g)"), req["protein_min"], base["ev"]["protein"], res.ev["protein"])]
    for g, gm in req["group_min"].items():
        spec.append((glabel(g), gm, base["ev"]["groups"].get(g, 0.0), res.ev["groups"].get(g, 0.0)))
    ok = lambda v, m: "✅" if v >= m * (1 - 1e-4) else "⚠️"
    comp = pd.DataFrame([{tr("Requirement", "අවශ්‍යතාව"): n, tr("Minimum", "අවම"): m, tr("Repeat list", "පරණ ලැයිස්තුව"): b,
                          "  ": ok(b, m), tr("AI basket", "AI කූඩය"): a, " ": ok(a, m)} for n, m, b, a in spec])
    st.dataframe(comp.round(1), use_container_width=True, hide_index=True)

    st.subheader(tr("Item-by-item", "ආහාර අනුව"))
    rows = []
    for i in items.index:
        if q[i] <= 0 and p[i] <= 0 and res.qty[i] <= 0:
            continue
        rows.append({"Photo": items.at[i, "image"], tr("Food", "ආහාරය"): nm(items.loc[i]), "Unit": unit_label(items, i),
                     tr("Price", "මිල"): price_display(items, i, h["mult"][i]),
                     tr("Old", "පරණ"): q[i], tr("Pantry", "තොගය"): p[i],
                     tr("AI buys", "AI ගන්නා"): float(res.qty[i]), tr("Final total", "අවසාන මුළු"): float(res.avail[i]),
                     tr("Change", "වෙනස"): float(res.avail[i] - q[i]),
                     tr("Old cost", "පරණ වියදම"): float(price[i] * q[i]), tr("AI cost", "AI වියදම"): float(price[i] * res.qty[i])})
    if rows:
        tbl = pd.DataFrame(rows).sort_values(tr("AI cost", "AI වියදම"), ascending=False)
        st.dataframe(tbl, use_container_width=True, hide_index=True, column_config={"Photo": st.column_config.ImageColumn("📷", width="small")})
    st.subheader(tr("Cost by food group", "ආහාර කාණ්ඩ අනුව වියදම"))
    gc = pd.DataFrame({tr("Repeat list", "පරණ ලැයිස්තුව"): (price * q).groupby(items["group"]).sum(),
                       tr("AI plan", "AI සැලැස්ම"): (price * res.qty).groupby(items["group"]).sum()})
    gc.index = [glabel(g) for g in gc.index]
    st.bar_chart(gc)

    lines = [f"SaviBasket AI - shopping list ({st.session_state['members']} members)"]
    for i in items.index:
        if res.qty[i] > 0:
            lines.append(f"- {items.at[i, 'en']}: {res.qty[i]:.2f} x {price_display(items, i, h['mult'][i])} = LKR {price[i] * res.qty[i]:,.0f}")
    lines.append(f"TOTAL: LKR {res.cost:,.0f}")
    st.download_button(tr("⬇️ Download shopping list (.txt)", "⬇️ සාප්පු ලැයිස්තුව බාගන්න (.txt)"), data="\n".join(lines),
                       file_name="savibasket_shopping_list.txt", key="dl_shopping")
