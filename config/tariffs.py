"""Tariff configuration — Moscow utility rates effective 01.01.2026.

Source: Приказ ДРП-ТР-334/25, ДРП-ТР-407/25, ДРП-ТР-381/25.
Update this file when new tariffs are announced (next revision: 01.10.2026).
"""

from __future__ import annotations

# Each entry: [service_name, unit, price_str]
# Used to populate the "Тарифы" sheet on first init or migration.
DEFAULT_TARIFFS: list[list[str]] = [
    ["Холодная вода",  "м³",    "66.87"],
    ["Горячая вода",   "м³",    "228.34"],
    ["Электр. Т1",     "кВт·ч", "10.40"],   # Пиковая зона
    ["Электр. Т2",     "кВт·ч", "3.77"],    # Ночная зона
    ["Электр. Т3",     "кВт·ч", "7.28"],    # Полупиковая зона
    ["Водоотведение",  "м³",    "52.48"],   # Авто: (ХВС + ГВС расход) × тариф
]


def get_default_tariffs() -> dict[str, dict[str, str | float]]:
    """Return default tariffs as a ready-to-use dict.

    Returns::
        {
            "Холодная вода":  {"unit": "м³",    "price": 66.87},
            "Электр. Т1":     {"unit": "кВт·ч", "price": 10.40},
            ...
        }
    """
    return {
        name: {"unit": unit, "price": float(price)}
        for name, unit, price in DEFAULT_TARIFFS
    }
