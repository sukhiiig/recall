# Recall

An early prototype of a personal knowledge retrieval engine. Stores individual notes in SQLite, ranks relevant notes using TF-IDF and cosine similarity, and preserves original source metadata. The application returns original notes rather than generating answers.

## Quick start

```sh
python -m pip install -r requirements.txt
python seed.py
python -m pytest -q
python evaluate.py
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000. Interactive API docs: http://127.0.0.1:8000/docs.

## Architecture

Browser → FastAPI → SQLite data access layer + retrieval engine → ranked notes and provenance.

- `database.py`: initialization, parameterized inserts, persistent records.
- `retrieval.py`: keyword baseline, TF-IDF vectors, cosine similarity and top-k retrieval.
- `app.py`: validated REST endpoints; `static/memory.html`: plain JavaScript memory UI.
- `seed.py`: repeatable example-data loading; `evaluate.py`: synthetic retrieval smoke test.

## API

- `GET /api/memories` lists records.
- `POST /api/memories` accepts `content` and `source`.
- `GET /api/search?q=SQLite&k=3` returns positive-scoring records with source and similarity.

## Evaluation and limitations

Run `python evaluate.py` to compare keyword overlap and TF-IDF on 16 fixed synthetic queries over 12 sample notes. Hit@3 measures whether the expected record appears in the first three results; MRR@3 rewards higher ranks. This is a small authored smoke test, not a held-out real-world benchmark. TF-IDF is lexical retrieval, not semantic embeddings, and the index is rebuilt per query. Source metadata is supplied by the user, not independently verified. Similarity is not confidence. No authentication, LLM generation, multi-user isolation, or compression is implemented.

For a public demonstration, set `RECALL_DEMO_MODE=1` before startup. The server uses a temporary, separate synthetic database and disables memory writes and imports. Never host the private writable instance. Do not expose a personal database or the default writable local app to the internet. SQLite persistence across cloud restarts depends on hosting storage configuration. Hosting start command: `python -m uvicorn app:app --host 0.0.0.0 --port $PORT` (POSIX shell).

## Next steps

Evaluate on a larger independent corpus, compare semantic and lexical retrieval, and investigate memory deduplication, updates and compression.

## Recall Places

Open `/places` to explore a fictional restaurant dataset in San Francisco and Berkeley. The application ranks unseen candidates using rating-weighted Jaccard similarity over cuisine and taste tags. Ratings above 5 contribute positive evidence; ratings below 5 contribute negative evidence. Each result displays supporting prior visits and tags, and filters by city and supplied dietary labels. The score is a heuristic, not a calibrated predicted rating. Log a visit to update the ranking; data is saved in browser local storage, not the SQLite memory table until you explicitly use Remember.

The sample JSON format is available from the Places screen. It accepts manually prepared history and candidate lists, not native Beli exports; live Beli sync, location detection, real restaurant discovery and menu verification are not implemented. Candidate records must include coordinates and cuisine/taste tags. Imported records are sent to the application server for ranking; do not import private data on a publicly hosted demo. Leaflet and OpenStreetMap tiles require an internet connection. Dietary tags are not verified and must not be used as allergy assurances. Fictional demo data is not suitable for choosing a real restaurant.

`POST /api/places/recommend` accepts city, history, candidates, and an optional dietary filter; `GET /api/places/demo` returns the sample dataset. This prototype reuses the application's web/API foundation and provenance concept, not the TF-IDF retrieval algorithm or SQLite memory table.

## Dashboard and markets

The home page is a 12-hour local clock with seconds. The timer icon and menu open a 25/5/15-minute Pomodoro timer. The timer stores its deadline in browser local storage, so a page reload or navigation does not reset it. Completion is shown on the page; no background notifications are sent.

- `/memory`: add, browse and search notes.
- `/places`: restaurant map and recommendation prototype.
- `/markets`: TradingView public chart and stock heatmap, a personal market journal and a shortcut to a saved TradingView chart URL.

Market observations are manually written by the user and saved through the existing memory API. They can also be searched from Memory. Recall does not extract, archive or train on TradingView market data. The embedded public widgets require internet access and their data may be delayed. Paid TradingView account data, indicators, saved heatmaps and layouts are not synchronized. The shortcut opens the original TradingView site; no account credentials are collected. Pinterest and Beli account connections are not implemented.

## Reading the code

Start with `database.py` (where notes live), then `retrieval.py` (how notes are ranked), then `app.py` (how browser requests reach Python). The HTML pages are in `static/`. `index.html` contains the clock and timer; `markets.html` shows how an existing API can be reused instead of creating another database. Use descriptive variable names, short functions, and comments that explain why an operation is needed.

## Nearby places

Open Places and click the map, enter coordinates, or search an address. Choose a radius to see nearby favorites (8/10 or higher), saved candidates (`saved: true` in the imported JSON), and new matches drawn from the candidate dataset. Distances are straight-line miles, not driving or walking distance. The taste ranking uses all prior ratings across cities. No live restaurant discovery or Beli account sync is implemented.

For address search, set a Geoapify geocoding API key in your local PowerShell before starting the server:

```powershell
$env:GEOAPIFY_API_KEY = "your-key"
python -m uvicorn app:app --reload
```

Without a key, clicking the map and entering coordinates still work. Address lookup sends the address to Geoapify. Address search is disabled in public demo mode. The fonts use Google Fonts with local system fallbacks.

## Connections

Open `/connections`. Import an extracted ChatGPT conversation JSON array (selected branch, user/assistant text) or Claude conversation JSON array (`chat_messages`). Imports are local, split long messages into 4,000-character chunks and deduplicate identical message chunks using SHA-256 fingerprints. Source labels contain provider, conversation title, role, original date when available and chunk number. The database creation timestamp is the import time. Imports do not preserve attachments, branches not selected, tool calls or all metadata; edited messages can produce additional records. Export schemas can change. Tested with synthetic fixtures, not live account exports. Gemini import and automatic sync are not implemented. The Connections page shows only whether environment keys exist; it does not validate them or call AI models. Keep `.env`, exports and private database files out of Git. Only use the writable app on localhost; public demos need a separate synthetic database and `RECALL_DEMO_MODE=1`.

Places cards now have a Remember button that explicitly saves a restaurant to the same memory database as notes and market observations. This does not automatically sync the entire Places list.

The homepage menu includes Connections, and its search box opens Memory with a query. Memory supports filtering by source and shows record counts. Markets defaults to SPY on one-minute candles. Copy `.env.example` to `.env` only if you do not already have a `.env`, then fill in your keys. The backend loads `.env` at startup; restart after edits.
