from __future__ import annotations
import os

import base64
# ui_common.py  --  SaviBasket AI | Part 4/7
import pandas as pd
import streamlit as st
from nutrition_data import get_items_df, PROFILES, DEFAULT_ENERGY_PP_DAY, DEFAULT_PROTEIN_PP_DAY, PLACEHOLDER_PHOTO
from optimizer import build_requirements, plan_basket, repeat_baseline
from analysis import load_price_history, evaluate_forecasts, forecast_multipliers

PAGES = [
    ("dashboard",  "🏡✨ Household Dashboard",        "🏡✨ පවුලේ උපකරණ පුවරුව"),
    ("pantry",     "🧺📦 Pantry Stock Manager",       "🧺📦 ගෙදර තොග කළමනාකරණය"),
    ("subs",       "🔁🥗 Smart Substitution Panel",   "🔁🥗 ස්මාර්ට් ආදේශක"),
    ("compare",    "⚖️🛒 Basket Comparison",          "⚖️🛒 ආහාර කූඩ සංසන්දනය"),
    ("why",        "💡🔍 Why This Recommendation?",   "💡🔍 මෙම නිර්දේශය ඇයි?"),
    ("shock",      "📈⚡ Price Shock Simulator",      "📈⚡ මිල කම්පන අනුකාරකය"),
    ("resilience", "🛡️🏆 Resilience Report",         "🛡️🏆 ඔරොත්තු දීමේ වාර්තාව"),
    ("trends",     "📊📉 Price Trends",               "📊📉 මිල ප්‍රවණතා"),
    ("database",   "🥗🍎 Food Database",              "🥗🍎 ආහාර දත්ත ගබඩාව"),
    ("about",      "ℹ️📌 About & Limitations",        "ℹ️📌 විස්තර සහ සීමාවන්"),
]

BG_URLS = {
    "dashboard": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=1800&q=80",
    "pantry": "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=1800&q=80",
    "subs": "https://images.unsplash.com/photo-1540420773420-3366772f4999?auto=format&fit=crop&w=1800&q=80",
    "compare": "https://images.unsplash.com/photo-1490645935967-10de6ba17061?auto=format&fit=crop&w=1800&q=80",
    "database": "https://images.unsplash.com/photo-1540420773420-3366772f4999?auto=format&fit=crop&w=1800&q=80",
}

LEAF_SVG = ('<svg viewBox="0 0 64 64" width="44" height="44" style="display:block;filter:drop-shadow(0 0 10px rgba(250,204,21,0.75));">'
            '<defs><linearGradient id="sbg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#16a34a"/>'
            '<stop offset="55%" stop-color="#0d9488"/><stop offset="100%" stop-color="#eab308"/></linearGradient></defs>'
            '<rect x="3" y="3" width="58" height="58" rx="18" fill="url(#sbg)" stroke="#fef08a" stroke-width="2"/>'
            '<path d="M22 25 C22 18, 42 18, 42 25" fill="none" stroke="#fef08a" stroke-width="2.7" stroke-linecap="round"/>'
            '<path d="M15 26 H49 L45.3 45.5 C44.8 48, 42.7 49.5, 40.2 49.5 H23.8 C21.3 49.5, 19.2 48, 18.7 45.5 Z" fill="rgba(255,255,255,0.18)" stroke="#ffffff" stroke-width="2.5" stroke-linejoin="round"/>'
            '<path d="M27 39.5 C27 32.5, 33.5 29.5, 39.5 30 C39 36, 34.5 41, 27 39.5 Z" fill="#bef264" stroke="#ecfccb" stroke-width="1.3"/></svg>')

