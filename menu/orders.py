"""Reglas para registrar pedidos desde el carrito."""
from uuid import uuid4

from django.db import transaction

from . import persistence
from .cart import normalize, summary
from .models import Order
from .shipping import ShippingError, verify_quote


class CheckoutError(ValueError):
    pass


def resolve_checkout(session, data):
    token = data.get("checkout_token")
    allowed = [session.get("checkout_token"), session.get("last_order_token")]
    if not isinstance(token, str) or not token or token not in allowed:
        raise CheckoutError("El carrito cambió. Volvé a revisarlo.")
    return token, persistence.find_order(token)


def place_order(session, token, customer, expected_total):
    fee = 0
    if customer['fulfillment'] == Order.Fulfillment.DELIVERY:
        try:
            location, distance, fee = verify_quote(customer['shipping_quote'], customer['address'], customer['locality'])
        except ShippingError as exc:
            raise CheckoutError(str(exc)) from exc
        if fee is None:
            raise CheckoutError('El domicilio está fuera de cobertura. Consultá por WhatsApp.')
        customer = {**customer, 'delivery_latitude': location['latitude'],
                    'delivery_longitude': location['longitude'], 'delivery_distance_m': round(distance)}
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


def manual_catalog():
    return {
        'product': [('', 'Elegí un producto'), *[
            (f'{kind}:{item.pk}', f"{item.name} · $" + f'{item.sale_price:,}'.replace(',', '.'))
            for kind, items in (('burger', persistence.burgers()), ('product', persistence.products()))
            for item in items
        ]],
        'aderezos': [(str(item.pk), item.name) for item in persistence.aderezos()],
        'extras': [(str(item.pk), f'{item.name} (+${item.sale_price})') for item in persistence.extras()],
    }


def place_manual_order(customer, rows):
    token = customer['token']
    with transaction.atomic():
        persistence.lock_catalog()
        existing = persistence.find_order(token)
        if existing:
            if not existing.manual:
                raise CheckoutError('El identificador ya está en uso. Abrí un formulario nuevo.')
            return existing
        items = {}
        notes = {}
        for index, row in enumerate(rows):
            kind, pk = row['product'].split(':', 1)
            items[str(index)] = normalize({
                'product_type': kind,
                'product_id' if kind == 'product' else 'burger_id': int(pk),
                'qty': row['qty'], 'notes': row['notes'],
                'aderezos': [int(pk) for pk in row['aderezos']],
                'extras': [int(pk) for pk in row['extras']],
            })
            notes[str(index)] = row['notes']
        current = summary({'cart': items})
        if not current['can_continue']:
            raise CheckoutError('Agregá al menos un producto disponible.')
        for item in current['items']:
            item['notes'] = notes[item['id']]
        fee = customer['delivery_fee'] if customer['fulfillment'] == Order.Fulfillment.DELIVERY else 0
        return persistence.save_order(token, customer, fee, current['total'], current['items'],
                                      manual=True, payment_status='paid' if customer['paid'] else 'pending')


def confirm_manual_payment(pk):
    with transaction.atomic():
        order = persistence.lock_order(pk)
        if not order.manual or persistence.has_payment_attempts(order) or order.status == Order.Status.CANCELLED:
            raise CheckoutError('Este pedido no admite registrar un pago manual.')
        if order.payment_status == 'pending':
            persistence.save_manual_payment(order)
        elif order.payment_status != 'paid':
            raise CheckoutError('Este pedido no admite registrar un pago manual.')
        return order
