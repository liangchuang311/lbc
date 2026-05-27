from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from instruments.models import Instrument, CalibrationPlan, AuditLog


class Command(BaseCommand):
    help = 'Setup test scenario: make an instrument calibration due for testing'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Reset all instruments to available status (for re-testing)',
        )
        parser.add_argument(
            '--instrument',
            type=str,
            default='GC-001',
            help='Serial number of the instrument to set as calibration due (default: GC-001)',
        )

    def handle(self, *args, **options):
        reset = options['reset']
        serial_number = options['instrument']
        
        if reset:
            self._reset_all_instruments()
        else:
            self._set_calibration_due(serial_number)
    
    def _reset_all_instruments(self):
        self.stdout.write('=== Resetting all instruments to available status ===')
        
        instruments = Instrument.objects.all()
        today = timezone.now().date()
        
        for instrument in instruments:
            instrument.status = Instrument.STATUS_AVAILABLE
            instrument.last_calibration_date = today - timedelta(days=30)
            instrument.next_calibration_date = today + timedelta(days=instrument.calibration_interval_days - 30)
            instrument.save()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'  - {instrument.name} ({instrument.serial_number}) reset to available'
                )
            )
        
        self.stdout.write(self.style.SUCCESS('All instruments reset successfully!'))
    
    def _set_calibration_due(self, serial_number):
        self.stdout.write(f'=== Setting instrument {serial_number} as calibration due ===')
        
        try:
            instrument = Instrument.objects.get(serial_number=serial_number)
        except Instrument.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(
                    f'Instrument with serial number {serial_number} not found!'
                )
            )
            self.stdout.write('Available instruments:')
            for inst in Instrument.objects.all():
                self.stdout.write(f'  - {inst.serial_number}: {inst.name}')
            return
        
        today = timezone.now().date()
        
        instrument.last_calibration_date = today - timedelta(days=instrument.calibration_interval_days + 1)
        instrument.next_calibration_date = today - timedelta(days=1)
        instrument.status = Instrument.STATUS_CALIBRATION_DUE
        instrument.save()
        
        AuditLog.objects.create(
            instrument=instrument,
            action=AuditLog.ACTION_CALIBRATION_DUE,
            description=f'[TEST SCENARIO] 仪器 {instrument.name} 被设置为校准到期状态，用于测试'
        )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Instrument {instrument.name} ({instrument.serial_number}) is now CALIBRATION_DUE'
            )
        )
        self.stdout.write(f'  - Last calibration: {instrument.last_calibration_date}')
        self.stdout.write(f'  - Next calibration (due): {instrument.next_calibration_date}')
        self.stdout.write(f'  - Current status: {instrument.get_status_display()}')
        
        self.stdout.write('')
        self.stdout.write('Now you can test:')
        self.stdout.write('  1. Try to create a reservation for this instrument - it should be rejected')
        self.stdout.write('  2. Admin can perform calibration to restore availability')
