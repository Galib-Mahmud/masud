from django.core.management.base import BaseCommand
from django.conf import settings
from any_solution_api.models import District, ServiceOption


class Command(BaseCommand):
    help = 'Seed the database with default districts and service options'

    def handle(self, *args, **options):
        self.stdout.write('Seeding default districts...')
        for name in settings.DEFAULT_DISTRICTS:
            _, created = District.objects.get_or_create(
                name=name,
                defaults={'is_default': True}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  ✓ Added district: {name}'))
            else:
                self.stdout.write(f'  — Already exists: {name}')

        self.stdout.write('\nSeeding default service options...')
        for name in settings.DEFAULT_SERVICES:
            _, created = ServiceOption.objects.get_or_create(
                name=name,
                defaults={'is_default': True}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  ✓ Added service: {name}'))
            else:
                self.stdout.write(f'  — Already exists: {name}')

        self.stdout.write(self.style.SUCCESS('\n✅ Seeding complete!'))
