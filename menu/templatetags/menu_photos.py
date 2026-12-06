from django import template

from menu.images import preview_name

register = template.Library()


@register.simple_tag
def photo_sources(photo, *widths):
    sources = []
    for width in widths:
        name = preview_name(photo, width)
        if photo.storage.exists(name):
            sources.append(f"{photo.storage.url(name)} {width}w")
    return ", ".join(sources)
