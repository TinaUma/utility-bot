"""Calculation engine for utility payments (v2: 3-zone electricity + auto drainage)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MeterReadings:
    """Raw meter readings entered by user."""
    cold_prev: float
    cold_curr: float
    hot_prev: float
    hot_curr: float
    elec_t1_prev: float   # Пиковая зона
    elec_t1_curr: float
    elec_t2_prev: float   # Ночная зона
    elec_t2_curr: float
    elec_t3_prev: float   # Полупиковая зона
    elec_t3_curr: float


@dataclass
class ServiceCost:
    """Calculated cost for a single service."""
    name: str
    unit: str
    prev: float
    curr: float
    consumption: float
    tariff: float
    cost: float


@dataclass
class ElecBreakdown:
    """3-zone electricity breakdown with combined total."""
    t1: ServiceCost
    t2: ServiceCost
    t3: ServiceCost
    total_cost: float


@dataclass
class CostBreakdown:
    """Full bill breakdown."""
    cold: ServiceCost
    hot: ServiceCost
    elec: ElecBreakdown
    drain: ServiceCost        # Водоотведение (auto-calculated, no meter)
    total: float


def calculate_consumption(prev: float, curr: float) -> float:
    """Calculate consumption = current - previous.

    Raises ValueError if current < previous (meter rollback).
    """
    if curr < prev:
        raise ValueError(
            f"Текущее показание ({curr}) меньше предыдущего ({prev}). "
            f"Проверьте введённые данные."
        )
    return curr - prev


def _cost(consumption: float, tariff: float) -> float:
    return round(consumption * tariff, 2)


def calculate_bill(
    readings: MeterReadings,
    tariffs: dict[str, dict],
) -> CostBreakdown:
    """Calculate full utility bill from readings and tariffs.

    Args:
        readings: meter readings for all zones
        tariffs: dict from sheets.read_tariffs(), e.g.
                 {"Холодная вода": {"unit": "м³", "price": 66.87}, ...}

    Returns:
        CostBreakdown with per-service details and grand total.
    """
    def get_tariff(name: str) -> dict:
        t = tariffs.get(name)
        if t is None:
            raise ValueError(f"Тариф для '{name}' не найден в таблице")
        return t

    # Cold water
    t_cold = get_tariff("Холодная вода")
    cold_cons = calculate_consumption(readings.cold_prev, readings.cold_curr)
    cold = ServiceCost(
        name="Холодная вода", unit=t_cold["unit"],
        prev=readings.cold_prev, curr=readings.cold_curr,
        consumption=cold_cons, tariff=t_cold["price"],
        cost=_cost(cold_cons, t_cold["price"]),
    )

    # Hot water
    t_hot = get_tariff("Горячая вода")
    hot_cons = calculate_consumption(readings.hot_prev, readings.hot_curr)
    hot = ServiceCost(
        name="Горячая вода", unit=t_hot["unit"],
        prev=readings.hot_prev, curr=readings.hot_curr,
        consumption=hot_cons, tariff=t_hot["price"],
        cost=_cost(hot_cons, t_hot["price"]),
    )

    # Electricity: 3 zones
    t1_info = get_tariff("Электр. Т1")
    t2_info = get_tariff("Электр. Т2")
    t3_info = get_tariff("Электр. Т3")

    t1_cons = calculate_consumption(readings.elec_t1_prev, readings.elec_t1_curr)
    t2_cons = calculate_consumption(readings.elec_t2_prev, readings.elec_t2_curr)
    t3_cons = calculate_consumption(readings.elec_t3_prev, readings.elec_t3_curr)

    t1 = ServiceCost(
        name="Электр. Т1 (Пик)", unit=t1_info["unit"],
        prev=readings.elec_t1_prev, curr=readings.elec_t1_curr,
        consumption=t1_cons, tariff=t1_info["price"],
        cost=_cost(t1_cons, t1_info["price"]),
    )
    t2 = ServiceCost(
        name="Электр. Т2 (Ночь)", unit=t2_info["unit"],
        prev=readings.elec_t2_prev, curr=readings.elec_t2_curr,
        consumption=t2_cons, tariff=t2_info["price"],
        cost=_cost(t2_cons, t2_info["price"]),
    )
    t3 = ServiceCost(
        name="Электр. Т3 (Полупик)", unit=t3_info["unit"],
        prev=readings.elec_t3_prev, curr=readings.elec_t3_curr,
        consumption=t3_cons, tariff=t3_info["price"],
        cost=_cost(t3_cons, t3_info["price"]),
    )
    elec_total = round(t1.cost + t2.cost + t3.cost, 2)
    elec = ElecBreakdown(t1=t1, t2=t2, t3=t3, total_cost=elec_total)

    # Drainage: auto = (cold + hot consumption) × drain tariff
    t_drain = get_tariff("Водоотведение")
    drain_cons = round(cold_cons + hot_cons, 3)
    drain = ServiceCost(
        name="Водоотведение", unit=t_drain["unit"],
        prev=0, curr=0,          # no meter
        consumption=drain_cons, tariff=t_drain["price"],
        cost=_cost(drain_cons, t_drain["price"]),
    )

    total = round(cold.cost + hot.cost + elec_total + drain.cost, 2)

    return CostBreakdown(cold=cold, hot=hot, elec=elec, drain=drain, total=total)
