"""Google Sheets adapter — connection, read/write helpers for tariffs and readings."""

from __future__ import annotations

import logging
from typing import Any

import gspread
from google.oauth2.service_account import Credentials

from config.settings import GOOGLE_CREDENTIALS_PATH, SPREADSHEET_ID
from config.tariffs import DEFAULT_TARIFFS

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

TARIFFS_SHEET = "Тарифы"
READINGS_SHEET = "Показания"

# Column layout for Readings sheet (v2: 3-zone electricity + drainage)
READINGS_HEADERS = [
    "Месяц",
    "ХВС пред.", "ХВС текущ.",
    "ГВС пред.", "ГВС текущ.",
    "Электр.Т1 пред.", "Электр.Т1 текущ.",
    "Электр.Т2 пред.", "Электр.Т2 текущ.",
    "Электр.Т3 пред.", "Электр.Т3 текущ.",
    "ХВС сумма", "ГВС сумма",
    "Электр.Т1 сумма", "Электр.Т2 сумма", "Электр.Т3 сумма",
    "Электр. итого", "Водоотв. сумма",
    "Итого",
]

TARIFFS_HEADERS = ["Услуга", "Единица", "Цена"]
# DEFAULT_TARIFFS imported from config.tariffs


def _get_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(
        str(GOOGLE_CREDENTIALS_PATH), scopes=SCOPES
    )
    return gspread.authorize(creds)


def _get_spreadsheet() -> gspread.Spreadsheet:
    client = _get_client()
    return client.open_by_key(SPREADSHEET_ID)


# ---------------------------------------------------------------------------
# Sheet template initialization
# ---------------------------------------------------------------------------

def init_spreadsheet() -> None:
    """Create Tariffs and Readings sheets with headers and default data.

    Safe to call multiple times — skips sheets that already exist.
    """
    ss = _get_spreadsheet()
    existing = [ws.title for ws in ss.worksheets()]

    if TARIFFS_SHEET not in existing:
        ws = ss.add_worksheet(title=TARIFFS_SHEET, rows=10, cols=3)
        ws.append_row(TARIFFS_HEADERS)
        for row in DEFAULT_TARIFFS:
            ws.append_row(row)
        logger.info("Created '%s' sheet with default tariffs", TARIFFS_SHEET)
    else:
        logger.info("'%s' sheet already exists, skipping", TARIFFS_SHEET)

    if READINGS_SHEET not in existing:
        ss.add_worksheet(title=READINGS_SHEET, rows=100, cols=len(READINGS_HEADERS))
        ws = ss.worksheet(READINGS_SHEET)
        ws.append_row(READINGS_HEADERS)
        logger.info("Created '%s' sheet with headers", READINGS_SHEET)
    else:
        logger.info("'%s' sheet already exists, skipping", READINGS_SHEET)

    # Remove default "Sheet1" if our sheets are in place
    for ws in ss.worksheets():
        if ws.title == "Sheet1" and len(ss.worksheets()) > 1:
            ss.del_worksheet(ws)
            break


# ---------------------------------------------------------------------------
# Migration: update live Tariffs sheet to v2 structure
# ---------------------------------------------------------------------------

def migrate_tariffs() -> None:
    """Replace Tariffs sheet contents with v2 tariffs (3-zone electricity + drainage).

    Clears the sheet and rewrites all rows. Safe to call multiple times.
    """
    ss = _get_spreadsheet()
    ws = ss.worksheet(TARIFFS_SHEET)
    ws.clear()
    ws.append_row(TARIFFS_HEADERS)
    for row in DEFAULT_TARIFFS:
        ws.append_row(row)
    logger.info("Migrated '%s' sheet to v2 tariffs", TARIFFS_SHEET)


# ---------------------------------------------------------------------------
# Tariffs
# ---------------------------------------------------------------------------

