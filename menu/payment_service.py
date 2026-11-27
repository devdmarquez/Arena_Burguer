"""Operaciones de pago que usan las vistas."""
from . import payment_persistence, persistence
from .mercadopago import sync_payment


def find_checkout_order(token):
    return persistence.find_order(token)


def find_checkout_attempt(attempt_id):
    return payment_persistence.find_attempt(attempt_id)


def reload_payment_order(attempt):
    return payment_persistence.reload_order(attempt)


def sync_notification(provider_id):
    attempt = payment_persistence.find_provider_attempt(provider_id)
    if attempt is not None:
        sync_payment(attempt)