CSS = """

.sb-3d-photo-frame,
.sb-3d-photo-frame.sb-3d-photo-frame,
[data-testid="stImage"] .sb-3d-photo-frame {
    position: relative !important;
    width: 100% !important;
    border-radius: 21px !important;
    overflow: hidden !important;
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    outline: none !important;
    padding: 0 !important;
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.22) !important;
}
.sb-3d-photo-frame img,
.sb-3d-photo-frame img.sb-bg-blur,
.sb-3d-photo-frame img.sb-fg-img {
    width: 100% !important;
    height: 100% !important;
    object-fit: cover !important;
    display: block !important;
    border-radius: 21px !important;
    border: none !important;
    background: transparent !important;
    filter: none !important;
}

@import url('https://fonts.googleapis.com/css2?family=Cinzel+Decorative:wght@700;900&family=Noto+Sans+Sinhala:wght@400;600;800&family=Playfair+Display:wght@700;800&family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
html, body, .stApp, [data-testid="stSidebar"] { font-family: 'Plus Jakarta Sans','Noto Sans Sinhala',sans-serif !important; font-size: 15px; }
[data-testid="stAppViewContainer"], .stApp { background: __BG__ !important; background-size: cover !important; background-position: center !important; background-attachment: fixed !important; }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="collapsedControl"], [data-testid="stSidebarCollapseButton"] button { background: linear-gradient(135deg,#0f3d2e,#14532d 65%,#78350f) !important; color: #fde047 !important; border: 2px solid #fde047 !important; border-radius: 14px !important; opacity: 1 !important; visibility: visible !important; }
.block-container { padding-top: 1rem; padding-bottom: 2.2rem; }
.main .stMarkdown, .main .stMarkdown p, .main .stMarkdown li, .main .stCaption, .main [data-testid="stCaptionContainer"], .main [data-testid="stMetricLabel"], .main [data-testid="stMetricValue"], .main h1, .main h2, .main h3, .main h4 { color: #0f172a !important; }
.main h1, .main h2 { font-family: 'Playfair Display','Noto Sans Sinhala',serif !important; font-weight: 800 !important; color: #14532d !important; }
.main h3 { font-weight: 800 !important; color: #0f766e !important; }
.main [data-testid="stTabs"] button { color: #14532d !important; font-weight: 800 !important; background: rgba(255,255,255,0.75) !important; border-radius: 12px 12px 0 0 !important; margin-right: 4px !important; }
.main [data-testid="stTabs"] button[aria-selected="true"] { background: #ffffff !important; border-bottom: 3px solid #eab308 !important; }

/* SIDEBAR BACKGROUND */
section[data-testid="stSidebar"] {
  position: relative !important;
  background: linear-gradient(180deg, rgba(8,28,20,0.86) 0%, rgba(12,44,30,0.82) 45%, rgba(6,20,14,0.90) 100%), url('https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=1200&q=85') !important;
  background-size: cover !important; background-position: center !important; background-repeat: no-repeat !important;
  border-right: 2px solid rgba(253,224,71,0.55) !important;
  box-shadow: inset -14px 0 34px rgba(0,0,0,0.60) !important;
}
section[data-testid="stSidebar"] > div { position: relative; z-index: 2; }

.sb-brand-box { display: flex; align-items: center; gap: 11px; padding: 10px 12px; border-radius: 16px; background: rgba(255,255,255,0.08); border: 1px solid rgba(253,224,71,0.38); margin-bottom: 14px; }
.sb-brand-title { font-family: 'Cinzel Decorative','Playfair Display',serif !important; font-size: 20px; font-weight: 900; color: #ffffff !important; }
.sb-brand-title span { color: #fde047 !important; text-shadow: 0 0 12px rgba(253,224,71,0.55); }
.sb-brand-sub { font-size: 11px; color: #bbf7d0 !important; font-weight: 600; }
.sb-lang-label { font-size: 12.5px; font-weight: 800; color: #fde047 !important; margin-bottom: 6px; }
.sb-menu-heading { font-size: 12.5px; font-weight: 900; color: #fde047 !important; letter-spacing: 1.2px; margin: 16px 0 10px 2px; }
section[data-testid="stSidebar"] [data-baseweb="select"] > div { background-color: rgba(15,23,42,0.78) !important; border: 1.5px solid rgba(253,224,71,0.60) !important; border-radius: 12px !important; }
section[data-testid="stSidebar"] [data-baseweb="select"] span, section[data-testid="stSidebar"] [data-baseweb="select"] div { color: #fef08a !important; font-weight: 800 !important; }

/* ===== NAVIGATION MENU (FIXED: VISIBLE GOLD TEXT + SYMBOLS + SHINY GREEN TICK) ===== */
section[data-testid="stSidebar"] div[role="radiogroup"] { display: flex !important; flex-direction: column !important; gap: 11px !important; width: 100% !important; }
section[data-testid="stSidebar"] div[role="radiogroup"] > div { display: flex !important; flex-direction: column !important; gap: 11px !important; width: 100% !important; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  display: flex !important; flex-direction: row !important; align-items: center !important; justify-content: flex-start !important;
  width: 100% !important; min-height: 58px !important; box-sizing: border-box !important;
  background: linear-gradient(145deg, rgba(10,36,24,0.90), rgba(5,18,12,0.94)) !important;
  border: 1.8px solid rgba(253,224,71,0.65) !important; border-radius: 16px !important;
  padding: 11px 15px !important; margin: 0 !important; cursor: pointer !important;
  backdrop-filter: blur(6px) !important;
  box-shadow: 0 4px 14px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.06) !important;
  transition: all 0.3s ease !important; position: relative !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
  background: linear-gradient(145deg, rgba(22,101,52,0.95), rgba(15,118,110,0.92)) !important;
  border-color: #FFD700 !important; transform: translateX(4px) !important;
  box-shadow: 0 6px 20px rgba(255,215,0,0.35), 0 0 0 1px rgba(255,215,0,0.5) !important;
}

/* Radio circle - Unchecked Gold Ring */
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child,
section[data-testid="stSidebar"] div[role="radiogroup"] label input[type="radio"] + div {
  width: 28px !important; height: 28px !important; min-width: 28px !important; border-radius: 50% !important;
  border: 2px solid #FFD700 !important; background: rgba(0,0,0,0.60) !important;
  box-shadow: 0 0 8px rgba(255,215,0,0.55) !important;
  display: flex !important; align-items: center !important; justify-content: center !important;
  margin-right: 13px !important; flex-shrink: 0 !important; position: relative !important;
}

/* Selected Radio Circle - Shiny Green + White Tick */
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) > div:first-child,
section[data-testid="stSidebar"] div[role="radiogroup"] label input[type="radio"]:checked + div {
  background: linear-gradient(135deg, #15803d 0%, #22c55e 50%, #4ade80 100%) !important;
  border-color: #86efac !important;
  box-shadow: 0 0 14px #22c55e, 0 0 28px rgba(34,197,94,0.85), inset 0 0 8px #ffffff !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) > div:first-child::after,
section[data-testid="stSidebar"] div[role="radiogroup"] label input[type="radio"]:checked + div::after {
  content: "✔" !important; color: #ffffff !important; font-size: 17px !important; font-weight: 900 !important;
  line-height: 1 !important; text-shadow: 0 0 8px #ffffff, 0 0 14px #4ade80 !important; display: block !important;
}

/* TEXT - LARGE SHINY GOLD */
section[data-testid="stSidebar"] div[role="radiogroup"] label p,
section[data-testid="stSidebar"] div[role="radiogroup"] label span {
  font-size: 17.5px !important; font-weight: 900 !important;
  color: #FFD700 !important; -webkit-text-fill-color: #FFD700 !important;
  text-shadow: 0 0 8px rgba(255,215,0,0.85), 0 2px 3px rgba(0,0,0,0.95) !important;
  letter-spacing: 0.3px !important; line-height: 1.3 !important; white-space: normal !important;
}

/* Selected Card - Shiny Gold + Green Glow */
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: linear-gradient(135deg, rgba(21,128,61,0.95) 0%, rgba(234,179,8,0.55) 50%, rgba(22,163,74,0.95) 100%) !important;
  background-size: 220% 220% !important; border: 2.2px solid #FFD700 !important;
  box-shadow: 0 0 22px rgba(255,215,0,0.85), 0 0 42px rgba(34,197,94,0.60), inset 0 0 16px rgba(255,215,0,0.40) !important;
  animation: navGoldGreenShine 2.4s ease infinite !important; transform: translateX(5px) !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p,
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) span {
  color: #FFF8B0 !important; -webkit-text-fill-color: #FFF8B0 !important;
  text-shadow: 0 0 12px #FFD700, 0 0 22px #f59e0b, 0 2px 4px #000000 !important;
}
@keyframes navGoldGreenShine { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }

/* REST OF UI - UNCHANGED */
.sb-live-card { background: linear-gradient(135deg,rgba(21,128,61,0.35),rgba(15,118,110,0.35)); border: 1px solid rgba(253,224,71,0.45); border-radius: 14px; padding: 12px 13px; }
.sb-live-kicker { font-size: 11px; font-weight: 800; color: #fde047 !important; }
.sb-live-val { font-size: 15px; font-weight: 800; color: #ffffff !important; margin-top: 4px; }
.header-showcase { text-align: center; padding: 16px 20px 20px 20px; margin-bottom: 10px; border-radius: 26px; background: linear-gradient(135deg,rgba(12,42,30,0.92),rgba(19,78,56,0.90),rgba(120,72,12,0.85)); border: 1.5px solid rgba(253,224,71,0.45); }
.brand-row { display: inline-flex; align-items: center; justify-content: center; gap: 14px; flex-wrap: wrap; }
.brand { font-family: 'Cinzel Decorative','Playfair Display',serif !important; font-size: clamp(2rem,4.4vw,3.2rem); font-weight: 900; letter-spacing: 0.06em; display: inline-flex; align-items: baseline; }
.brand-basket-group { margin-left: 10px; }
.sb-char { display: inline-block; padding: 0 1.5px; animation: sbShine 3s ease-in-out infinite; }
.brand-savi-group .sb-char { background: linear-gradient(180deg,#ffffff,#bbf7d0 55%,#4ade80); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.brand-basket-group .sb-char { background: linear-gradient(180deg,#fef9c3,#fde047 52%,#f59e0b); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.tagline { color: #fef08a; font-size: 12.5px; letter-spacing: 2.5px; font-weight: 800; margin-top: 8px; }
@keyframes sbShine { 0%,100% { filter: brightness(1); } 50% { filter: brightness(1.35) drop-shadow(0 0 8px rgba(254,240,138,0.65)); } }
.hero-container { padding: 30px 28px; border-radius: 26px; background: linear-gradient(120deg,rgba(12,46,33,0.93),rgba(20,83,65,0.86)), url('https://images.unsplash.com/photo-1490645935967-10de6ba17061?w=1600'); background-size: cover; background-position: center; color: white; margin-bottom: 14px; }
.hero-container h1 { color: #fef08a !important; font-size: clamp(1.8rem,3.4vw,2.8rem) !important; }
.hero-container p { color: #f0fdf4 !important; font-size: 16px; }
.hero-badge { display: inline-block; margin: 0 8px 8px 0; background: rgba(255,255,255,0.14); border: 1px solid rgba(254,240,138,0.45); padding: 6px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; color: #fef9c3; }
.stat-card { background: rgba(255,255,255,0.96); border-radius: 18px; padding: 14px 16px; border: 1px solid rgba(21,128,61,0.22); height: 100%; }
.stat-label { font-size: 12px; font-weight: 800; color: #0f766e; text-transform: uppercase; }
.stat-val { font-size: 21px; font-weight: 800; color: #14532d; margin: 4px 0; }
.stat-sub { font-size: 12px; font-weight: 600; color: #334155; }
.resilience-banner { background: linear-gradient(135deg,rgba(236,253,245,0.98),rgba(209,250,229,0.98)); border-left: 5px solid #0d9488; border-radius: 16px; padding: 14px 20px; margin: 14px 0; color: #0f172a; }
.swap-box { background: rgba(255,251,235,0.98); border-left: 4px solid #d97706; border-radius: 14px; padding: 12px 16px; margin: 10px 0; color: #1e293b; }
.why-box { background: rgba(255,255,255,0.97); border-left: 4px solid #0d9488; border-radius: 12px; padding: 10px 14px; margin: 8px 0; color: #0f172a; }
.nutrition-pill { display: inline-block; background: #ecfdf5; color: #065f46; border: 1px solid #6ee7b7; padding: 3px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }
.pill-ok { display: inline-block; background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 3px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 800; }
.pill-warn { display: inline-block; background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; padding: 3px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 800; }
.pill-bad { display: inline-block; background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; padding: 3px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 800; }






/* === PHOTO FRAME: NO GREEN BOX, ONLY SHADOW === */







/* FORCE: remove green box, shadow only */




/* === SHADOW ONLY: remove green box, add soft shadow === */
div
div
div
"""

