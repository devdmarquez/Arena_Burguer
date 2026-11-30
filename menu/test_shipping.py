import json
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse

from .models import Burger, Order
from .shipping import ShippingError, calculate, fee_for_distance, make_quote, verify_quote


class ShippingMathTests(SimpleTestCase):
    def test_bands_and_radius(self):
        for distance, expected in [(0, 500), (500, 500), (500.001, 1000), (999.9, 1000),
                                   (1000, 1750), (1999.99, 1750), (2000, 3500), (2500, 3500)]:
            self.assertEqual(fee_for_distance(distance), expected)
        self.assertIsNone(fee_for_distance(2500.001))
        for distance in (-1, float("nan"), float("inf")):
            with self.assertRaises(ShippingError):
                fee_for_distance(distance)

    def test_straight_line_distance_and_coordinates(self):
        distance, fee = calculate(-34.4994162, -58.6702835)
        self.assertAlmostEqual(distance, 111.2, delta=.2)
        self.assertEqual(fee, 500)
        for point in ((91, 0), (0, 181), (float("nan"), 0)):
            with self.assertRaises(ShippingError):
                calculate(*point)

    def test_quote_tampering_expiry_and_address_changes(self):
        quote = make_quote("Calle 123", "-34.4994162", "-58.6702835")["shipping_quote"]
        self.assertEqual(verify_quote(quote, "Calle 123")[2], 500)
        for token, address in ((quote + "bad", "Calle 123"), (quote, "Otra calle 123")):
            with self.assertRaises(ShippingError):
                verify_quote(token, address)
        import time
        with patch("django.core.signing.time.time", return_value=time.time() + 1000):
            with self.assertRaises(ShippingError):
                verify_quote(quote, "Calle 123")
        with override_settings(STORE_LATITUDE="-34.4980"):
            with self.assertRaises(ShippingError):
                verify_quote(quote, "Calle 123")


class ShippingCheckoutTests(TestCase):
    def setUp(self):
        burger = Burger.objects.create(name="Envio prueba", description="Carne", price=8000)
        cart = self.client.post(reverse("cart"), json.dumps({"action": "add", "burger_id": burger.pk, "qty": 1}), content_type="application/json").json()
        self.order_data = {"name": "Cliente", "phone": "1155551234", "fulfillment": "delivery",
                           "address": "Calle 123", "locality": "Sourdeaux", "products_total": 8000, "checkout_token": cart["checkout_token"]}

    def quote(self, latitude):
        return self.client.post(reverse("delivery_quote"), {
            "address": "Calle 123", "locality": "Sourdeaux",
            "latitude": latitude, "longitude": "-58.6702835",
        }, content_type="application/json").json()

    def test_signed_fee_and_point_are_authoritative(self):
        quote = self.quote("-34.4994162")
        response = self.client.post(reverse("checkout"), {**self.order_data,
            "delivery_fee": 1, "shipping_quote": quote["shipping_quote"]}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        order = Order.objects.get(pk=response.json()["number"])
        self.assertEqual(order.delivery_fee, 500)
        self.assertEqual(order.total, 8500)
        self.assertEqual(order.delivery_distance_m, 111)

    def test_out_of_range_opens_whatsapp_and_cannot_create_order(self):
        quote = self.quote("-34.4700000")
        self.assertIsNone(quote["delivery_fee"])
        self.assertIn("wa.me", quote["whatsapp_url"])
        self.assertIn("Envio+prueba", quote["whatsapp_url"])
        signed = make_quote("Calle 123", "-34.4700000", "-58.6702835", "Sourdeaux")
        for token in ("", signed["shipping_quote"]):
            response = self.client.post(reverse("checkout"), {**self.order_data,
                "shipping_quote": token}, content_type="application/json")
            self.assertEqual(response.status_code, 409)
        self.assertFalse(Order.objects.exists())

    def test_missing_locality_cannot_create_delivery_order(self):
        response = self.client.post(reverse("checkout"), json.dumps({**self.order_data, "locality": " "}), content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_pickup_remains_free_and_clears_delivery_fields(self):
        response = self.client.post(reverse("checkout"), json.dumps({**self.order_data, "fulfillment": "pickup"}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        order = Order.objects.get(pk=response.json()["number"])
        self.assertEqual(order.delivery_fee, 0)
        self.assertEqual(order.total, 8000)
        self.assertEqual(order.address, '')
        self.assertEqual(order.locality, '')
