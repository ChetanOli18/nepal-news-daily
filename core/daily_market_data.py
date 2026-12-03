import json
import logging
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.utils import timezone


logger = logging.getLogger(__name__)

FRESH_CACHE_SECONDS = 30 * 60
STALE_CACHE_SECONDS = 7 * 24 * 60 * 60


def _request_json(url):
    request = Request(
        url,
        headers={
            'Accept': 'application/json',
            'User-Agent': 'NepalNewsPortal/1.0',
        },
    )
    try:
        with urlopen(request, timeout=8) as response:
            return json.loads(response.read().decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning('Daily market data request failed: %s', exc)
        return None


def _cached_source_data(cache_key, stale_cache_key, url, parser):
    cached = cache.get(cache_key)
    if cached is not None:
        return cached, False

    raw_data = _request_json(url)
    if raw_data is not None:
        try:
            parsed = parser(raw_data)
        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            logger.warning('Daily market data response was invalid: %s', exc)
        else:
            if parsed is not None:
                cache.set(cache_key, parsed, FRESH_CACHE_SECONDS)
                cache.set(stale_cache_key, parsed, STALE_CACHE_SECONDS)
                return parsed, False

    stale_data = cache.get(stale_cache_key)
    if stale_data is not None:
        return stale_data, True
    return None, False


def _parse_forex(payload):
    if not isinstance(payload, dict):
        return None
    status = payload.get('status')
    if not isinstance(status, dict) or status.get('code') != 200:
        return None

    data = payload.get('data')
    if not isinstance(data, dict):
        return None
    records = data.get('payload') or []
    if not isinstance(records, list):
        return None
    today = timezone.localdate()
    valid_records = [
        record for record in records
        if isinstance(record, dict)
        and record.get('date')
        and date.fromisoformat(record['date']) <= today
    ]
    if not valid_records:
        return None

    record = max(valid_records, key=lambda item: item['date'])
    currencies = []
    for item in record.get('rates', []):
        if not isinstance(item, dict):
            continue
        currency = item.get('currency') or {}
        if not isinstance(currency, dict):
            continue
        try:
            unit = int(currency['unit'])
            buy = Decimal(str(item['buy']))
            sell = Decimal(str(item['sell']))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            continue
        if unit <= 0 or buy < 0 or sell < 0:
            continue
        currencies.append({
            'code': currency.get('iso3', ''),
            'name': currency.get('name', ''),
            'unit': unit,
            'buy': str(buy),
            'sell': str(sell),
        })

    if not currencies:
        return None
    return {
        'date': record['date'],
        'source': 'नेपाल राष्ट्र बैंक',
        'source_url': 'https://www.nrb.org.np/forex/',
        'currencies': currencies,
    }


def _parse_gold(payload):
    if not isinstance(payload, list):
        return None
    if any(not isinstance(item, dict) for item in payload):
        return None

    labels = (
        ('छापावाल सुन', 'छापावाल सुन (१० ग्राम)', 'छापावाल सुन (१ तोला)'),
        ('चाँदी', 'असली चाँदी दर (१० ग्राम)', 'असली चाँदी दर (१ तोला)'),
    )
    rows = []
    updated_at = None
    for name, per_10g_label, per_tola_label in labels:
        per_10g = next((item for item in payload if item.get('rateType') == per_10g_label), None)
        per_tola = next((item for item in payload if item.get('rateType') == per_tola_label), None)
        if not per_10g or not per_tola:
            return None
        try:
            price_10g = Decimal(str(per_10g['todayBaseRatePerGram']))
            price_tola = Decimal(str(per_tola['todayBaseRatePerGram']))
        except (KeyError, TypeError, InvalidOperation):
            return None
        if price_10g < 0 or price_tola < 0:
            return None
        rows.append({
            'name': name,
            'per_10g': str(price_10g),
            'per_tola': str(price_tola),
        })
        updated_at = per_10g.get('todayDate') or updated_at

    return {
        'date': updated_at,
        'source': 'नेपाल सुनचाँदी व्यवसायी महासंघ',
        'source_url': 'https://www.fenegosida.org/',
        'rows': rows,
    }


def get_daily_market_data():
    today = timezone.localdate()
    start_date = today - timedelta(days=7)
    forex_url = 'https://www.nrb.org.np/api/forex/v1/rates?' + urlencode({
        'from': start_date.isoformat(),
        'to': today.isoformat(),
        'per_page': 10,
        'page': 1,
    })
    gold_url = 'https://api.fenegosida.org/api/website/v1/Dashboard/today'

    forex, forex_stale = _cached_source_data(
        f'daily-market:forex:{today.isoformat()}',
        'daily-market:forex:stale',
        forex_url,
        _parse_forex,
    )
    gold, gold_stale = _cached_source_data(
        f'daily-market:gold:{today.isoformat()}',
        'daily-market:gold:stale',
        gold_url,
        _parse_gold,
    )

    return {
        'forex': {
            'available': forex is not None,
            'stale': forex_stale,
            'data': forex,
        },
        'gold': {
            'available': gold is not None,
            'stale': gold_stale,
            'data': gold,
        },
    }