def setup_page():
    st.set_page_config(page_title="SaviBasket AI", page_icon="🌿", layout="wide", initial_sidebar_state="expanded")

def inject_css(page: str):
    bg = ("linear-gradient(135deg, rgba(244,249,242,0.90) 0%, rgba(231,242,227,0.92) 100%), url('" + BG_URLS.get(page, BG_URLS["dashboard"]) + "')")
    css = CSS.replace("__BG__", bg)
    css = "\n".join(line.strip() for line in css.splitlines() if line.strip())
    st.markdown("<style>" + css + "</style>", unsafe_allow_html=True)

def is_si() -> bool:
    return st.session_state.get("language", "Sinhala") == "Sinhala"

def tr(en: str, si: str) -> str:
    return si if is_si() else en

def lkr(x) -> str:
    return f"LKR {float(x):,.0f}"

def wkey(name: str) -> str:
    return f"{name}_{st.session_state.get('profile_ver', 0)}"

def load_profile(name: str):
    p, ss = PROFILES[name], st.session_state
    ss["profile_name"] = name
    ss["members"] = int(p["members"])
    ss["budget"] = float(p["budget"])
    ss["baseline"] = {k: float(v) for k, v in p["baseline"].items()}
    ss["pantry"] = {k: float(v) for k, v in p["pantry"].items()}
    ss["custom_mult"] = {}
    ss["shock_pct"] = 0
    ss["budget_cut"] = 0
    ss["profile_ver"] = ss.get("profile_ver", 0) + 1

