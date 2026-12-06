from django.core.management.base import BaseCommand

from menu.images import prepare_previews
from menu.models import AboutPhoto, Burger, Product


class Command(BaseCommand):
    help = "Genera los tamaños de presentación para las fotos existentes."

    def handle(self, *args, **options):
        for model in (Burger, Product, AboutPhoto):
            for item in model.objects.exclude(photo="").only("photo").iterator():
                prepare_previews(item.photo, model.preview_widths)
