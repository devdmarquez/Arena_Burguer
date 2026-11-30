"""Indicadores de ventas para el panel del local."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone

from . import persistence


def report_burgers():
    return persistence.report_burgers()


def sales_report(start, end, burger):
    tz = timezone.get_current_timezone()
    # Límites locales [inicio, fin): incluye todo el último día sin depender del reloj del servidor.
    first = timezone.make_aware(datetime.combine(start, time.min), tz)
    last = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz)
    monthly = (end - start).days > 62
    data = persistence.sales_report(first, last, burger, tz, monthly)
    ranking = data["ranking"]
    daily = data.pop("daily")
    max_units = max((row["units"] for row in ranking), default=1)
    for row in ranking:
        row["width"] = max(1, round(row["units"] / max_units * 100))
    amounts = {(row["period"].date() if monthly else row["period"]): row["revenue"] for row in daily}
    timeline = []
    cursor = start.replace(day=1) if monthly else start
    while cursor <= end:
        timeline.append({"date": cursor, "revenue": amounts.get(cursor, 0)})
        if cursor == (end.replace(day=1) if monthly else end):
            break
        if monthly:
            cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        else:
            cursor += timedelta(days=1)
    peak = max((row["revenue"] for row in timeline), default=0) or 1
    for row in timeline:
        row["width"] = round(row["revenue"] / peak * 100)
    sales = data["sales"]
    revenue = data["revenue"]
    collected = revenue + (data["shipping"] or 0)
    return {
        **data, "has_report": True, "start": start, "end": end, "burger": burger,
        "average": Decimal(collected) / sales if sales else Decimal(0),
        "collected": collected, "pickup": sales - data["delivery"],
        "timeline": timeline, "monthly": monthly,
    }
