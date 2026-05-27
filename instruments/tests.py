from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from uuid import uuid4

from .models import User, Instrument, CalibrationPlan, AuditLog


class InstrumentCheckCalibrationDueTests(TestCase):
    """测试 Instrument.check_calibration_due 方法"""

    def setUp(self):
        self.today = timezone.now().date()

    def test_calibration_due_available_instrument_updates_status(self):
        """主路径：到期且状态为 available 的仪器更新为 calibration_due"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST001',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=self.today,
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertTrue(result)
        self.assertEqual(instrument.status, Instrument.STATUS_CALIBRATION_DUE)
        
        audit_log = AuditLog.objects.filter(
            action=AuditLog.ACTION_CALIBRATION_DUE,
            instrument=instrument
        ).first()
        self.assertIsNotNone(audit_log)
        self.assertIn('校准已到期', audit_log.description)

    def test_calibration_due_past_date_updates_status(self):
        """过去日期的到期仪器更新状态"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST002',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=self.today - timezone.timedelta(days=5),
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertTrue(result)
        self.assertEqual(instrument.status, Instrument.STATUS_CALIBRATION_DUE)

    def test_not_due_instrument_no_change(self):
        """失败路径：不到期的仪器不更新"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST003',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=self.today + timezone.timedelta(days=30),
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertFalse(result)
        self.assertEqual(instrument.status, Instrument.STATUS_AVAILABLE)

    def test_no_next_calibration_date_no_change(self):
        """失败路径：无 next_calibration_date 的仪器不更新"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST004',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=None,
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertFalse(result)
        self.assertEqual(instrument.status, Instrument.STATUS_AVAILABLE)

    def test_already_calibration_due_no_duplicate_update(self):
        """失败路径：已为 calibration_due 状态时不重复更新"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST005',
            status=Instrument.STATUS_CALIBRATION_DUE,
            next_calibration_date=self.today,
            calibration_interval_days=365
        )
        
        initial_updated_at = instrument.updated_at
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertTrue(result)
        self.assertEqual(instrument.status, Instrument.STATUS_CALIBRATION_DUE)
        self.assertEqual(instrument.updated_at, initial_updated_at)

    def test_in_use_instrument_due_no_status_change(self):
        """失败路径：in_use 状态的仪器到期不更新状态"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST006',
            status=Instrument.STATUS_IN_USE,
            next_calibration_date=self.today,
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertTrue(result)
        self.assertEqual(instrument.status, Instrument.STATUS_IN_USE)

    def test_maintenance_instrument_due_no_status_change(self):
        """失败路径：maintenance 状态的仪器到期不更新状态"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='TEST007',
            status=Instrument.STATUS_MAINTENANCE,
            next_calibration_date=self.today,
            calibration_interval_days=365
        )
        
        result = instrument.check_calibration_due()
        
        instrument.refresh_from_db()
        self.assertTrue(result)
        self.assertEqual(instrument.status, Instrument.STATUS_MAINTENANCE)


class CalibrationPlanViewSetCheckCalibrationDueTests(TestCase):
    """测试 CalibrationPlanViewSet.check_calibration_due 接口"""

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username='admin',
            password='admin123',
            role=User.ROLE_INSTRUMENT_ADMIN
        )
        self.lab_user = User.objects.create_user(
            username='labuser',
            password='lab123',
            role=User.ROLE_LAB_USER
        )
        self.today = timezone.now().date()

    def test_admin_check_calibration_due_returns_count(self):
        """主路径：管理员调用正确返回到期计数"""
        for i in range(3):
            Instrument.objects.create(
                name=f'到期仪器{i+1}',
                serial_number=f'DUE{i+1:03d}',
                status=Instrument.STATUS_AVAILABLE,
                next_calibration_date=self.today - timezone.timedelta(days=i),
                calibration_interval_days=365
            )
        
        Instrument.objects.create(
            name='未到期仪器',
            serial_number='NOTDUE001',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=self.today + timezone.timedelta(days=30),
            calibration_interval_days=365
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post('/api/calibration-plans/check_calibration_due/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('3', response.data['message'])
        
        due_instruments = Instrument.objects.filter(
            status=Instrument.STATUS_CALIBRATION_DUE
        )
        self.assertEqual(due_instruments.count(), 3)

    def test_non_admin_forbidden(self):
        """失败路径：非管理员用户被禁止"""
        self.client.force_authenticate(user=self.lab_user)
        response = self.client.post('/api/calibration-plans/check_calibration_due/')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_no_due_instruments_returns_zero(self):
        """失败路径：无到期仪器返回 0 计数"""
        Instrument.objects.create(
            name='未到期仪器',
            serial_number='NOTDUE002',
            status=Instrument.STATUS_AVAILABLE,
            next_calibration_date=self.today + timezone.timedelta(days=10),
            calibration_interval_days=365
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post('/api/calibration-plans/check_calibration_due/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('0', response.data['message'])
        
        instrument = Instrument.objects.get(serial_number='NOTDUE002')
        self.assertEqual(instrument.status, Instrument.STATUS_AVAILABLE)


class CalibrationPlanViewSetPerformCalibrationTests(TestCase):
    """测试 CalibrationPlanViewSet.perform_calibration 接口"""

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username='admin',
            password='admin123',
            role=User.ROLE_INSTRUMENT_ADMIN
        )
        self.lab_user = User.objects.create_user(
            username='labuser',
            password='lab123',
            role=User.ROLE_LAB_USER
        )
        self.today = timezone.now().date()

    def test_perform_calibration_successful(self):
        """主路径：执行校准成功，回填日期"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='PERF001',
            status=Instrument.STATUS_AVAILABLE,
            calibration_interval_days=365,
            last_calibration_date=self.today - timezone.timedelta(days=400),
            next_calibration_date=self.today - timezone.timedelta(days=35)
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today - timezone.timedelta(days=5),
            status=CalibrationPlan.STATUS_SCHEDULED
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            {
                'notes': '校准完成，一切正常',
                'certificate_number': 'CERT-2026-001'
            },
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        plan.refresh_from_db()
        instrument.refresh_from_db()
        
        self.assertEqual(plan.status, CalibrationPlan.STATUS_COMPLETED)
        self.assertEqual(plan.performed_date, self.today)
        self.assertEqual(plan.performed_by, self.admin_user)
        self.assertEqual(plan.notes, '校准完成，一切正常')
        self.assertEqual(plan.certificate_number, 'CERT-2026-001')
        
        self.assertEqual(instrument.last_calibration_date, self.today)
        expected_next = self.today + timezone.timedelta(days=365)
        self.assertEqual(instrument.next_calibration_date, expected_next)
        
        audit_log = AuditLog.objects.filter(
            action=AuditLog.ACTION_CALIBRATION_PERFORM,
            instrument=instrument
        ).first()
        self.assertIsNotNone(audit_log)
        self.assertIn('完成了仪器', audit_log.description)

    def test_perform_calibration_on_calibration_due_restores_available(self):
        """主路径：执行校准后 calibration_due 状态恢复为 available"""
        instrument = Instrument.objects.create(
            name='到期仪器',
            serial_number='PERF002',
            status=Instrument.STATUS_CALIBRATION_DUE,
            calibration_interval_days=365,
            next_calibration_date=self.today - timezone.timedelta(days=10)
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today,
            status=CalibrationPlan.STATUS_SCHEDULED
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            {'notes': '校准完成'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        instrument.refresh_from_db()
        self.assertEqual(instrument.status, Instrument.STATUS_AVAILABLE)

    def test_completed_plan_cannot_be_reperformed(self):
        """失败路径：已完成计划不能重复执行"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='PERF003',
            status=Instrument.STATUS_AVAILABLE,
            calibration_interval_days=365
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today - timezone.timedelta(days=10),
            performed_date=self.today - timezone.timedelta(days=5),
            performed_by=self.admin_user,
            status=CalibrationPlan.STATUS_COMPLETED
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            {'notes': '尝试重复执行'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('已完成', response.data['error'])

    def test_non_admin_forbidden_to_perform(self):
        """失败路径：非管理员用户被禁止执行校准"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='PERF004',
            status=Instrument.STATUS_AVAILABLE,
            calibration_interval_days=365
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today,
            status=CalibrationPlan.STATUS_SCHEDULED
        )
        
        self.client.force_authenticate(user=self.lab_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            {'notes': '测试'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_in_progress_plan_can_be_performed(self):
        """主路径：进行中的计划可以执行"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='PERF005',
            status=Instrument.STATUS_AVAILABLE,
            calibration_interval_days=180
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today,
            status=CalibrationPlan.STATUS_IN_PROGRESS
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            {'certificate_number': 'CERT-2026-002'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        plan.refresh_from_db()
        instrument.refresh_from_db()
        
        self.assertEqual(plan.status, CalibrationPlan.STATUS_COMPLETED)
        self.assertEqual(instrument.next_calibration_date, self.today + timezone.timedelta(days=180))

    def test_overdue_plan_can_be_performed(self):
        """主路径：逾期计划可以执行"""
        instrument = Instrument.objects.create(
            name='测试仪器',
            serial_number='PERF006',
            status=Instrument.STATUS_CALIBRATION_DUE,
            calibration_interval_days=90
        )
        plan = CalibrationPlan.objects.create(
            instrument=instrument,
            scheduled_date=self.today - timezone.timedelta(days=30),
            status=CalibrationPlan.STATUS_OVERDUE
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/calibration-plans/{plan.id}/perform_calibration/',
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        plan.refresh_from_db()
        instrument.refresh_from_db()
        
        self.assertEqual(plan.status, CalibrationPlan.STATUS_COMPLETED)
        self.assertEqual(instrument.status, Instrument.STATUS_AVAILABLE)
