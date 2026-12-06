"""Carrito en sesión. Los precios siempre se consultan en la base."""
from uuid import uuid4

from . import persistence
from .images import preview_url


class CartError(ValueError):
    pass


def quantity(value):
    if type(value) is not int or not 1 <= value <= 99:
        raise CartError("La cantidad debe estar entre 1 y 99.")
    return value


def selection(available, ids):
    if not isinstance(ids, list) or any(type(pk) is not int for pk in ids):
        raise CartError("La selección no es válida.")
    keys = sorted(set(ids))
    if any(key not in available for key in keys):
        raise CartError("Un aderezo o extra ya no está disponible. Revisá tu selección.")
    return keys


def normalize(data, catalog=None):
    if catalog is None:
        catalog = persistence.cart_catalog([data])
    if data.get("product_type") == "product":
        if type(data.get("product_id")) is not int:
            raise CartError("Elegí un producto válido.")
        product = catalog["products"].get(data["product_id"])
        if product is None:
            raise CartError("Este producto ya no está disponible o no tiene precio.")
        if data.get("aderezos") or data.get("extras"):
            raise CartError("Los aderezos y extras se eligen para las hamburguesas.")
        return {"product_type": "product", "product_id": product.pk, "burger_id": None,
                "qty": quantity(data.get("qty")), "aderezos": [], "extras": [], "notes": ""}
    if data.get("product_type", "burger") != "burger":
        raise CartError("El tipo de producto no es válido.")
    if type(data.get("burger_id")) is not int:
        raise CartError("Elegí una hamburguesa válida.")
    burger = catalog["burgers"].get(data["burger_id"])
    if burger is None:
        raise CartError("Esta hamburguesa ya no está disponible.")
    aderezos = selection(catalog["aderezos"], data.get("aderezos", []))
    extras = selection(catalog["extras"], data.get("extras", []))
    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 500:
        raise CartError("Las aclaraciones deben tener hasta 500 caracteres.")
    return {
        "burger_id": burger.pk,
        "qty": quantity(data.get("qty")),
        "aderezos": aderezos,
        "extras": extras,
        "notes": notes.strip(),
    }


def summary(session):
    items = []
    stored_items = session.get("cart", {})
    catalog = persistence.cart_catalog(stored_items.values())
    for key, stored in stored_items.items():
        try:
            data = normalize(stored, catalog)
        except CartError as exc:
            items.append({"id": key, "qty": stored["qty"], "available": False,
                          "error": str(exc), "name": "Producto no disponible"})
            continue
        is_product = data.get("product_type") == "product"
        product = catalog["products"][data["product_id"]] if is_product else catalog["burgers"][data["burger_id"]]
        extras = [catalog["extras"][pk] for pk in data["extras"]]
        price = product.sale_price + sum(e.sale_price for e in extras)
        items.append({**data, "product_type": "product" if is_product else "burger", "id": key, "available": True, "name": product.name,
                      "aderezo_names": [catalog["aderezos"][pk].name for pk in data["aderezos"]],
                      "extra_names": [e.name for e in extras],
                      "extra_details": [{"name": e.name, "price": e.sale_price} for e in extras],
                      "unit_price": price, "subtotal": price * data["qty"]})
    included = [item["product_id"] for item in items if item.get("product_type") == "product"]
    suggestions = persistence.suggested_products(included)
    return {"items": items, "checkout_token": session.get("checkout_token"),
            "suggestions": [{"id": p.pk, "name": p.name, "description": p.description,
                             "category": p.get_category_display(), "price": p.sale_price,
                             "original_price": p.price, "discount_percent": p.discount_percent if p.has_discount else 0,
                             "photo": preview_url(p.photo, 256) if p.photo else ""} for p in suggestions],
            "count": sum(i["qty"] for i in items),
            "total": sum(i.get("subtotal", 0) for i in items),
            "can_continue": bool(items) and all(i["available"] for i in items)}


def update_cart(session, data):
    items = dict(session.get("cart", {}))
    action = data.get("action")
    if action == "add":
        item = normalize(data)
        if len(items) >= 50:
            raise CartError("El carrito admite hasta 50 renglones.")
        items[uuid4().hex] = item
    elif action in ("quantity", "remove"):
        key = data.get("id")
        if not isinstance(key, str) or key not in items:
            raise CartError("El producto ya no está en el carrito.")
        if action == "remove":
            del items[key]
        else:
            items[key] = normalize({**items[key], "qty": quantity(data.get("qty"))})
    elif action == "clear":
        items = {}
    else:
        raise CartError("La acción no es válida.")
    session["cart"] = items
    session["checkout_token"] = str(uuid4())
    return summary(session)
