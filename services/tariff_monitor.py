"""Tariff Observer — scrapes public Moscow tariff pages and compares with Google Sheets.

Sources (plain HTML, no JS rendering required):
  PRIMARY:   msvd.ru/costs/             — ХВС, Водоотведение
  SECONDARY: perovo22k2.ru/Tarif/...    — все тарифы в таблице (fallback)

Flow:
  fetch_remote_tariffs() → compare_tariffs() → returns list of TariffDiff
  Caller (scheduler) sends alert if list is non-empty.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup

from services.sheets import read_tariffs

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

_SOURCES: list[dict] = [
    {
        "name": "msvd.ru",
        "url": "https://msvd.ru/costs/",
        "parser": "parse_msvd",
    },
    {
        "name": "perovo22k2.ru",
        "url": "https://www.perovo22k2.ru/Tarif/2026/tarify_s_01.01.2026.1.html",
        "parser": "parse_perovo",
    },
]

# Map from scraped service names → our Google Sheets row names
_SERVICE_ALIASES: dict[str, str] = {
    "холодная вода":   "Холодная вода",
    "холодное водоснабжение": "Холодная вода",
    "горячая вода":    "Горячая вода",
    "горячее водоснабжение":  "Горячая вода",
    "водоотведение":   "Водоотведение",
    "канализация":     "Водоотведение",
    "электр. т1":      "Электр. Т1",
    "электроэнергия пик":     "Электр. Т1",
    "электр. т2":      "Электр. Т2",
    "электроэнергия ночь":    "Электр. Т2",
    "электр. т3":      "Электр. Т3",
    "электроэнергия полупик": "Электр. Т3",
}


@dataclass
class TariffDiff:
    service: str       # canonical name (from Google Sheets)
    old_price: float   # current value in Sheets
    new_price: float   # scraped value
    source: str        # which site found the change


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _fetch(url: str, timeout: int = 15) -> str | None:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; nikitin-bot/1.0)"}
    try:
        r = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
        r.raise_for_status()
        return r.text
    except Exception as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return None


def _extract_price(text: str) -> float | None:
    """Find first decimal number in a string like '66,87 руб.' → 66.87"""
    m = re.search(r"(\d{1,6}[.,]\d{1,2})", text)
    if m:
        return float(m.group(1).replace(",", "."))
    return None


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_msvd(html: str) -> dict[str, float]:
    """Parse msvd.ru/costs/ — water + drainage tariffs in plain paragraphs."""
    soup = BeautifulSoup(html, "html.parser")
    results: dict[str, float] = {}
    text = soup.get_text(" ", strip=True).lower()

    patterns = [
        ("Холодная вода",   r"холодн\S*\s+вод\S+.*?(\d{1,3}[.,]\d{2})"),
        ("Водоотведение",   r"водоотведени\S+.*?(\d{1,3}[.,]\d{2})"),
        ("Горячая вода",    r"горяч\S*\s+вод\S+.*?(\d{1,3}[.,]\d{2})"),
    ]
    for canonical, pattern in patterns:
        m = re.search(pattern, text, re.DOTALL)
        if m:
            results[canonical] = float(m.group(1).replace(",", "."))

    return results


def parse_perovo(html: str) -> dict[str, float]:
    """Parse perovo22k2.ru tariff table — all services."""
    soup = BeautifulSoup(html, "html.parser")
    results: dict[str, float] = {}

    for row in soup.find_all("tr"):
        cells = [td.get_text(strip=True) for td in row.find_all(["td", "th"])]
        if len(cells) < 2:
            continue
        service_raw = cells[0].lower().strip()
        canonical = _SERVICE_ALIASES.get(service_raw)
        if canonical is None:
            continue
        price = _extract_price(cells[-1])
        if price is not None:
            results[canonical] = price

    return results


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def fetch_remote_tariffs() -> tuple[dict[str, float], str]:
    """Try each source in order. Return first successful result + source name."""
    parsers = {"parse_msvd": parse_msvd, "parse_perovo": parse_perovo}

    for source in _SOURCES:
        html = _fetch(source["url"])
        if not html:
            continue
        parser_fn = parsers[source["parser"]]
        data = parser_fn(html)
        if data:
            logger.info("Fetched %d tariffs from %s", len(data), source["name"])
            return data, source["name"]

    return {}, "none"


def compare_tariffs() -> list[TariffDiff]:
    """Compare remote tariffs with current Google Sheets values.

    Returns a list of TariffDiff for every service where price changed.
    """
    remote, source_name = fetch_remote_tariffs()
    if not remote:
        logger.warning("No remote tariffs fetched — skipping comparison")
        return []

    current = read_tariffs()   # from Google Sheets
    diffs: list[TariffDiff] = []

    for service, new_price in remote.items():
        if service not in current:
            continue
        old_price = current[service]["price"]
        if abs(new_price - old_price) > 0.005:   # ignore floating-point noise
            diffs.append(TariffDiff(
                service=service,
                old_price=old_price,
                new_price=new_price,
                source=source_name,
            ))
            logger.info(
                "Tariff change detected: %s %.2f → %.2f (source: %s)",
                service, old_price, new_price, source_name,
            )

    return diffs
