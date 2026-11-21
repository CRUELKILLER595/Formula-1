"""Cached client for Jolpica-F1's Ergast-compatible historical results API."""
import json
import os
import time
from pathlib import Path

import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
CACHE_DIR = BACKEND_DIR / '.cache' / 'jolpica'
BASE_URL = os.getenv('JOLPICA_BASE_URL', 'https://api.jolpi.ca/ergast/f1').rstrip('/')


def _read_cache(path):
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None


def _request_json(url, params=None, cache_file=None, refresh=False):
    if cache_file and not refresh:
        cached = _read_cache(cache_file)
        if cached is not None:
            return cached

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    last_error = None

    for attempt in range(5):
        try:
            response = requests.get(
                url,
                params=params or {},
                timeout=(10, 35),
                headers={'User-Agent': 'Formula1AnalyticsProject/1.0'},
            )
            if response.status_code == 429:
                retry_after = response.headers.get('Retry-After')
                wait = float(retry_after) if retry_after and retry_after.isdigit() else min(2 ** attempt, 30)
                time.sleep(wait)
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise RuntimeError('Jolpica returned a non-object JSON response.')
            if cache_file:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps(payload), encoding='utf-8')
            # Unauthenticated API guidance: stay below the 4 requests/second burst limit.
            time.sleep(0.30)
            return payload
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            last_error = exc
            if attempt < 4:
                time.sleep(min(2 ** attempt, 20))

    raise RuntimeError(f'Jolpica request failed after retries: {last_error}') from last_error


def fetch_season_schedule(year, refresh=False):
    cache = CACHE_DIR / f'{int(year)}_schedule.json'
    payload = _request_json(
        f'{BASE_URL}/{int(year)}/races.json',
        params={'limit': 1000},
        cache_file=cache,
        refresh=refresh,
    )
    races = payload.get('MRData', {}).get('RaceTable', {}).get('Races', [])
    if not isinstance(races, list):
        raise RuntimeError(f'Unexpected schedule response for {year}.')
    return races


def fetch_round_results(year, round_number, refresh=False):
    cache = CACHE_DIR / f'{int(year)}_{int(round_number):02d}_results.json'
    if not refresh:
        cached = _read_cache(cache)
        if cached is not None:
            races = cached.get('MRData', {}).get('RaceTable', {}).get('Races', [])
            if isinstance(races, list) and races and (races[0].get('Results') or []):
                return races[0]

    # Do not cache an empty response for a future/uncompleted race. That way a
    # later run can fetch the classification once the event has finished.
    payload = _request_json(
        f'{BASE_URL}/{int(year)}/{int(round_number)}/results.json',
        params={'limit': 1000},
        cache_file=None,
        refresh=True,
    )
    races = payload.get('MRData', {}).get('RaceTable', {}).get('Races', [])
    if not isinstance(races, list) or not races:
        return None
    race = races[0]
    if race.get('Results'):
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(payload), encoding='utf-8')
        return race
    return None
