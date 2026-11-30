from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Burger, Order, PaymentAttempt


class ManualOrderTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(username='manual-owner', password='test-only')
        self.burger = Burger.objects.create(name='Clásica manual', price=8000)
        self.url = reverse('owner_manual_order')

    @override_settings(MP_ENABLED=True)
    def test_manual_delivery_can_be_prepared_and_paid_without_online_attempt(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.url), 'Agregar otro producto')
        payload = {'token': str(uuid4()), 'name': 'Cliente', 'phone': '1155551234',
                   'fulfillment': 'delivery', 'address': 'Calle 123', 'locality': 'Sourdeaux', 'delivery_fee': 1300,
                   'form-TOTAL_FORMS': 1, 'form-INITIAL_FORMS': 0,
                   'form-0-product': f'burger:{self.burger.pk}', 'form-0-qty': 2,
                   'form-0-notes': 'Sin cebolla'}
        for _ in range(2):
            self.assertRedirects(self.client.post(self.url, payload), reverse('owner_orders'))
        order = Order.objects.get()
        self.assertTrue(order.manual)
        self.assertEqual(order.total, 17300)
        self.assertEqual(order.items.get().notes, 'Sin cebolla')
        self.assertEqual(order.payment_status, 'pending')
        self.assertRedirects(self.client.post(reverse('owner_order_status', args=[order.pk]),
                             {'expected_status': 'new', 'status': 'preparing'}), reverse('owner_orders'))
        self.assertRedirects(self.client.post(reverse('owner_manual_payment', args=[order.pk])), reverse('owner_orders'))
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'paid')
        self.assertFalse(PaymentAttempt.objects.exists())

    def test_online_order_cannot_be_marked_paid_manually(self):
        self.client.force_login(self.owner)
        order = Order.objects.create(customer_name='Cliente', phone='1155551234', fulfillment='pickup', products_total=8000)
        response = self.client.post(reverse('owner_manual_payment', args=[order.pk]))
        self.assertEqual(response.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'pending')
