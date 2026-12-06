from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth

from .models import AboutPhoto, Aderezo, Burger, Extra, Order, OrderItem, Product, StoreSettings


def holiday_enabled():
    return StoreSettings.objects.filter(pk=1, holiday_enabled=True).exists()


def burgers():
    return Burger.objects.filter(available=True)


def aderezos():
    return Aderezo.objects.filter(available=True)


def extras():
    return Extra.objects.filter(available=True)


def products():
    return Product.objects.filter(available=True, price__gt=0)


def about_photos():
    return AboutPhoto.objects.filter(active=True)[:6]


def cart_catalog(rows):
    burger_ids, product_ids, sauce_ids, extra_ids = set(), set(), set(), set()
    for row in rows:
        if type(row.get("product_id")) is int:
            product_ids.add(row["product_id"])
        if type(row.get("burger_id")) is int:
            burger_ids.add(row["burger_id"])
        for field, selected in (("aderezos", sauce_ids), ("extras", extra_ids)):
            ids = row.get(field)
            if isinstance(ids, list):
                selected.update(pk for pk in ids if type(pk) is int)
    return {
        "burgers": burgers().in_bulk(burger_ids),
        "products": products().in_bulk(product_ids),
        "aderezos": aderezos().in_bulk(sauce_ids),
        "extras": extras().in_bulk(extra_ids),
    }


def suggested_products(included):
    return products().filter(suggested=True).exclude(pk__in=included)[:3]


def find_order(token):
    return Order.objects.filter(checkout_token=token).first()


def lock_catalog():
    # Preserve the lock order while the service computes and saves the total.
    for model in (Burger, Extra, Aderezo, Product):
        list(model.objects.select_for_update().order_by("pk"))


def save_order(token, customer, fee, total, items, *, manual=False, payment_status='pending'):
    order, created = Order.objects.get_or_create(checkout_token=token, defaults={
        "customer_name": customer["name"], "phone": customer["phone"],
        "fulfillment": customer["fulfillment"], "address": customer["address"],
        "locality": customer["locality"], "reference": customer["reference"], "products_total": total,
        "delivery_fee": fee, "total": total + fee,
        'manual': manual, 'payment_status': payment_status,
        "delivery_latitude": customer.get('delivery_latitude'),
        "delivery_longitude": customer.get('delivery_longitude'),
        "delivery_distance_m": customer.get('delivery_distance_m'),
    })
    if created:
        OrderItem.objects.bulk_create([OrderItem(
            order=order, burger_id=item["burger_id"], product_id=item.get("product_id"), product_name=item["name"],
            quantity=item["qty"], unit_price=item["unit_price"], subtotal=item["subtotal"],
            aderezos=item["aderezo_names"], extras=item["extra_details"], notes=item["notes"],
        ) for item in items])
    return order


def owner_order_page(status, query, fulfillment, page_number):
    orders_qs = Order.objects.prefetch_related("items", "payment_attempts").order_by("-created_at", "-pk")
    if fulfillment:
        orders_qs = orders_qs.filter(fulfillment=fulfillment)
    if query:
        search = Q(customer_name__icontains=query) | Q(phone__icontains=query)
        if query.isascii() and query.isdigit() and len(query) < 19:
            search |= Q(pk=int(query))
        orders_qs = orders_qs.filter(search)
    counts = dict(orders_qs.order_by().values("status").annotate(count=Count("id")).values_list("status", "count"))
    if status:
        orders_qs = orders_qs.filter(status=status)
    page = Paginator(orders_qs, 36).get_page(page_number)
    return page, counts


def latest_attempt(order):
    return next(iter(order.payment_attempts.all()), None)


def has_payment_attempts(order):
    return order.payment_attempts.exists()


def lock_order(pk):
    return Order.objects.select_for_update().get(pk=pk)


def save_preparation_status(order, status):
    order.status = status
    order.save(update_fields=["status"])


def save_manual_payment(order):
    order.payment_status = 'paid'
    order.save(update_fields=['payment_status'])


def report_burgers():
    return Burger.objects.all()


def sales_report(first, last, burger, tz, monthly):
    period_orders = Order.objects.filter(created_at__gte=first, created_at__lt=last)
    if burger:
        period_orders = period_orders.filter(items__burger=burger).distinct()
    paid_orders = period_orders.filter(payment_status="paid").exclude(status="cancelled")
    items = OrderItem.objects.filter(order__in=paid_orders)
    if burger:
        items = items.filter(burger=burger)
    totals = items.aggregate(revenue=Sum("subtotal", default=0), units=Sum("quantity", default=0))
    paid = paid_orders.aggregate(
        count=Count("pk"), shipping=Sum("delivery_fee", default=0),
        web=Count("pk", filter=Q(manual=False)),
        manual=Count("pk", filter=Q(manual=True)),
        delivery=Count("pk", filter=Q(fulfillment=Order.Fulfillment.DELIVERY)),
    )
    ranking = list(items.values("product_name").annotate(units=Sum("quantity"), revenue=Sum("subtotal"))
                   .order_by("-units", "product_name"))
    truncate = TruncMonth("order__created_at", tzinfo=tz) if monthly else TruncDate("order__created_at", tzinfo=tz)
    daily = list(items.annotate(period=truncate).values("period").annotate(revenue=Sum("subtotal")).order_by("period"))
    return {
        "sales": paid["count"], "shipping": None if burger else paid["shipping"],
        "web": paid["web"], "manual": paid["manual"], "delivery": paid["delivery"],
        "revenue": totals["revenue"], "units": totals["units"], "ranking": ranking, "daily": daily,
        "pending": period_orders.filter(payment_status="pending").exclude(status="cancelled").count(),
        "cancelled": period_orders.filter(status="cancelled").count(),
        "refunded": period_orders.filter(payment_status="refunded").count(),
        "failed": period_orders.filter(payment_status="failed").count(),
    }