def init_state():
    ss = st.session_state
    if "initialised" in ss: return
    ss["language"] = "Sinhala"
    ss["nav_radio"] = "dashboard"
    ss["energy_pp"] = DEFAULT_ENERGY_PP_DAY
    ss["protein_pp"] = DEFAULT_PROTEIN_PP_DAY
    ss["flexibility"] = 0.3
    ss["use_forecast"] = False
    load_profile(next(iter(PROFILES)))
    ss["initialised"] = True

@st.cache_resource
def get_items():
    return get_items_df()

@st.cache_resource(show_spinner=False)
def get_forecast():
    hist, src = load_price_history(get_items())
    fc, summ = evaluate_forecasts(hist)
    return hist, src, fc, summ

def current_mult(items) -> pd.Series:
    ss = st.session_state
    mult = pd.Series(1.0 + ss["shock_pct"] / 100.0, index=items.index)
    for k, pct in ss["custom_mult"].items():
        if k in mult.index:
            mult[k] = mult[k] * (1.0 + float(pct) / 100.0)
    if ss["use_forecast"]:
        _, _, fc, summ = get_forecast()
        mult = mult * forecast_multipliers(fc, items, summ.get("use_rf", False))
    return mult

def household() -> dict:
    ss, items = st.session_state, get_items()
    q = pd.Series(ss["baseline"], dtype=float).reindex(items.index).fillna(0.0)
    p = pd.Series(ss["pantry"], dtype=float).reindex(items.index).fillna(0.0)
    req = build_requirements(ss["members"], ss["energy_pp"], ss["protein_pp"])
    return {"items": items, "q": q, "p": p, "req": req, "budget": float(ss["budget"]),
            "eff_budget": float(ss["budget"]) * (1 - ss["budget_cut"] / 100.0),
            "mult": current_mult(items), "flex": float(ss["flexibility"])}

