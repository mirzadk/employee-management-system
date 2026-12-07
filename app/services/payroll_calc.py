"""Payroll arithmetic: Net = Basic + Allowances + Bonus - Deductions (all Decimal)."""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money(v):
    return Decimal(v).quantize(CENT, rounding=ROUND_HALF_UP)


def component_amount(basic, comp):
    value = Decimal(comp["value"])
    if comp["calc_type"] == "Percent":
        return money(Decimal(basic) * value / Decimal(100))
    return money(value)


def compute(basic, components, extra_bonus=Decimal("0")):
    """components: iterable of dicts with component_type, calc_type, value."""
    basic = money(basic)
    allow = Decimal("0")
    ded = Decimal("0")
    bonus = money(extra_bonus)
    for c in components:
        amt = component_amount(basic, c)
        if c["component_type"] == "Allowance":
            allow += amt
        elif c["component_type"] == "Deduction":
            ded += amt
        elif c["component_type"] == "Bonus":
            bonus += amt
    gross = basic + allow + bonus
    ded = min(ded, gross)                 # never let net go negative
    net = gross - ded
    return {"basic": basic, "allowances": money(allow), "bonus": money(bonus),
            "deductions": money(ded), "net": money(net)}
