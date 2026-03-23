"""Local cache — saves readings to data/cache.json before pushing to Google Sheets.

If Sheets is unavailable, data is preserved locally and can be re-synced later.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from services.calculator import CostBreakdown

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(__file__).resolve().parent.parent / "data"
_CACHE_FILE = _CACHE_DIR / "cache.json"


def save_to_cache(month: str, fsm_data: dict, bill: CostBreakdown) -> None:
    """Append a readings entry to data/cache.json.

    Called before write_readings() so data survives a Sheets outage.
    """
    _CACHE_DIR.mkdir(exist_ok=True)

    existing: list = _load()

    entry = {
        "saved_at": datetime.utcnow().isoformat(),
        "month": month,
        "readings": {
            "cold_prev":    fsm_data.get("cold_prev", 0),
            "cold_curr":    fsm_data.get("cold_curr", 0),
            "hot_prev":     fsm_data.get("hot_prev", 0),
            "hot_curr":     fsm_data.get("hot_curr", 0),
            "elec_t1_prev": fsm_data.get("elec_t1_prev", 0),
            "elec_t1_curr": fsm_data.get("elec_t1_curr", 0),
            "elec_t2_prev": fsm_data.get("elec_t2_prev", 0),
            "elec_t2_curr": fsm_data.get("elec_t2_curr", 0),
            "elec_t3_prev": fsm_data.get("elec_t3_prev", 0),
            "elec_t3_curr": fsm_data.get("elec_t3_curr", 0),
        },
        "bill": {
            "cold_cost":    bill.cold.cost,
            "hot_cost":     bill.hot.cost,
            "elec_t1_cost": bill.elec.t1.cost,
            "elec_t2_cost": bill.elec.t2.cost,
            "elec_t3_cost": bill.elec.t3.cost,
            "elec_total":   bill.elec.total_cost,
            "drain_cost":   bill.drain.cost,
            "total":        bill.total,
        },
    }

    existing.append(entry)
    _save(existing)
    logger.info("Cached readings for %s → %s", month, _CACHE_FILE)


def _load() -> list:
    if not _CACHE_FILE.exists():
        return []
    try:
        return json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        logger.warning("Could not read cache file, starting fresh")
        return []


def _save(data: list) -> None:
    _CACHE_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
