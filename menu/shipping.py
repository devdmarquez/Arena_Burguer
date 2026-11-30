"""Distancias en línea recta y cotizaciones firmadas; sin geocodificar domicilios."""
from decimal import Decimal
from math import asin, cos, isfinite, radians, sin, sqrt
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing


class ShippingError(ValueError):
    pass


MAX_DELIVERY_DISTANCE = 2500


def origin():
    lat, lon = float(settings.STORE_LATITUDE), float(settings.STORE_LONGITUDE)
    if not isfinite(lat) or not isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ShippingError("La ubicación del local no está configurada correctamente.")
    return lat, lon


def fee_for_distance(distance):
    value = Decimal(str(distance))
    if not value.is_finite() or value < 0:
        raise ShippingError("La distancia no es válida.")
    if value > MAX_DELIVERY_DISTANCE:
        return None
    if value <= 500:
        return 500
    if value < 1000:
        return 1000
    return 1750 if value < 2000 else 3500


def calculate(latitude, longitude):
    lat, lon = float(latitude), float(longitude)
    if not isfinite(lat) or not isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ShippingError("La ubicación de entrega no es válida.")
    store_lat, store_lon = origin()
    p1, p2 = radians(store_lat), radians(lat)
    a = sin(radians(lat - store_lat) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon - store_lon) / 2) ** 2
    distance = 6371008.8 * 2 * asin(sqrt(min(1, max(0, a))))
    return distance, fee_for_distance(distance)


def make_quote(address, latitude, longitude, locality=""):
    distance, fee = calculate(latitude, longitude)
    payload = {"address": address, "locality": locality, "latitude": str(latitude), "longitude": str(longitude),
               "origin": list(origin()), "distance": distance, "fee": fee}
    return {"distance_m": distance, "delivery_fee": fee,
            "shipping_quote": signing.dumps(payload, salt="delivery-quote", compress=True)}


def verify_quote(token, address, locality=""):
    try:
        quote = signing.loads(token, salt="delivery-quote", max_age=900)
    except signing.BadSignature as exc:
        raise ShippingError("El cálculo del envío venció o no es válido. Volvé a calcularlo.") from exc
    if quote["address"] != address or quote.get("locality") != locality or quote["origin"] != list(origin()):
        raise ShippingError("La dirección o la ubicación del local cambió. Volvé a calcular el envío.")
    distance, fee = calculate(quote["latitude"], quote["longitude"])
    if fee != quote["fee"]:
        raise ShippingError("La tarifa cambió. Volvé a calcular el envío.")
    return quote, distance, fee


def delivery_quote(session, address, locality, latitude, longitude):
    from .cart import summary

    result = make_quote(address, latitude, longitude, locality)
    if result['delivery_fee'] is not None:
        return result
    lines = ['Hola, buenas. Quería consultar por un pedido de Arena Burger:']
    for item in summary(session)['items']:
        if not item['available']:
            continue
        details = item['aderezo_names'] + item['extra_names']
        if item['notes']:
            details.append(item['notes'])
        description = f"- {item['qty']} × {item['name']}"
        lines.append(description + (f" ({', '.join(details)})" if details else ''))
    lines.append(f'Estoy a aproximadamente {result["distance_m"]:.1f} m del local. ¿Hacen envío hasta acá?')
    return {'distance_m': result['distance_m'], 'delivery_fee': None,
            'whatsapp_url': f'https://wa.me/{settings.WHATSAPP_NUMBER}?' + urlencode({'text': '\n'.join(lines)})}
