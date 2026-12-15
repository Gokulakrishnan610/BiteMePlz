import os
import shutil

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand

from api.models import Banner

SEED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'seed_assets', 'banners')
STARTERS = [
    ('REC Food', 'Campus canteens & shops, one tap away — pay by wallet or UPI and skip the queue.', 'rec-food', ''),
    ('Deals every day', 'Offers apply automatically at checkout — or use a coupon code.', 'deals', '/'),
    ('Hot food, tracked live', 'Made-to-order food: watch every step and get told when it is ready.', 'live', '/'),
]


class Command(BaseCommand):
    help = 'Add the 3 starter home-page banners (only when there are no banners yet).'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Add them even if banners already exist')

    def handle(self, *args, force=False, **kwargs):
        if Banner.objects.exists() and not force:
            self.stdout.write('Banners already exist; nothing added (use --force to add the starters anyway).')
            return
        dest = os.path.join(settings.MEDIA_ROOT, 'banners')
        os.makedirs(dest, exist_ok=True)
        for i, (title, subtitle, name, link) in enumerate(STARTERS, start=1):
            for kind in ('desktop', 'mobile'):
                shutil.copyfile(os.path.join(SEED, f'{name}-{kind}.jpg'), os.path.join(dest, f'{name}-{kind}.jpg'))
            Banner.objects.create(title=title, subtitle=subtitle, image=f'/media/banners/{name}-desktop.jpg',
                                  mobile_image=f'/media/banners/{name}-mobile.jpg', link_url=link, sort_order=i * 10)
            self.stdout.write(f'added banner: {title}')
        cache.delete('banners:live:v1')
