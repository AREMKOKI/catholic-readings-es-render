from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
from bs4 import BeautifulSoup
from datetime import datetime
import asyncio
import re

app = FastAPI(
    title="Catholic Daily Readings API - Spanish",
    description="Provides daily Catholic Mass readings in Spanish (scraped from Spanish lectionary sources).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory cache to reduce requests to source sites (TTL in seconds)
CACHE = {}
CACHE_TTL = 60 * 60  # 1 hour

async def fetch_text(url: str):
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.text

def cache_get(key):
    entry = CACHE.get(key)
    if not entry:
        return None
    ts, value = entry
    if (datetime.utcnow().timestamp() - ts) > CACHE_TTL:
        del CACHE[key]
        return None
    return value

def cache_set(key, value):
    CACHE[key] = (datetime.utcnow().timestamp(), value)

async def scrape_evangeli(date_str: str = None):
    """Scrapes evangeli.net (Evangelio y lecturas).
       If date_str is provided it attempts to use query params; otherwise scrapes today's page.
       Returns dict with date and readings list.
    """
    base = "https://evangeli.net/evangelio"
    url = base if not date_str else f"{base}/{date_str.replace('-', '/')}/"
    html = await fetch_text(url)
    soup = BeautifulSoup(html, "html.parser")

    # The site structure contains headings like '1ª Lectura', 'Salmo', 'Evangelio' - find by h2/h3 or strong tags
    readings = []
    # Look for common headings and grab next paragraphs
    candidates = soup.find_all(lambda tag: tag.name in ["h2", "h3", "strong"] and tag.get_text(strip=True))
    for c in candidates:
        title = c.get_text(strip=True)
        if re.search(r'Lectura|Salmo|Evangelio|1ª|2ª|Evangelio', title, re.IGNORECASE):
            # The actual text may be in following sibling <p> tags
            texts = []
            node = c.find_next_sibling()
            depth = 0
            while node and depth < 6:
                if node.name == 'p':
                    t = node.get_text(" ", strip=True)
                    if t:
                        texts.append(t)
                node = node.find_next_sibling()
                depth += 1
            if texts:
                readings.append({"title": title, "text": "\n\n".join(texts)})

    # Fallback: look for elements with class names commonly used for content
    if not readings:
        content = soup.find(class_=re.compile(r'(lecturas|evangelio|contenido|texto)', re.IGNORECASE))
        if content:
            paragraphs = content.find_all('p')
            for p in paragraphs:
                txt = p.get_text(" ", strip=True)
                if txt:
                    readings.append({"title": "Lectura", "text": txt})

    return {"source": "evangeli.net", "date": date_str or datetime.utcnow().strftime('%Y-%m-%d'), "readings": readings}

async def scrape_evangelizacion_mx(date_str: str = None):
    """Scrapes evangelizacion.org.mx 'Lecturas de hoy' pages."""
    base = "https://www.evangelizacion.org.mx/evangelio-de-hoy"
    url = base if not date_str else f"{base}/{date_str}/"
    html = await fetch_text(url)
    soup = BeautifulSoup(html, "html.parser")
    readings = []
    # This site often uses <h3> or strong labels and then content paragraphs
    for header in soup.find_all(['h2','h3','strong']):
        title = header.get_text(strip=True)
        if re.search(r'1ª|2ª|Salmo|Evangelio|Lectura', title, re.IGNORECASE):
            node = header.find_next_sibling()
            texts = []
            depth = 0
            while node and depth < 8:
                if node.name == 'p':
                    t = node.get_text(' ', strip=True)
                    if t:
                        texts.append(t)
                node = node.find_next_sibling()
                depth += 1
            if texts:
                readings.append({"title": title, "text": "\n\n".join(texts)})

    if not readings:
        # Try to gather main article paragraphs
        article = soup.find('article') or soup.find(class_=re.compile(r'(lecturas|entrada|post)', re.IGNORECASE))
        if article:
            paras = article.find_all('p')
            for p in paras:
                txt = p.get_text(' ', strip=True)
                if txt:
                    readings.append({"title": "Lectura", "text": txt})

    return {"source": "evangelizacion.org.mx", "date": date_str or datetime.utcnow().strftime('%Y-%m-%d'), "readings": readings}

async def get_readings_from_sources(date_str: str = None):
    # Try multiple Spanish lectionary sources in order until we get meaningful readings
    key = f"readings:{date_str or 'today'}"
    cached = cache_get(key)
    if cached:
        return cached
    scrapers = [scrape_evangeli, scrape_evangelizacion_mx]
    results = []
    for scraper in scrapers:
        try:
            res = await scraper(date_str)
            if res and res.get('readings'):
                cache_set(key, res)
                return res
            results.append(res)
        except Exception as e:
            # continue to next source
            results.append({"error": str(e), "source": getattr(scraper, '__name__', 'unknown')})
            await asyncio.sleep(0.2)

    # If none succeeded, return combined results for debugging
    combined = {"date": date_str or datetime.utcnow().strftime('%Y-%m-%d'), "readings": [], "attempts": results}
    cache_set(key, combined)
    return combined

@app.get('/readings', summary='Get Catholic readings in Spanish')
async def readings_endpoint(day: str = Query(None, description='Date in YYYY-MM-DD format (optional)')):
    # validate date
    if day:
        try:
            datetime.strptime(day, '%Y-%m-%d')
        except ValueError:
            raise HTTPException(status_code=400, detail='Invalid date format; use YYYY-MM-DD')
    data = await get_readings_from_sources(day)
    if not data.get('readings'):
        raise HTTPException(status_code=502, detail={'message': 'Could not fetch readings from sources', 'attempts': data.get('attempts')})
    return JSONResponse(content=data)

@app.get('/', include_in_schema=False)
async def root():
    return {'message': 'Catholic Daily Readings API (Spanish)', 'endpoint': '/readings'}
