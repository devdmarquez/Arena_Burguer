from django.test import TestCase
from django.urls import reverse

from .models import Burger


class CarouselTests(TestCase):
    def test_selected_burgers_use_carousel_order_and_current_discount(self):
        def burger(name, **fields):
            return Burger.objects.create(name=name, price=8000, **fields)

        later = burger('Destacada', carousel_enabled=True, carousel_order=20)
        offer = burger('Oferta', carousel_enabled=True, carousel_offer_only=True,
                       carousel_order=10, discount_active=True, discount_percent=25)
        burger('Sin seleccionar', discount_active=True, discount_percent=20)
        burger('Sin stock', carousel_enabled=True, available=False)

        page = self.client.get(reverse('index'))
        self.assertEqual(page.context['carousel_burgers'], [offer, later])
        self.assertContains(page, '25% de descuento')
        self.assertContains(page, 'arena-slide-team')

        offer.discount_active = False
        offer.save(update_fields=['discount_active'])
        self.assertEqual(self.client.get(reverse('index')).context['carousel_burgers'], [later])
