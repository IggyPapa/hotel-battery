from django.core.management.base import BaseCommand
from dispatch.engine import run_dispatch


class Command(BaseCommand):
    help = 'Run the battery dispatch simulation and populate DispatchInterval table'

    def handle(self, *args, **options):
        self.stdout.write('Running dispatch simulation...')
        run_dispatch()
        self.stdout.write(self.style.SUCCESS('Done. DispatchInterval table populated.'))