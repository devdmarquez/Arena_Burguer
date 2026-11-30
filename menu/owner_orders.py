"""Reglas de preparacion y estado del tablero del local."""
from django.conf import settings
from django.db import transaction

from . import persistence
from .models import Order


class PreparationError(ValueError):
    pass


TRANSITIONS = {
    Order.Status.NEW: [(Order.Status.PREPARING, "Preparar pedido"), (Order.Status.CANCELLED, "Cancelar pedido")],
    Order.Status.PREPARING: [(Order.Status.READY, "Marcar listo"), (Order.Status.CANCELLED, "Cancelar pedido")],
    Order.Status.READY: [(Order.Status.COMPLETED, "Marcar entregado"), (Order.Status.CANCELLED, "Cancelar pedido")],
    Order.Status.COMPLETED: [],
    Order.Status.CANCELLED: [],
}


def owner_order_board(status, query, fulfillment, page_number, can_change):
    page, counts = persistence.owner_order_page(status, query, fulfillment, page_number)
    all_count = sum(counts.values())
    for order in page:
        latest_attempt = persistence.latest_attempt(order)
        order.payment_label = order.get_payment_status_display()
        if order.payment_status == 'paid' and not order.manual:
            order.payment_label = 'Pagado · Web'
        if (order.payment_status == "pending" and latest_attempt
                and latest_attempt.status == "pending" and latest_attempt.provider_status == "action_required"):
            order.payment_label = "Requiere reintento"
        order.transitions = TRANSITIONS[order.status] if can_change else []
        if ((settings.MP_ENABLED and not order.manual) or persistence.has_payment_attempts(order)) and order.payment_status != "paid":
            order.transitions = [(value, label) for value, label in order.transitions if value == "cancelled"]
    tabs = [{"value": "", "label": "Todos", "count": all_count}] + [
        {"value": value, "label": label, "count": counts.get(value, 0)}
        for value, label in Order.Status.choices
    ]
    return page, tabs


def change_preparation_status(pk, target, expected):
    with transaction.atomic():
        order = persistence.lock_order(pk)
        if ((settings.MP_ENABLED and not order.manual) or persistence.has_payment_attempts(order)) and order.payment_status != "paid" and target != "cancelled":
            raise PreparationError("El pago debe estar confirmado antes de preparar el pedido.")
        if expected != order.status:
            return order, False
        if target not in [value for value, label in TRANSITIONS[order.status]]:
            raise PreparationError("El cambio de estado no está permitido.")
        persistence.save_preparation_status(order, target)
        return order, True