def current_plan():
    ss = st.session_state
    h = household()
    key = (tuple(sorted(ss["baseline"].items())), tuple(sorted(ss["pantry"].items())), ss["members"],
           ss["budget"], ss["energy_pp"], ss["protein_pp"], ss["flexibility"], ss["shock_pct"],
           ss["budget_cut"], tuple(sorted(ss["custom_mult"].items())), ss["use_forecast"])
    cache = ss.get("_plan_cache")
    if cache and cache[0] == key:
        return h, cache[1], cache[2]
    res = plan_basket(h["items"], h["q"], h["p"], h["req"], h["eff_budget"], price_mult=h["mult"], flexibility=h["flex"])
    base = repeat_baseline(h["items"], h["q"], h["p"], h["req"], h["mult"], h["eff_budget"])
    ss["_plan_cache"] = (key, res, base)
    return h, res, base

def go_to(page_id: str):
    st.session_state["_goto"] = page_id
    st.rerun()

def render_sidebar() -> str:
    ss = st.session_state
    if "_goto" in ss:
        ss["nav_radio"] = ss["_goto"]
        del ss["_goto"]
    with st.sidebar:
        st.markdown(f'<div class="sb-brand-box">{LEAF_SVG}<div><div class="sb-brand-title">Savi<span>Basket</span> AI</div>'
                    '<div class="sb-brand-sub">Eat Well · Live Well</div></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="sb-lang-label">🌐 Language / භාෂාව</div>', unsafe_allow_html=True)
        lang = st.selectbox("Language", ["Sinhala", "English"], index=0 if ss["language"] == "Sinhala" else 1,
                            key="lang_select", label_visibility="collapsed")
        ss["language"] = lang
        st.markdown('<div class="sb-menu-heading">🧭 NAVIGATION MENU</div>', unsafe_allow_html=True)
        labels = {p[0]: (p[2] if lang == "Sinhala" else p[1]) for p in PAGES}
        page = st.radio("MENU", [p[0] for p in PAGES], format_func=lambda x: labels[x],
                        key="nav_radio", label_visibility="collapsed")
        h, res, _ = current_plan()
        n_buy = int((res.qty > 0).sum())
        st.markdown("---")
        st.markdown(f'<div class="sb-live-card"><div class="sb-live-kicker">{tr("🛒 LIVE BASKET", "🛒 සජීවී ලැයිස්තුව")}</div>'
                    f'<div class="sb-live-val">{n_buy} {tr("items to buy", "මිලදී ගන්න ආහාර")} · {lkr(res.cost)}</div></div>',
                    unsafe_allow_html=True)
    return page

