from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Expire overdue orders (stock back, wallet refund once). Same code as the Celery job.'

    def handle(self, *args, **options):
        from api.tasks import expire_orders_and_handle_refund
        count = expire_orders_and_handle_refund()
        self.stdout.write(self.style.SUCCESS(f'Expired {count} orders.'))
