# nutrition_data.py  --  SaviBasket AI | Part 1/7
"""Curated Sri Lankan food knowledge table (30 core items) + sample household profiles.

Nutrient values are APPROXIMATE per 100 g edible portion (typical food-composition values).
Prices are SAMPLE prices in LKR per kg. Before the final demo, replace them with the latest
verified HARTI bulletin / World Bank values and update PRICE_SOURCE and PRICE_DATE.
"""
import pandas as pd

try:
    from catalog_old import NEW_PHOTO_LINKS
except Exception:
    NEW_PHOTO_LINKS = {}

PRICE_SOURCE = "Sample prices - replace with verified HARTI weekly bulletin values"
PRICE_DATE = "2026-12 (sample)"
PLACEHOLDER_PHOTO = "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600"

GROUP_LABELS = {
    "cereal": ("Cereals & Roots", "ධාන්‍ය සහ අල"),
    "protein": ("Protein Foods (pulses, fish, egg, meat)", "ප්‍රෝටීන් ආහාර"),
    "dairy": ("Dairy", "කිරි නිෂ්පාදන"),
    "veg": ("Vegetables & Greens", "එළවළු සහ මැල්ලුම්"),
    "fruit": ("Fruits", "පලතුරු"),
    "fat": ("Coconut", "පොල්"),
}

# kg per person per MONTH (demo values inspired by food-based dietary guidelines)
GROUP_MIN_PP = {"cereal": 6.0, "protein": 2.0, "dairy": 1.0, "veg": 4.0, "fruit": 1.5}
GROUP_MAX_PP = {"cereal": 12.0, "protein": 8.0, "dairy": 8.0, "veg": 14.0, "fruit": 8.0, "fat": 2.0}

# Energy / protein floors cover only the 30 modelled core items (sugar, oil, bread, tea etc. are outside the MVP)
DEFAULT_ENERGY_PP_DAY = 1500
DEFAULT_PROTEIN_PP_DAY = 40

# id, English, Sinhala, group, culinary role, kcal/100g, protein g/100g, LKR/kg, max kg per person per month, tags, photo key
ITEMS_RAW = [
    ("white_rice", "White raw rice", "සුදු කැකුළු සහල්", "cereal", "staple", 350, 7.0, 230, 9.0, "rice,staple,main", "white raw rice"),
    ("red_rice", "Red raw rice", "රතු කැකුළු සහල්", "cereal", "staple", 345, 7.5, 240, 9.0, "rice,staple,main", "red raw rice"),
    ("kurakkan", "Finger millet (Kurakkan)", "කුරක්කන්", "cereal", "staple", 328, 7.3, 380, 3.0, "staple,roti,porridge", "finger millet"),
    ("wheat", "Wheat flour", "තිරිඟු පිටි", "cereal", "staple", 364, 10.0, 260, 3.0, "staple,roti,bread", "thiringu"),
    ("sweet_potato", "Sweet potato (Batala)", "බතල", "cereal", "staple", 86, 1.6, 220, 3.0, "staple,boiled,breakfast", "sweet potato"),
    ("cassava", "Cassava (Manioc)", "මඤ්ඤොක්කා", "cereal", "staple", 160, 1.4, 200, 3.0, "staple,boiled,breakfast", "cassava"),
    ("dhal", "Red dhal (Mysore parippu)", "පරිප්පු", "protein", "curry_protein", 343, 24.0, 340, 3.0, "curry,dhal,pulse,main", "mysore parippu"),
    ("mung", "Green gram (Mung)", "මුං ඇට", "protein", "curry_protein", 347, 24.0, 520, 1.5, "curry,pulse,main", "mung eta"),
    ("chickpea", "Chickpea (Kadala)", "කඩල", "protein", "curry_protein", 364, 19.0, 480, 1.5, "curry,pulse,sambol", "kadala"),
    ("cowpea", "Cowpea", "කව්පි", "protein", "curry_protein", 336, 24.0, 460, 1.5, "curry,pulse", "cowpea"),
    ("soya", "Soya meat", "සෝයා මීට්", "protein", "curry_protein", 345, 52.0, 1100, 1.0, "curry,meat-like,main", "soy meat"),
    ("eggs", "Eggs", "බිත්තර", "protein", "curry_protein", 143, 12.6, 1090, 3.5, "curry,fry,breakfast,main", "whole chicken egg"),
    ("salaya", "Sardines (Salaya)", "සාලයා", "protein", "curry_protein", 150, 20.0, 550, 3.0, "curry,fish,fry,main", "sardines"),
    ("balaya", "Skipjack tuna (Balaya)", "බලයා", "protein", "curry_protein", 110, 24.0, 980, 3.0, "curry,fish,fry,main", "skipjack tuna"),
    ("chicken", "Chicken", "කුකුළු මස්", "protein", "curry_protein", 165, 27.0, 1200, 3.0, "curry,meat,fry,main", "chicken breast"),
    ("sprats", "Dried sprats (Haal massa)", "හාල්මැස්සන් (වියළි)", "protein", "curry_protein", 300, 58.0, 2400, 0.6, "curry,fish,sambol,fry", "sprats"),
    ("milk", "Fresh milk", "නැවුම් කිරි", "dairy", "dairy", 61, 3.2, 450, 6.0, "tea,drink,breakfast", "fresh milk"),
    ("milk_powder", "Milk powder", "කිරිපිටි", "dairy", "dairy", 496, 26.0, 1150, 1.5, "tea,drink,breakfast", "milk powder"),
    ("yogurt", "Yogurt", "යෝගට්", "dairy", "dairy", 61, 3.5, 700, 3.0, "breakfast,dessert,drink", "yogurt"),
    ("carrot", "Carrot", "කැරට්", "veg", "veg_curry", 41, 0.9, 180, 3.0, "curry,salad,stew", "carrot"),
    ("cabbage", "Cabbage", "ගෝවා", "veg", "veg_curry", 25, 1.3, 200, 3.0, "curry,salad,stir-fry", "cabbage"),
    ("pumpkin", "Pumpkin", "වට්ටක්කා", "veg", "veg_curry", 26, 1.0, 160, 3.0, "curry,stew", "butternut squash"),
    ("beetroot", "Beetroot", "බීට්රූට්", "veg", "veg_curry", 43, 1.6, 250, 2.0, "curry,salad", "beetroot"),
    ("okra", "Okra (Bandakka)", "බණ්ඩක්කා", "veg", "veg_curry", 33, 1.9, 160, 2.0, "curry,fry,stir-fry", ""),
    ("mallum", "Gotukola / Mallum greens", "ගොටුකොළ / මැල්ලුම්", "veg", "veg_curry", 30, 2.5, 300, 2.0, "mallum,salad,porridge", "gotu kola"),
    ("tomato", "Tomato", "තක්කාලි", "veg", "veg_curry", 18, 0.9, 160, 2.0, "curry,salad,sambol", ""),
    ("banana", "Banana", "කෙසෙල්", "fruit", "fruit", 89, 1.1, 120, 4.0, "fruit,snack,breakfast", ""),
    ("papaya", "Papaya", "පැපොල්", "fruit", "fruit", 43, 0.5, 160, 3.0, "fruit,snack,dessert", ""),
    ("mango", "Mango", "අඹ", "fruit", "fruit", 60, 0.8, 180, 3.0, "fruit,snack,dessert", ""),
    ("coconut", "Coconut (kernel)", "පොල්", "fat", "fat", 354, 3.3, 700, 2.0, "curry,sambol,milk-base", ""),
]


