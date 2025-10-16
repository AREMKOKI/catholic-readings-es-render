# Catholic Daily Readings API - Spanish (Render-ready)

This FastAPI project scrapes **Spanish** lectionary sources and exposes the daily Catholic Mass readings as **JSON**.
It's designed to be deployed to **Render.com** from a GitHub repository.

## Features
- Scrapes multiple Spanish Catholic sites (tries `evangeli.net` and `evangelizacion.org.mx`)
- Returns structured JSON with `date`, `source`, and `readings` (title + text)
- Simple in-memory cache to reduce load on source sites
- CORS enabled so iOS apps / web frontends can fetch directly

## Endpoints
- `GET /readings` — returns today's readings
- `GET /readings?day=YYYY-MM-DD` — returns readings for a specific date (if the source supports it)

## Deploy on Render.com
1. Create a new GitHub repository and push this project.
2. Create a new **Web Service** on Render and connect your GitHub repo.
3. Use these settings:
   - **Environment**: Python 3.x
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn server:app --host 0.0.0.0 --port $PORT`
4. Deploy. Render will provide a public HTTPS URL like `https://your-service.onrender.com`.

## Notes & Legal
- This project **scrapes** public websites. Make sure you review the target site's terms of use and copyright restrictions before deploying publicly or using the content for commercial purposes.
- If you need canonical Spanish translations tied to a specific lectionary (e.g., official liturgical translations for a country), consider obtaining permission or a licensed API from the publisher.

## Example usage (Swift)
```swift
let url = URL(string: "https://your-service.onrender.com/readings")!
```
