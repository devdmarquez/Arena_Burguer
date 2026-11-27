"""Selección de las hamburguesas destacadas en la portada."""


def featured_burgers(burgers):
    selected = (
        burger for burger in burgers
        if burger.carousel_enabled and (not burger.carousel_offer_only or burger.has_discount)
    )
    return sorted(selected, key=lambda burger: (burger.carousel_order, burger.pk))
