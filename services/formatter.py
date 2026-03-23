"""Output formatter — human-readable text for Telegram messages."""

from __future__ import annotations

from services.calculator import CostBreakdown


def _fmt(val: float) -> str:
    """Format number: int if whole, else 1 decimal."""
    return str(int(val)) if val == int(val) else f"{val:.1f}"


def format_bill(breakdown: CostBreakdown, month: str) -> str:
    """Format bill as a message for the landlord. Ready to copy-paste.

    Example output::

        Коммунальные платежи за 2026-03

        Холодная вода:
          100 → 105 (расход: 5 м³)
          5 × 66.87 = 334.35 ₽

        Горячая вода:
          200 → 208 (расход: 8 м³)
          8 × 228.34 = 1826.72 ₽

        Электричество:
          Т1 (Пик):     1200 → 1250 (50 кВт·ч) × 10.40 = 520.00 ₽
          Т2 (Ночь):     400 →  430 (30 кВт·ч) × 3.77  = 113.10 ₽
          Т3 (Полупик):  800 →  870 (70 кВт·ч) × 7.28  = 509.60 ₽
          Итого электричество: 1142.70 ₽

        Водоотведение (ХВС+ГВС = 13 м³):
          13 × 52.48 = 682.24 ₽

        Итого: 2985.31 ₽
    """
    lines = [f"<b>Коммунальные платежи за {month}</b>", ""]

    # Cold water
    c = breakdown.cold
    lines += [
        f"<b>Холодная вода:</b>",
        f"  {_fmt(c.prev)} → {_fmt(c.curr)} (расход: {_fmt(c.consumption)} {c.unit})",
        f"  {_fmt(c.consumption)} × {c.tariff} = {c.cost:.2f} ₽",
        "",
    ]

    # Hot water
    h = breakdown.hot
    lines += [
        f"<b>Горячая вода:</b>",
        f"  {_fmt(h.prev)} → {_fmt(h.curr)} (расход: {_fmt(h.consumption)} {h.unit})",
        f"  {_fmt(h.consumption)} × {h.tariff} = {h.cost:.2f} ₽",
        "",
    ]

    # Electricity breakdown
    e = breakdown.elec
    lines.append("<b>Электричество:</b>")
    for zone in (e.t1, e.t2, e.t3):
        label = zone.name.replace("Электр. ", "")
        lines.append(
            f"  {label}: {_fmt(zone.prev)} → {_fmt(zone.curr)}"
            f" ({_fmt(zone.consumption)} {zone.unit})"
            f" × {zone.tariff} = {zone.cost:.2f} ₽"
        )
    lines += [
        f"  <b>Итого электричество: {e.total_cost:.2f} ₽</b>",
        "",
    ]

    # Drainage (auto, no meter)
    d = breakdown.drain
    lines += [
        f"<b>Водоотведение</b> (ХВС+ГВС = {_fmt(d.consumption)} {d.unit}):",
        f"  {_fmt(d.consumption)} × {d.tariff} = {d.cost:.2f} ₽",
        "",
    ]

    lines.append(f"<b>Итого: {breakdown.total:.2f} ₽</b>")

    return "\n".join(lines)


def format_tariffs(tariffs: dict) -> str:
    """Format current tariffs for display."""
    lines = ["<b>Текущие тарифы:</b>", ""]
    for name, info in tariffs.items():
        lines.append(f"  {name} — {info['price']:.2f} ₽/{info['unit']}")
    return "\n".join(lines)


def format_history(records: list[dict]) -> str:
    """Format payment history for /history command."""
    if not records:
        return "История пуста. Пока нет записей."

    lines = ["<b>История платежей:</b>", ""]
    for r in records:
        lines.append(f"  {r['month']}: {r['total']:.2f} ₽")
    return "\n".join(lines)