def _chars(word: str) -> str:
    return "".join(f'<span class="sb-char">{c}</span>' for c in word)

def header():
    st.markdown(f'<div class="header-showcase"><div class="brand-row">{LEAF_SVG}<div class="brand">'
                f'<span class="brand-savi-group">{_chars("Savi")}</span><span class="brand-basket-group">{_chars("Basket")}</span>'
                '</div></div><div class="tagline">EXPLAINABLE • NUTRITION-PRESERVING • HOUSEHOLD FOOD BASKET PLANNER</div></div>',
                unsafe_allow_html=True)

def stat_card(label, value, sub="", color="#14532d") -> str:
    return (f'<div class="stat-card"><div class="stat-label">{label}</div>'
            f'<div class="stat-val" style="color:{color};">{value}</div><div class="stat-sub">{sub}</div></div>')

def show_cards(cards):
    for col, c in zip(st.columns(len(cards)), cards):
        with col:
            st.markdown(stat_card(*c), unsafe_allow_html=True)

def make_svg_fallback(label="Food", emoji="🍲"):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400" viewBox="0 0 600 400">
    <defs><linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#0b2e1f"/><stop offset="50%" stop-color="#14532d"/><stop offset="100%" stop-color="#78350f"/>
    </linearGradient></defs>
    <rect width="600" height="400" fill="url(#bg)"/>
    <circle cx="300" cy="155" r="85" fill="rgba(255,255,255,0.10)" stroke="#fde047" stroke-width="3"/>
    <text x="300" y="190" font-size="92" text-anchor="middle">{emoji}</text>
    <text x="300" y="290" font-size="32" font-weight="900" fill="#fef08a" text-anchor="middle" font-family="Noto Sans Sinhala, Arial, sans-serif">{str(label)[:28]}</text>
    </svg>"""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def price_display(items, iid, mult=1.0) -> str:
    row = items.loc[iid]
    unit = row.get("unit", "kg")
    price = float(row["price"]) * float(mult)
    if unit == "pcs":
        return f"LKR {price:,.0f}/pcs"
    return f"LKR {price:,.0f}/kg"


def unit_label(items, iid) -> str:
    return items.loc[iid].get("unit", "kg")


def photo_frame(url, alt="", height=190, **kwargs) -> str:
    src = str(url) if url else ""
    if src.startswith("images/") and os.path.exists(src):
        try:
            raw = open(src, "rb").read()
            src = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
        except Exception:
            pass
    elif src and not src.startswith("data:") and not src.startswith("http") and os.path.exists(src):
        try:
            raw = open(src, "rb").read()
            src = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
        except Exception:
            pass
    safe_alt = str(alt).replace('"', "")
    return (
        f'<div class="sb-3d-photo-frame" style="height:{height}px;">'
        f'<img src="{src}" alt="{safe_alt}">'
        f'</div>'
    )


def status_badge(status: str) -> str:
    m = {"optimal": ("pill-ok", tr("All constraints met", "සියලු සීමා සපුරා ඇත")),
         "relaxed": ("pill-warn", tr("Shortfall flagged", "හිඟයක් හඳුනාගෙන ඇත")),
         "infeasible": ("pill-bad", tr("Infeasible", "කළ නොහැක"))}
    cls, txt = m.get(status, ("pill-bad", status))
    return f'<span class="{cls}">{txt}</span>'

def disclaimer():
    st.markdown("---")
    st.caption(tr("SaviBasket AI is a decision-support prototype. It is not a substitute for professional medical or clinical nutrition advice. Prices and nutrient values are sample data.",
                  "SaviBasket AI යනු තීරණ ගැනීමට සහාය වන මූලාකෘතියකි. එය වෘත්තීය වෛද්‍ය හෝ සායනික පෝෂණ උපදෙස් වෙනුවට නොවේ. මිල සහ පෝෂක අගයන් නියැදි දත්ත වේ."))
def price_display(items, iid, mult=1.0) -> str:
    """Show price with correct unit (LKR/kg or LKR/pcs)."""
    row = items.loc[iid]
    unit = row.get("unit", "kg")
    price = float(row["price"]) * float(mult)
    if unit == "pcs":
        return f"LKR {price:,.0f}/pcs"
    return f"LKR {price:,.0f}/kg"


def unit_label(items, iid) -> str:
    """Return 'kg' or 'pcs' for an item."""
    return items.loc[iid].get("unit", "kg")
def price_display(items, iid, mult=1.0) -> str:
    """Show price with correct unit (LKR/kg or LKR/pcs)."""
    row = items.loc[iid]
    unit = row.get("unit", "kg")
    price = float(row["price"]) * float(mult)
    if unit == "pcs":
        return f"LKR {price:,.0f}/pcs"
    return f"LKR {price:,.0f}/kg"


def unit_label(items, iid) -> str:
    """Return 'kg' or 'pcs' for an item."""
    return items.loc[iid].get("unit", "kg")

SB_PHOTO_OVERRIDE_CSS = """
<style>
.sb-3d-photo-frame, .sb-3d-photo-frame * { background: transparent !important; border: none !important; outline: none !important; }
.sb-3d-photo-frame { border-radius: 21px !important; overflow: hidden !important; box-shadow: 0 12px 28px rgba(0,0,0,0.28) !important; padding: 0 !important; }
.sb-3d-photo-frame img { width: 100% !important; height: 100% !important; object-fit: cover !important; border-radius: 21px !important; filter: none !important; }
</style>
"""