def read_tariffs() -> dict[str, dict[str, Any]]:
    """Return tariffs as {service_name: {"unit": str, "price": float}}.

    Example::
        {
            "Холодная вода":  {"unit": "м³",    "price": 66.87},
            "Горячая вода":   {"unit": "м³",    "price": 228.34},
            "Электр. Т1":     {"unit": "кВт·ч", "price": 10.40},
            "Электр. Т2":     {"unit": "кВт·ч", "price": 3.77},
            "Электр. Т3":     {"unit": "кВт·ч", "price": 7.28},
            "Водоотведение":  {"unit": "м³",    "price": 52.48},
        }
    """
    ss = _get_spreadsheet()
    ws = ss.worksheet(TARIFFS_SHEET)
    rows = ws.get_all_records()
    result = {}
    for row in rows:
        name = row["Услуга"]
        result[name] = {
            "unit": row["Единица"],
            "price": float(row["Цена"]),
        }
    return result


def update_tariff(service: str, new_price: float) -> None:
    """Update the price for a specific service in the Tariffs sheet."""
    ss = _get_spreadsheet()
    ws = ss.worksheet(TARIFFS_SHEET)
    cell = ws.find(service)
    if cell is None:
        raise ValueError(f"Service '{service}' not found in tariffs")
    ws.update_cell(cell.row, 3, str(new_price))
    logger.info("Updated tariff for '%s' to %.2f", service, new_price)


# ---------------------------------------------------------------------------
# Readings
# ---------------------------------------------------------------------------

def read_last_readings() -> dict[str, Any] | None:
    """Return the last row from the Readings sheet as a dict, or None if empty."""
    ss = _get_spreadsheet()
    ws = ss.worksheet(READINGS_SHEET)
    all_values = ws.get_all_values()
    if len(all_values) <= 1:  # only header
        return None
    last_row = all_values[-1]
    return _row_to_dict(last_row)


def read_all_readings() -> list[dict[str, Any]]:
    """Return all readings rows as list of dicts."""
    ss = _get_spreadsheet()
    ws = ss.worksheet(READINGS_SHEET)
    all_values = ws.get_all_values()
    if len(all_values) <= 1:
        return []
    return [_row_to_dict(row) for row in all_values[1:]]


def write_readings(
    month: str,
    cold_prev: float, cold_curr: float,
    hot_prev: float, hot_curr: float,
    elec_t1_prev: float, elec_t1_curr: float,
    elec_t2_prev: float, elec_t2_curr: float,
    elec_t3_prev: float, elec_t3_curr: float,
    cold_cost: float, hot_cost: float,
    elec_t1_cost: float, elec_t2_cost: float, elec_t3_cost: float,
    elec_total: float, drain_cost: float,
    total: float,
) -> None:
    """Append a new readings row to the Readings sheet (v2 schema)."""
    ss = _get_spreadsheet()
    ws = ss.worksheet(READINGS_SHEET)
    row = [
        month,
        str(cold_prev), str(cold_curr),
        str(hot_prev), str(hot_curr),
        str(elec_t1_prev), str(elec_t1_curr),
        str(elec_t2_prev), str(elec_t2_curr),
        str(elec_t3_prev), str(elec_t3_curr),
        f"{cold_cost:.2f}", f"{hot_cost:.2f}",
        f"{elec_t1_cost:.2f}", f"{elec_t2_cost:.2f}", f"{elec_t3_cost:.2f}",
        f"{elec_total:.2f}", f"{drain_cost:.2f}",
        f"{total:.2f}",
    ]
    ws.append_row(row)
    logger.info("Written readings for month %s, total: %.2f", month, total)


def _row_to_dict(row: list[str]) -> dict[str, Any]:
    """Convert a raw Readings row to a typed dict (v2 schema)."""

    def _num(val: str) -> float:
        try:
            return float(val.replace(",", "."))
        except (ValueError, AttributeError):
            return 0.0

    def _get(i: int) -> float:
        return _num(row[i]) if i < len(row) else 0.0

    return {
        "month": row[0] if row else "",
        "cold_prev":    _get(1),  "cold_curr":    _get(2),
        "hot_prev":     _get(3),  "hot_curr":     _get(4),
        "elec_t1_prev": _get(5),  "elec_t1_curr": _get(6),
        "elec_t2_prev": _get(7),  "elec_t2_curr": _get(8),
        "elec_t3_prev": _get(9),  "elec_t3_curr": _get(10),
        "cold_cost":    _get(11),
        "hot_cost":     _get(12),
        "elec_t1_cost": _get(13),
        "elec_t2_cost": _get(14),
        "elec_t3_cost": _get(15),
        "elec_total":   _get(16),
        "drain_cost":   _get(17),
        "total":        _get(18),
    }
