import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.db import transaction


class User(AbstractUser):
    ROLE_LAB_USER = 'lab_user'
    ROLE_INSTRUMENT_ADMIN = 'instrument_admin'
    
    ROLE_CHOICES = [
        (ROLE_LAB_USER, '实验员'),
        (ROLE_INSTRUMENT_ADMIN, '仪器管理员'),
    ]
    
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_LAB_USER
    )
    department = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'user'
        verbose_name = '用户'
        verbose_name_plural = '用户'
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class Instrument(models.Model):
    STATUS_AVAILABLE = 'available'
    STATUS_IN_USE = 'in_use'
    STATUS_CALIBRATION_DUE = 'calibration_due'
    STATUS_MAINTENANCE = 'maintenance'
    
    STATUS_CHOICES = [
        (STATUS_AVAILABLE, '可用'),
        (STATUS_IN_USE, '使用中'),
        (STATUS_CALIBRATION_DUE, '校准到期'),
        (STATUS_MAINTENANCE, '维护中'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    serial_number = models.CharField(max_length=50, unique=True)
    model = models.CharField(max_length=100, blank=True, null=True)
    manufacturer = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_AVAILABLE
    )
    description = models.TextField(blank=True, null=True)
    location = models.CharField(max_length=100, blank=True, null=True)
    calibration_interval_days = models.IntegerField(default=365)
    last_calibration_date = models.DateField(blank=True, null=True)
    next_calibration_date = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'instrument'
        verbose_name = '仪器'
        verbose_name_plural = '仪器'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.serial_number})"
    
    def is_available_for_reservation(self):
        return self.status == self.STATUS_AVAILABLE
    
    def check_calibration_due(self):
        if self.next_calibration_date:
            today = timezone.now().date()
            if today >= self.next_calibration_date:
                if self.status == self.STATUS_AVAILABLE:
                    self.status = self.STATUS_CALIBRATION_DUE
                    self.save(update_fields=['status', 'updated_at'])
                    AuditLog.objects.create(
                        action='calibration_due',
                        instrument=self,
                        description=f'仪器 {self.name} 校准已到期，状态已更新为校准到期'
                    )
                return True
        return False


class Reservation(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'
    
    STATUS_CHOICES = [
        (STATUS_PENDING, '待确认'),
        (STATUS_CONFIRMED, '已确认'),
        (STATUS_IN_PROGRESS, '进行中'),
        (STATUS_COMPLETED, '已完成'),
        (STATUS_CANCELLED, '已取消'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reservations')
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name='reservations')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_CONFIRMED
    )
    purpose = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'reservation'
        verbose_name = '预约'
        verbose_name_plural = '预约'
        ordering = ['-start_time']
        constraints = [
            models.UniqueConstraint(
                fields=['instrument', 'start_time', 'end_time'],
                condition=models.Q(status__in=['pending', 'confirmed', 'in_progress']),
                name='unique_active_reservation'
            )
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.instrument.name} ({self.start_time})"
    
    @staticmethod
    @transaction.atomic
    def check_time_conflict(instrument, start_time, end_time, exclude_id=None):
        queryset = Reservation.objects.filter(
            instrument=instrument,
            status__in=[
                Reservation.STATUS_PENDING,
                Reservation.STATUS_CONFIRMED,
                Reservation.STATUS_IN_PROGRESS
            ],
            start_time__lt=end_time,
            end_time__gt=start_time
        )
        if exclude_id:
            queryset = queryset.exclude(id=exclude_id)
        return queryset.exists()


class UsageRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation = models.OneToOneField(
        Reservation, 
        on_delete=models.CASCADE, 
        related_name='usage_record',
        null=True,
        blank=True
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='usage_records')
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name='usage_records')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField(blank=True, null=True)
    duration_minutes = models.IntegerField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'usage_record'
        verbose_name = '使用记录'
        verbose_name_plural = '使用记录'
        ordering = ['-start_time']
    
    def __str__(self):
        return f"{self.user.username} - {self.instrument.name} ({self.start_time})"
    
    def calculate_duration(self):
        if self.start_time and self.end_time:
            delta = self.end_time - self.start_time
            self.duration_minutes = int(delta.total_seconds() / 60)
            return self.duration_minutes
        return None


class CalibrationPlan(models.Model):
    STATUS_SCHEDULED = 'scheduled'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_COMPLETED = 'completed'
    STATUS_OVERDUE = 'overdue'
    
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, '已计划'),
        (STATUS_IN_PROGRESS, '进行中'),
        (STATUS_COMPLETED, '已完成'),
        (STATUS_OVERDUE, '已逾期'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name='calibration_plans')
    scheduled_date = models.DateField()
    performed_date = models.DateField(blank=True, null=True)
    performed_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        related_name='performed_calibrations',
        blank=True,
        null=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_SCHEDULED
    )
    notes = models.TextField(blank=True, null=True)
    certificate_number = models.CharField(max_length=100, blank=True, null=True)
    next_scheduled_date = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'calibration_plan'
        verbose_name = '校准计划'
        verbose_name_plural = '校准计划'
        ordering = ['-scheduled_date']
    
    def __str__(self):
        return f"{self.instrument.name} - {self.scheduled_date}"


class AuditLog(models.Model):
    ACTION_LOGIN = 'login'
    ACTION_LOGOUT = 'logout'
    ACTION_RESERVATION_CREATE = 'reservation_create'
    ACTION_RESERVATION_CANCEL = 'reservation_cancel'
    ACTION_USAGE_START = 'usage_start'
    ACTION_USAGE_END = 'usage_end'
    ACTION_CALIBRATION_PERFORM = 'calibration_perform'
    ACTION_CALIBRATION_DUE = 'calibration_due'
    ACTION_INSTRUMENT_STATUS_CHANGE = 'instrument_status_change'
    
    ACTION_CHOICES = [
        (ACTION_LOGIN, '登录'),
        (ACTION_LOGOUT, '登出'),
        (ACTION_RESERVATION_CREATE, '创建预约'),
        (ACTION_RESERVATION_CANCEL, '取消预约'),
        (ACTION_USAGE_START, '开始使用'),
        (ACTION_USAGE_END, '结束使用'),
        (ACTION_CALIBRATION_PERFORM, '执行校准'),
        (ACTION_CALIBRATION_DUE, '校准到期'),
        (ACTION_INSTRUMENT_STATUS_CHANGE, '仪器状态变更'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    instrument = models.ForeignKey(Instrument, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    reservation = models.ForeignKey(Reservation, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    description = models.TextField()
    ip_address = models.CharField(max_length=50, blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'audit_log'
        verbose_name = '审计日志'
        verbose_name_plural = '审计日志'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_action_display()} - {self.created_at}"
