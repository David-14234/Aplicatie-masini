"""Caută și compară anunțuri auto salvate în Supabase (sau date demo locale)."""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="AutoRadar", page_icon="🚘", layout="wide")

DEMO_CARS: list[dict[str, Any]] = [
    {"id": "demo-1", "title": "Dacia Duster 1.3 TCe Prestige", "brand": "Dacia", "model": "Duster", "year": 2021, "price": 14900, "mileage": 68500, "fuel": "Benzină", "transmission": "Manuală", "color": "Gri", "location": "București", "source": "Autovit", "url": "https://www.autovit.ro/", "image_url": None, "description": "Exemplu demonstrativ · cameră marșarier, istoric service"},
    {"id": "demo-2", "title": "Dacia Duster 1.5 Blue dCi Comfort", "brand": "Dacia", "model": "Duster", "year": 2020, "price": 13200, "mileage": 82000, "fuel": "Diesel", "transmission": "Manuală", "color": "Alb", "location": "Cluj-Napoca", "source": "OLX", "url": "https://www.olx.ro/auto-masini-moto-ambarcatiuni/autoturisme/", "image_url": None, "description": "Exemplu demonstrativ · un singur proprietar"},
    {"id": "demo-3", "title": "Volkswagen Golf 1.5 TSI Life", "brand": "Volkswagen", "model": "Golf", "year": 2022, "price": 17950, "mileage": 41200, "fuel": "Benzină", "transmission": "Automată", "color": "Albastru", "location": "Timișoara", "source": "Publi24", "url": "https://www.publi24.ro/anunturi/auto-moto/masini-second-hand/", "image_url": None, "description": "Exemplu demonstrativ · cutie DSG, garanție"},
    {"id": "demo-4", "title": "Toyota Corolla 1.8 Hybrid Active", "brand": "Toyota", "model": "Corolla", "year": 2021, "price": 18600, "mileage": 56300, "fuel": "Hibrid", "transmission": "Automată", "color": "Alb", "location": "Brașov", "source": "Autovit", "url": "https://www.autovit.ro/", "image_url": None, "description": "Exemplu demonstrativ · consum redus, istoric verificabil"},
    {"id": "demo-5", "title": "Dacia Duster 1.3 TCe Journey", "brand": "Dacia", "model": "Duster", "year": 2022, "price": 16700, "mileage": 47500, "fuel": "Benzină", "transmission": "Automată", "color": "Verde", "location": "Iași", "source": "OLX", "url": "https://www.olx.ro/auto-masini-moto-ambarcatiuni/autoturisme/", "image_url": None, "description": "Exemplu demonstrativ · echipare Journey"},
]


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


st.markdown("<div class='eyebrow'>CĂUTARE AUTO, ÎNTR-UN SINGUR LOC</div>", unsafe_allow_html=True)
st.title("Găsește mașina potrivită.")
st.caption("Compară anunțurile după criteriile tale și deschide oferta direct pe site-ul sursă.")
st.markdown("""<style>
    .stApp {background: #f5f6f8; color: #18202c}
    .block-container {max-width: 1200px; padding-top: 2.5rem}
    .eyebrow {font-size:.72rem; letter-spacing:.15em; font-weight:700; color:#63738a}
    div[data-testid="stMetric"] {background:#fff; padding:16px 18px; border:1px solid #e5e9ef; border-radius:12px}
    div[data-testid="stVerticalBlockBorderWrapper"] {background:#fff; border-radius:14px; border-color:#e5e9ef}
</style>""", unsafe_allow_html=True)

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
                if car.get("url"):
                    st.link_button("Vezi anunțul ↗", car["url"], use_container_width=True)

with st.expander("Despre date și surse"):
    st.write("Această versiune caută în anunțurile disponibile în tabelul Supabase `car_listings`. Nu colectează automat anunțuri de pe site-uri; importul trebuie făcut prin API-uri sau feed-uri permise de fiecare platformă. Fără configurarea Supabase, aplicația afișează date demonstrative marcate ca atare.")
