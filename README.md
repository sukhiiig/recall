
# recall.

A personal project exploring how information from different apps can be stored, searched and reused in one place.

I started Recall because a lot of the information I use is spread across different platforms. I want to make it easier to find and actually use that information again.

## Current features

- Memory storage using SQLite
- Keyword and TF-IDF search with source tracking
- ChatGPT and Claude conversation imports
- Duplicate detection using SHA-256
- Restaurant recommendations based on ratings, preferences and location
- Market journal and TradingView widgets
- Clock and Pomodoro timer

## Setup

```bash
pip install -r requirements.txt
python seed.py
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000

Optional API keys can be configured locally in `.env` using `.env.example`.

## Testing

```bash
python -m pytest -q
python evaluate.py
```

Currently includes 22 automated tests and a small synthetic evaluation comparing keyword and TF-IDF retrieval using Hit@3 and MRR@3.

## Next steps

- Semantic search
- Memory compression and storage efficiency
- Better retrieval evaluation
- Cross-platform account integrations
- Personalized memory ranking

## Notes

Recall is still in development. Conversation history is imported manually, restaurant recommendations use sample or imported data, and live account synchronization is not implemented yet.

Keep personal data and API keys local. The writable app is intended for localhost only. For public demonstrations, use `RECALL_DEMO_MODE=1` with synthetic data.
