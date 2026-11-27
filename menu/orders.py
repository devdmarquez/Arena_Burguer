"""Reglas para registrar pedidos desde el carrito."""
from uuid import uuid4

from django.conf import settings
from django.db import transaction

from . import persistence
from .cart import summary
from .models import Order


class CheckoutError(ValueError):
    pass


def resolve_checkout(session, data):
    token = data.get("checkout_token")
    allowed = [session.get("checkout_token"), session.get("last_order_token")]
    if not isinstance(token, str) or not token or token not in allowed:
        raise CheckoutError("El carrito cambió. Volvé a revisarlo.")
    return token, persistence.find_order(token)


def place_order(session, token, customer, expected_total):
    fee = settings.DELIVERY_FIXED_FEE if customer["fulfillment"] == Order.Fulfillment.DELIVERY else 0
    with transaction.atomic():
        persistence.lock_catalog()
        current = summary(session)
        if not current["can_continue"]:
            raise CheckoutError("El carrito está vacío o tiene productos no disponibles.")
        if type(expected_total) is not int or expected_total != current["total"]:
            raise CheckoutError("Los precios cambiaron. Volvé al carrito para revisar el total.")
        order = persistence.save_order(token, customer, fee, current["total"], current["items"])
    session["cart"] = {}
    session["last_order_token"] = token
    session["checkout_token"] = str(uuid4())
    return order
