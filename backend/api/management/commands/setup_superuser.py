from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
import os


class Command(BaseCommand):
    help = 'Create superuser from environment variables if it does not exist'

    def handle(self, *args, **options):
        User = get_user_model()
        email = os.environ.get('DJANGO_SUPERUSER_EMAIL', '').strip().lower()
        password = os.environ.get('DJANGO_SUPERUSER_PASSWORD', '')
        name = os.environ.get('DJANGO_SUPERUSER_NAME', 'Admin')
        # No built-in default account: a known email/password would be a backdoor.
        if not email or len(password) < 12:
            self.stdout.write(self.style.WARNING(
                'DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD (12+ chars) not set, skipping.'))
            return

        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f'Superuser {email} already exists, skipping.'))
            return

        User.objects.create_superuser(
            username=email,
            email=email,
            password=password,
            name=name,
            role='admin',
            is_verified=True,
        )
        self.stdout.write(self.style.SUCCESS(f'Superuser {email} created successfully.'))
