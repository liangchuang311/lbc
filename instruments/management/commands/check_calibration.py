from django.core.management.base import BaseCommand
from django.utils import timezone
from instruments.models import Instrument, AuditLog


class Command(BaseCommand):
    help = 'Check all instruments for calibration due dates and update status if needed'

    def handle(self, *args, **options):
        self.stdout.write(f'Checking calibration status at {timezone.now()}...')

        instruments = Instrument.objects.all()
        due_count = 0

        for instrument in instruments:
            if instrument.check_calibration_due():
                due_count += 1
                self.stdout.write(
                    self.style.WARNING(
                        f'Instrument {instrument.name} ({instrument.serial_number}) is now CALIBRATION_DUE'
                    )
                )
            else:
                self.stdout.write(
                    f'Instrument {instrument.name} ({instrument.serial_number}) status: {instrument.get_status_display()}'
                )

        if due_count > 0:
            self.stdout.write(
                self.style.WARNING(
                    f'Found {due_count} instrument(s) that are now calibration due.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    'No instruments are currently calibration due.'
                )
            )