def get_items_df() -> pd.DataFrame:
    rows = []
    for iid, en, si, grp, role, kcal, prot, price, maxpp, tags, photo in ITEMS_RAW:
        rows.append({
            "id": iid, "en": en, "si": si, "group": grp, "role": role,
            "kcal_kg": kcal * 10.0, "prot_kg": prot * 10.0, "price": float(price),
            "max_pp": float(maxpp), "tags": frozenset(tags.split(",")),
            "image": NEW_PHOTO_LINKS.get(photo, PLACEHOLDER_PHOTO) if photo else PLACEHOLDER_PHOTO,
        })
    return pd.DataFrame(rows).set_index("id")


# ---- sample (synthetic) household profiles: previous-month basket in kg, pantry in kg ----
_BASE5 = {
    "white_rice": 38, "kurakkan": 2, "wheat": 5, "sweet_potato": 4, "dhal": 5, "mung": 1,
    "eggs": 6, "salaya": 4, "chicken": 4, "sprats": 0.5, "milk": 6, "milk_powder": 2, "yogurt": 2,
    "carrot": 5, "cabbage": 4, "pumpkin": 4, "beetroot": 1, "okra": 2, "mallum": 3, "tomato": 2,
    "banana": 6, "papaya": 3, "coconut": 5,
}


def _scaled(base: dict, factor: float) -> dict:
    return {k: max(0.25, round(v * factor / 0.25) * 0.25) for k, v in base.items()}


PROFILES = {
    "Fam 1 (5 members)": {
        "members": 5, "budget": 42000, "baseline": _scaled(_BASE5, 1.0),
        "pantry": {"white_rice": 6, "dhal": 1, "coconut": 2, "eggs": 1.5, "sweet_potato": 1},
    },
    "Fam 2 (3 members)": {
        "members": 3, "budget": 29000, "baseline": _scaled(_BASE5, 0.6),
        "pantry": {"white_rice": 3, "milk_powder": 0.5},
    },
    "Fam 3 (4 members, tight budget)": {
        "members": 4, "budget": 33000, "baseline": _scaled(_BASE5, 0.8),
        "pantry": {"wheat": 1, "dhal": 0.5},
    },
}
