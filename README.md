# AutoRadar

Aplicație Python + Streamlit pentru filtrarea și clasarea anunțurilor auto. Rezultatele arată prețul, anul, kilometrajul, sursa și un link spre anunțul original.

## Pornire locală

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

Fără variabile Supabase, aplicația pornește cu câteva anunțuri demonstrative. Acestea nu sunt oferte live.

## Conectarea Supabase

1. Creează un proiect Supabase.
2. Deschide SQL Editor și rulează `supabase/schema.sql`.
3. Copiază Project URL și cheia `anon` în `.env` (`SUPABASE_URL`, `SUPABASE_KEY`).
4. Adaugă anunțuri în tabelul `car_listings` pentru a le vedea în aplicație.

Nu pune cheia `service_role` în `.env`-ul folosit de aplicația Streamlit sau într-un repository. Schema permite citirea anunțurilor active; importul se face separat, într-un job/backend securizat.

## Despre colectarea anunțurilor

Interfața și baza de date sunt pregătite pentru mai multe surse. Aplicația nu face scraping automat: disponibilitatea API-urilor și permisiunile diferă de la o platformă la alta. Integrarea fiecărei surse trebuie făcută cu API/feed autorizat și trebuie să salveze câmpurile standardizate în `car_listings`.
