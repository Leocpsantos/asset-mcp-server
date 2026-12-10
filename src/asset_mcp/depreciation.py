"""Straight-line depreciation, the method used in Brazilian fixed-asset control.

Useful lives follow the annual rates published by the Receita Federal
(IN RFB 1.700/2017, Annex III): computers 20%/year (5 years), furniture 10%/year
(10 years), vehicles 20%/year (5 years), machines 10%/year (10 years).
"""
from datetime import date

USEFUL_LIFE_YEARS: dict[str, int] = {
    "Informática": 5,
    "Mobiliário": 10,
    "Veículos": 5,
    "Máquinas e Equipamentos": 10,
    "Eletrodomésticos": 10,
    "Instalações": 10,
    "Telefonia": 5,
}


def months_elapsed(acquired: date, ref: date) -> int:
    """Whole months between acquisition and the reference date (never negative)."""
    months = (ref.year - acquired.year) * 12 + (ref.month - acquired.month)
    if ref.day < acquired.day:
        months -= 1
    return max(months, 0)


def book_value(cost: float, acquired: date, life_years: int, ref: date) -> float:
    """Remaining book value with monthly straight-line depreciation and zero residual value."""
    life_months = life_years * 12
    depreciated = cost * months_elapsed(acquired, ref) / life_months
    return round(min(max(cost - depreciated, 0.0), cost), 2)
