from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from instruments.models import User, Instrument, CalibrationPlan, AuditLog


class Command(BaseCommand):
    help = 'Seed the database with initial data: users, instruments, and calibration plans'

    def handle(self, *args, **options):
        self.stdout.write('Seeding data...')

        self._create_users()
        self._create_instruments()
        self._create_calibration_plans()

        self.stdout.write(self.style.SUCCESS('Successfully seeded the database!'))

    def _create_users(self):
        lab_user, created = User.objects.get_or_create(
            username='lab_user',
            defaults={
                'email': 'lab_user@example.com',
                'role': User.ROLE_LAB_USER,
                'department': 'QC实验室',
                'first_name': '实验',
                'last_name': '员',
                'is_active': True,
                'is_staff': False,
            }
        )
        if created:
            lab_user.set_password('lab123')
            lab_user.save()
            self.stdout.write(f'Created lab user: lab_user / lab123')
        else:
            self.stdout.write(f'Lab user already exists: lab_user')

        admin_user, created = User.objects.get_or_create(
            username='instrument_admin',
            defaults={
                'email': 'instrument_admin@example.com',
                'role': User.ROLE_INSTRUMENT_ADMIN,
                'department': '仪器管理组',
                'first_name': '仪器',
                'last_name': '管理员',
                'is_active': True,
                'is_staff': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(f'Created instrument admin: instrument_admin / admin123')
        else:
            self.stdout.write(f'Instrument admin already exists: instrument_admin')

    def _create_instruments(self):
        today = timezone.now().date()
        
        hplc, created = Instrument.objects.get_or_create(
            serial_number='HPLC-001',
            defaults={
                'name': '高效液相色谱仪 (HPLC)',
                'model': 'Agilent 1260 Infinity II',
                'manufacturer': 'Agilent Technologies',
                'status': Instrument.STATUS_AVAILABLE,
                'description': '用于药品含量测定、杂质检测等QC分析',
                'location': 'QC实验室-A区',
                'calibration_interval_days': 180,
                'last_calibration_date': today - timedelta(days=90),
                'next_calibration_date': today + timedelta(days=90),
            }
        )
        if created:
            self.stdout.write(f'Created instrument: {hplc.name}')
        else:
            self.stdout.write(f'Instrument already exists: {hplc.name}')

        gc, created = Instrument.objects.get_or_create(
            serial_number='GC-001',
            defaults={
                'name': '气相色谱仪 (GC)',
                'model': 'Shimadzu GC-2030',
                'manufacturer': 'Shimadzu',
                'status': Instrument.STATUS_AVAILABLE,
                'description': '用于残留溶剂检测、挥发性成分分析',
                'location': 'QC实验室-B区',
                'calibration_interval_days': 365,
                'last_calibration_date': today - timedelta(days=360),
                'next_calibration_date': today + timedelta(days=5),
            }
        )
        if created:
            self.stdout.write(f'Created instrument: {gc.name}')
        else:
            self.stdout.write(f'Instrument already exists: {gc.name}')

    def _create_calibration_plans(self):
        instruments = Instrument.objects.all()
        admin_user = User.objects.filter(role=User.ROLE_INSTRUMENT_ADMIN).first()
        
        for instrument in instruments:
            if instrument.next_calibration_date:
                plan, created = CalibrationPlan.objects.get_or_create(
                    instrument=instrument,
                    scheduled_date=instrument.next_calibration_date,
                    status=CalibrationPlan.STATUS_SCHEDULED,
                    defaults={
                        'notes': f'{instrument.name} 定期校准计划',
                    }
                )
                if created:
                    self.stdout.write(f'Created calibration plan for {instrument.name}')
                else:
                    self.stdout.write(f'Calibration plan already exists for {instrument.name}')

        self.stdout.write(f'Initial data setup complete.')
        self.stdout.write(f'Test accounts:')
        self.stdout.write(f'  - Lab User: lab_user / lab123')
        self.stdout.write(f'  - Instrument Admin: instrument_admin / admin123')
