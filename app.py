"""Caută și compară anunțuri auto salvate în Supabase (sau date demo locale)."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote_plus

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="AutoRadar", page_icon="🚘", layout="wide")

DEMO_CARS: list[dict[str, Any]] = [
    {"id": "demo-1", "title": "Dacia Duster 1.3 TCe Prestige", "brand": "Dacia", "model": "Duster", "year": 2021, "price": 14900, "mileage": 68500, "fuel": "Benzină", "transmission": "Manuală", "color": "Gri", "location": "București", "source": "Autovit", "url": None, "demo": True, "image_url": None, "description": "Exemplu demonstrativ · cameră marșarier, istoric service"},
    {"id": "demo-2", "title": "Dacia Duster 1.5 Blue dCi Comfort", "brand": "Dacia", "model": "Duster", "year": 2020, "price": 13200, "mileage": 82000, "fuel": "Diesel", "transmission": "Manuală", "color": "Alb", "location": "Cluj-Napoca", "source": "OLX", "url": None, "demo": True, "image_url": None, "description": "Exemplu demonstrativ · un singur proprietar"},
    {"id": "demo-3", "title": "Volkswagen Golf 1.5 TSI Life", "brand": "Volkswagen", "model": "Golf", "year": 2022, "price": 17950, "mileage": 41200, "fuel": "Benzină", "transmission": "Automată", "color": "Albastru", "location": "Timișoara", "source": "Publi24", "url": None, "demo": True, "image_url": None, "description": "Exemplu demonstrativ · cutie DSG, garanție"},
    {"id": "demo-4", "title": "Toyota Corolla 1.8 Hybrid Active", "brand": "Toyota", "model": "Corolla", "year": 2021, "price": 18600, "mileage": 56300, "fuel": "Hibrid", "transmission": "Automată", "color": "Alb", "location": "Brașov", "source": "Autovit", "url": None, "demo": True, "image_url": None, "description": "Exemplu demonstrativ · consum redus, istoric verificabil"},
    {"id": "demo-5", "title": "Dacia Duster 1.3 TCe Journey", "brand": "Dacia", "model": "Duster", "year": 2022, "price": 16700, "mileage": 47500, "fuel": "Benzină", "transmission": "Automată", "color": "Verde", "location": "Iași", "source": "OLX", "url": None, "demo": True, "image_url": None, "description": "Exemplu demonstrativ · echipare Journey"},
]

SOURCE_DOMAINS = {"Autovit": "autovit.ro", "OLX": "olx.ro", "Publi24": "publi24.ro"}


def demo_search_url(car: dict[str, Any]) -> str | None:
    """Ofertele demo nu au permalink; oferă o căutare vizată pe sursa lor."""
    domain = SOURCE_DOMAINS.get(car.get("source"))
    if not domain:
        return None
    query = " ".join(str(car.get(key, "")) for key in ("brand", "model", "year"))
    return f"https://www.google.com/search?q={quote_plus(f'site:{domain} {query}')}"

@st.cache_resource
def get_supabase():
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    # Streamlit Community Cloud injects secrets through st.secrets.
    try:
        url = url or st.secrets.get("SUPABASE_URL")
        key = key or st.secrets.get("SUPABASE_KEY")
    except Exception:
        pass
    if not url or not key:
        return None
    try:
        from supabase import create_client
        return create_client(url, key)
    except Exception as exc:
        st.warning(f"Nu am putut inițializa Supabase: {exc}")
        return None


def load_cars() -> tuple[list[dict[str, Any]], str]:
    client = get_supabase()
    if client is None:
        return DEMO_CARS, "Date demonstrative · configurează Supabase pentru anunțurile tale."
    try:
        result = client.table("car_listings").select("*").eq("is_active", True).execute()
        return result.data or [], "Conectat la Supabase"
    except Exception as exc:
        return DEMO_CARS, f"Nu s-au putut încărca anunțurile din Supabase ({exc}). Se afișează date demo."


def score_car(car: dict[str, Any], prefs: dict[str, Any]) -> int:
    """Potrivire 0–100: filtrele active sunt obligatorii; restul se punctează."""
    score, total = 0.0, 0.0
    weights = {"brand": 3, "model": 4, "year": 2, "price": 4, "mileage": 2, "fuel": 1, "transmission": 1, "color": 1}
    for field, weight in weights.items():
        desired = prefs.get(field)
        if desired is None or desired == "Oricare":
            continue
        total += weight
        actual = car.get(field)
        if field in ("price", "mileage"):
            low, high = desired
            if actual is not None and low <= actual <= high:
                score += weight
            elif actual is not None:
                span = max(high - low, 1)
                distance = low - actual if actual < low else actual - high
                score += weight * max(0, 1 - distance / span)
        elif field == "year":
            low, high = desired
            if actual is not None and low <= actual <= high:
                score += weight
            elif actual is not None:
                score += weight * max(0, 1 - min(abs(actual - low), abs(actual - high)) / max(high - low, 1))
        elif actual and str(actual).casefold() == str(desired).casefold():
            score += weight
    return round(100 * score / total) if total else 100


def filter_cars(cars: list[dict[str, Any]], prefs: dict[str, Any], sources: list[str]) -> list[dict[str, Any]]:
    out = []
    for car in cars:
        if sources and car.get("source") not in sources:
            continue
        if prefs["brand"] != "Oricare" and (car.get("brand") or "").casefold() != prefs["brand"].casefold():
            continue
        if prefs["model"] and prefs["model"].casefold() not in (car.get("model") or "").casefold():
            continue
        if prefs["strict_price"] and not prefs["price"][0] <= (car.get("price") or 0) <= prefs["price"][1]:
            continue
        if prefs["strict_year"] and not prefs["year"][0] <= (car.get("year") or 0) <= prefs["year"][1]:
            continue
        if prefs["strict_mileage"] and not prefs["mileage"][0] <= (car.get("mileage") or 0) <= prefs["mileage"][1]:
            continue
        for field in ("fuel", "transmission", "color"):
            wanted = prefs[field]
            if wanted != "Oricare" and wanted.casefold() not in (car.get(field) or "").casefold():
                break
        else:
            out.append({**car, "potrivire": score_car(car, prefs)})
    return sorted(out, key=lambda item: (-item["potrivire"], item.get("price") or float("inf")))


st.markdown("""
<style>
  :root {
    color-scheme: dark;
    --page: #0b1018;
    --panel: #121b27;
    --panel-raised: #172333;
    --border: #29384a;
    --text: #f4f7fb;
    --muted: #b2c0d1;
    --accent: #42e2c2;
    --accent-strong: #14b899;
  }
  html, body, [data-testid="stAppViewContainer"] {
    background: var(--page) !important;
    color: var(--text) !important;
    color-scheme: dark;
  }
  [data-testid="stHeader"] { background: rgba(11,16,24,.88) !important; }
  [data-testid="stMain"] { background: radial-gradient(ellipse at 78% 0%, #14302e 0%, transparent 32%), var(--page) !important; }
  .block-container { max-width: 1280px; padding: 2rem 2rem 4rem; }
  h1, h2, h3, h4, p, li, label, [data-testid="stMarkdownContainer"] { color: var(--text); }
  h1 { font-size: clamp(2.2rem, 5vw, 3.55rem) !important; font-weight: 760 !important; letter-spacing: -.055em !important; line-height: 1.08 !important; }
  h2 { font-size: 1.55rem !important; font-weight: 700 !important; letter-spacing: -.025em !important; }
  h3 { font-size: 1.15rem !important; font-weight: 680 !important; }
  [data-testid="stCaptionContainer"], small { color: var(--muted) !important; }
  .hero { padding: 1.7rem 0 1.25rem; }
  .eyebrow { display:inline-flex; align-items:center; gap:.55rem; color:var(--accent); font-size:.76rem; letter-spacing:.17em; font-weight:800; text-transform:uppercase; margin-bottom:.7rem; }
  .eyebrow:before { content:''; width:8px; height:8px; border-radius:99px; background:var(--accent); box-shadow:0 0 16px var(--accent); }
  .hero-copy { color:var(--muted) !important; font-size:1.05rem; max-width:680px; line-height:1.7; margin-top:.8rem; }
  [data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(145deg, rgba(22,34,49,.96), rgba(15,24,36,.96)) !important;
    border: 1px solid var(--border) !important; border-radius:18px !important;
  }
  [data-testid="stForm"] { padding:1.1rem 1.2rem .85rem; box-shadow:0 18px 55px rgba(0,0,0,.22); }
  [data-testid="stVerticalBlockBorderWrapper"] { padding:.8rem 1rem; margin:.75rem 0; box-shadow:0 12px 34px rgba(0,0,0,.16); transition:transform .18s ease,border-color .18s ease; }
  [data-testid="stVerticalBlockBorderWrapper"]:hover { border-color:#456176 !important; transform:translateY(-2px); }
  [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label, label, .stCheckbox p { color:#e5edf7 !important; font-weight:600 !important; }
  [data-baseweb="input"], [data-baseweb="select"] > div, [data-testid="stTextInput"] input {
    background:#0d1520 !important; color:#f7f9fc !important; border-color:#34465a !important; border-radius:10px !important;
  }
  [data-baseweb="select"] *, [data-baseweb="popover"] *, [role="listbox"] *, [role="option"] { color:#f4f7fb !important; background-color:#121b27; }
  input::placeholder, textarea::placeholder { color:#94a6ba !important; opacity:1 !important; }
  [data-testid="stSlider"] [data-baseweb="slider"] { color:var(--accent) !important; }
  [data-testid="stCheckbox"] svg { color:var(--accent) !important; }
  [data-testid="stFormSubmitButton"] button, [data-testid="stLinkButton"] a, .stButton > button {
    border:0 !important; border-radius:10px !important; font-weight:750 !important;
    background:linear-gradient(110deg,var(--accent),#78f0d6) !important; color:#071510 !important;
    box-shadow:0 8px 24px rgba(20,184,153,.18); transition:filter .15s ease,transform .15s ease;
  }
  [data-testid="stFormSubmitButton"] button:hover, [data-testid="stLinkButton"] a:hover, .stButton > button:hover { filter:brightness(1.08); transform:translateY(-1px); color:#071510 !important; }
  [data-testid="stMetric"] { background:#0d1520 !important; padding:15px 17px !important; border:1px solid var(--border) !important; border-radius:14px !important; }
  [data-testid="stMetricLabel"] *, [data-testid="stMetricDelta"] * { color:var(--muted) !important; }
  [data-testid="stMetricValue"] { color:var(--accent) !important; font-weight:760 !important; }
  [data-testid="stAlert"] { background:#14202d !important; border:1px solid #34465a !important; color:var(--text) !important; border-radius:12px; }
  hr { border-color:var(--border) !important; }
  [data-testid="stExpander"] { background:#111a26 !important; border:1px solid var(--border) !important; border-radius:14px !important; }
  [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p { color:#eaf1fa !important; }
  a { color:var(--accent) !important; }
  @media (max-width:700px) { .block-container { padding:1rem 1rem 3rem; } [data-testid="stForm"] { padding:.7rem; } }
</style>
<section class="hero">
  <div class="eyebrow">Căutare auto, într-un singur loc</div>
  <h1>Găsește mașina potrivită.</h1>
  <p class="hero-copy">Compară anunțurile după criteriile tale și deschide oferta direct pe site-ul sursă.</p>
</section>
""", unsafe_allow_html=True)

cars, connection_status = load_cars()
st.caption(f"● {connection_status}")
st.subheader("Preferințele tale")
brands = ["Oricare"] + sorted({str(c["brand"]) for c in cars if c.get("brand")})
sources_available = sorted({str(c["source"]) for c in cars if c.get("source")})

with st.form("search_form"):
    a, b, c = st.columns(3)
    with a:
        brand = st.selectbox("Marcă", brands)
        model = st.text_input("Model", placeholder="ex. Duster")
        price = st.slider("Buget (EUR)", 0, 100000, (5000, 25000), step=500)
        strict_price = st.checkbox("Respectă strict bugetul", value=True)
    with b:
        year = st.slider("An fabricație", 2000, 2026, (2018, 2024))
        strict_year = st.checkbox("Respectă strict anul", value=False)
        mileage = st.slider("Kilometraj (km)", 0, 300000, (0, 150000), step=5000)
        strict_mileage = st.checkbox("Respectă strict kilometrajul", value=False)
    with c:
        fuel = st.selectbox("Combustibil", ["Oricare", "Benzină", "Diesel", "Hibrid", "Electric", "GPL"])
        transmission = st.selectbox("Cutie de viteze", ["Oricare", "Manuală", "Automată"])
        color = st.selectbox("Culoare", ["Oricare", "Alb", "Negru", "Gri", "Albastru", "Roșu", "Verde"])
        sources = st.multiselect("Surse", sources_available, default=sources_available)
    submitted = st.form_submit_button("Caută cele mai bune opțiuni", type="primary", use_container_width=True)

prefs = {"brand": brand, "model": model.strip(), "price": price, "year": year, "mileage": mileage,
         "fuel": fuel, "transmission": transmission, "color": color,
         "strict_price": strict_price, "strict_year": strict_year, "strict_mileage": strict_mileage}
results = filter_cars(cars, prefs, sources)
st.divider()
st.subheader("Rezultate")
m1, m2 = st.columns(2)
m1.metric("Anunțuri potrivite", len(results))
m2.metric("Surse", len({r.get("source") for r in results}))
if not results:
    st.info("Nu am găsit anunțuri pentru filtrele selectate. Încearcă să lărgești bugetul sau intervalul de ani.")
else:
    st.caption("Sortate după potrivirea cu preferințele tale, apoi după preț. Scorul este orientativ.")
    for car in results:
        with st.container(border=True):
            left, right = st.columns([5, 1])
            with left:
                st.markdown(f"### {car.get('title') or (car.get('brand','') + ' ' + car.get('model',''))}")
                facts = [f"{car.get('year', '—')}", f"{car.get('price', 0):,} €".replace(",", "."), f"{car.get('mileage', 0):,} km".replace(",", "."), car.get("fuel") or "—", car.get("transmission") or "—", car.get("color") or "—"]
                st.write(" · ".join(facts))
                st.caption(f"📍 {car.get('location') or 'Locație nespecificată'}  ·  Publicat pe **{car.get('source') or 'Sursă necunoscută'}**")
                if car.get("description"):
                    st.write(car["description"])
            with right:
                st.metric("Potrivire", f"{car['potrivire']}%")
                if car.get("demo"):
                    search_url = demo_search_url(car)
                    if search_url:
                        st.link_button("Caută pe " + str(car.get("source")) + " ↗", search_url, use_container_width=True)
                    st.caption("Exemplu demo · butonul caută oferte similare, nu deschide anunțul exact.")
                elif car.get("url"):
                    st.link_button("Vezi anunțul ↗", car["url"], use_container_width=True)
                else:
                    st.caption("Lipsește linkul direct către anunț")

with st.expander("Despre date și surse"):
    st.write("Fără configurarea Supabase, vezi oferte demonstrative. Butonul lor caută modele similare pe platforma indicată, nu duce la o ofertă exactă. Pentru link direct la un anunț, tabelul `car_listings` trebuie să conțină URL-ul individual în coloana `url`. Aplicația nu colectează automat anunțuri; importul se configurează separat prin API sau feed permis de platformă.")
