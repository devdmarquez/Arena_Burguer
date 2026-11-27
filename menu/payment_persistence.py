"""Acceso a los pedidos y cobros para el flujo de pagos."""
from .models import PaymentAttempt


def find_attempt(pk):
    return PaymentAttempt.objects.select_related('order').filter(pk=pk).first()


def find_provider_attempt(provider_id):
    return PaymentAttempt.objects.filter(provider_order_id__iexact=provider_id).first()


def latest_attempt(order):
    return order.payment_attempts.first()


def create_attempt(order, environment):
    return PaymentAttempt.objects.create(order=order, amount=order.total, environment=environment)


def lock_attempt_with_order(pk):
    return PaymentAttempt.objects.select_for_update().select_related('order').get(pk=pk)


def lock_attempt(pk):
    return PaymentAttempt.objects.select_for_update().get(pk=pk)


def order_items(order):
    return order.items.all()


def save_checkout(attempt, provider_id, link, status):
    attempt.provider_order_id = provider_id
    attempt.checkout_url = link
    attempt.status = status
    attempt.save(update_fields=['provider_order_id', 'checkout_url', 'status', 'updated_at'])


def save_attempt_status(attempt, status, provider_status, updated):
    attempt.status = status
    attempt.provider_status = provider_status
    attempt.provider_updated_at = updated
    attempt.save(update_fields=['status', 'provider_status', 'provider_updated_at', 'updated_at'])


def attempt_statuses(order):
    return list(order.payment_attempts.values_list('status', flat=True))


def save_order_payment_status(order, status):
    order.payment_status = status
    order.save(update_fields=['payment_status'])


def reload_order(attempt):
    order = attempt.order
    order.refresh_from_db()
    return order
