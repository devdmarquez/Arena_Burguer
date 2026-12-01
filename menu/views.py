from django.conf import settings
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
import json
from hashlib import sha256
from uuid import uuid4
from django.urls import reverse
from .forms import CheckoutForm, DeliveryQuoteForm
from .shipping import MAX_DELIVERY_DISTANCE, delivery_quote, origin

from .cart import CartError, summary, update_cart
from .carousel import featured_burgers
from .orders import CheckoutError, place_order, resolve_checkout
from .storefront import theme_context
from . import persistence

from .models import Product


@ensure_csrf_cookie
def index(request):
    if not request.session.get("checkout_token"):
        request.session["checkout_token"] = str(uuid4())
    burgers = persistence.burgers()
    aderezos = persistence.aderezos()
    extras = persistence.extras()
    products = persistence.products()
    product_groups = [
        {"id": "papas", "label": "Papas", "title": "Papas y acompañamientos",
         "description": "Algo más para compartir o sumar a tu hamburguesa.",
         "items": [p for p in products if p.category == Product.Category.SIDE]},
        {"id": "bebidas", "label": "Bebidas", "title": "Bebidas",
         "description": "Elegí con qué acompañar tu pedido.",
         "items": [p for p in products if p.category == Product.Category.DRINK]},
    ]
    product_groups = [group for group in product_groups if group["items"]]

    # Datos que usa el JavaScript del pedido (se inyectan con json_script)
    data = {
        "burgers": {
            str(b.id): {"id": b.id, "name": b.name, "desc": b.description, "price": b.sale_price,
                        "original_price": b.price, "discount_percent": b.discount_percent if b.has_discount else 0}
            for b in burgers
        },
        "aderezos": [{"id": a.pk, "name": a.name} for a in aderezos],
        "extras": [{"id": e.pk, "name": e.name, "price": e.sale_price,
                    "original_price": e.price, "discount_percent": e.discount_percent if e.has_discount else 0} for e in extras],
        "cart": summary(request.session),
        "shipping": {"origin": origin(), "max_distance": MAX_DELIVERY_DISTANCE,
                     "address": settings.STORE_ADDRESS, "quote_url": reverse('delivery_quote')},
        "payments_enabled": settings.MP_ENABLED,
    }
    script = settings.BASE_DIR / "menu" / "static" / "menu" / "app.js"
    motion = settings.BASE_DIR / "menu" / "static" / "menu" / "motion.css"
    storefront = script.parent
    app_version = sha256(script.read_bytes() + motion.read_bytes()
                         + (storefront / 'storefront.css').read_bytes()
                         + (storefront / 'carousel.js').read_bytes()
                         + (storefront / 'tailwind.min.css').read_bytes()).hexdigest()[:12]
    return render(request, "menu/index.html", {
        **theme_context(),
        "burgers": burgers, "products": products, "product_groups": product_groups,
        "data": data, "app_version": app_version,
        "whatsapp_number": settings.WHATSAPP_NUMBER,
        "carousel_burgers": featured_burgers(burgers),
        "team_photo": next(iter(persistence.about_photos()), None),
    })


@require_http_methods(["GET"])
def about(request):
    motion = settings.BASE_DIR / "menu" / "static" / "menu" / "motion.css"
    return render(request, "menu/about.html", {
        **theme_context(),
        "about_photos": persistence.about_photos(),
        "whatsapp_number": settings.WHATSAPP_NUMBER,
        "store_address": settings.STORE_ADDRESS,
        "app_version": sha256(motion.read_bytes()).hexdigest()[:12],
    })


@require_http_methods(["GET", "POST"])
def cart(request):
    if request.method == "GET":
        return JsonResponse(summary(request.session))
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise CartError("El pedido no es válido.")
        return JsonResponse(update_cart(request.session, data))
    except (CartError, ValueError, UnicodeDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)


def order_response(order):
    return JsonResponse({"number": order.pk, "products_total": order.products_total,
                         "delivery_fee": order.delivery_fee, "total": order.total,
                         "payment_status": order.payment_status,
                         "payment_start_url": reverse("payment_start", args=[order.checkout_token]) if settings.MP_ENABLED else None})


@require_http_methods(["POST"])
def quote_delivery(request):
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
        form = DeliveryQuoteForm(data)
        if not form.is_valid():
            return JsonResponse({'error': 'Completá la dirección y la localidad y marcá un punto válido.'}, status=400)
        return JsonResponse(delivery_quote(request.session, **form.cleaned_data))
    except ValueError:
        return JsonResponse({'error': 'No se pudo calcular el envío.'}, status=400)


@require_http_methods(["POST"])
def checkout(request):
    if settings.MP_ENABLED:
        from .mercadopago import check_config, PaymentError
        try:
            check_config()
        except PaymentError as exc:
            return JsonResponse({"error": str(exc)}, status=503)
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Los datos no son válidos."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Los datos no son válidos."}, status=400)
    try:
        token, existing = resolve_checkout(request.session, data)
        if existing:
            return order_response(existing)
        form = CheckoutForm(data)
        if not form.is_valid():
            return JsonResponse({"error": "Revisá los datos del pedido.", "fields": form.errors}, status=400)
        order = place_order(request.session, token, form.cleaned_data, data.get('products_total'))
    except CheckoutError as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    return order_response(order)
