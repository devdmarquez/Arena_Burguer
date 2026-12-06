from . import persistence


def theme_context():
    holiday = persistence.holiday_enabled()
    return {
        "holiday_enabled": holiday,
        "store_logo": "menu/logo-navidad.png" if holiday else "menu/logo.jpeg",
        "store_logo_small": "menu/logo-navidad-96.webp" if holiday else "menu/logo-96.webp",
        "store_logo_large": "menu/logo-navidad-640.webp" if holiday else "menu/logo-640.webp",
    }
