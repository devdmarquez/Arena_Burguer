from . import persistence


def theme_context():
    holiday = persistence.holiday_enabled()
    return {
        "holiday_enabled": holiday,
        "store_logo": "menu/logo-navidad.png" if holiday else "menu/logo.jpeg",
        "store_logo_type": "image/png" if holiday else "image/jpeg",
    }
