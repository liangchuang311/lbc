from rest_framework import serializers
from django.utils import timezone
from .models import User, Instrument, Reservation, UsageRecord, CalibrationPlan, AuditLog


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'role', 'department', 'first_name', 'last_name']
        read_only_fields = ['id', 'username', 'role']


class InstrumentSerializer(serializers.ModelSerializer):
    is_available = serializers.SerializerMethodField()
    calibration_status = serializers.SerializerMethodField()
    
    class Meta:
        model = Instrument
        fields = [
            'id', 'name', 'serial_number', 'model', 'manufacturer',
            'status', 'description', 'location', 'calibration_interval_days',
            'last_calibration_date', 'next_calibration_date', 'is_available',
            'calibration_status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_is_available(self, obj):
        return obj.is_available_for_reservation()
    
    def get_calibration_status(self, obj):
        if obj.next_calibration_date:
            today = timezone.now().date()
            days_until = (obj.next_calibration_date - today).days
            if days_until < 0:
                return 'overdue'
            elif days_until <= 30:
                return 'soon'
            else:
                return 'normal'
        return 'none'


class ReservationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = ['id', 'instrument', 'start_time', 'end_time', 'purpose']
    
    def validate(self, data):
        instrument = data.get('instrument')
        start_time = data.get('start_time')
        end_time = data.get('end_time')
        
        if start_time >= end_time:
            raise serializers.ValidationError('结束时间必须晚于开始时间')
        
        if start_time < timezone.now():
            raise serializers.ValidationError('预约时间不能早于当前时间')
        
        if not instrument.is_available_for_reservation():
            raise serializers.ValidationError(f'仪器当前状态为{instrument.get_status_display()}，不可预约')
        
        if Reservation.check_time_conflict(instrument, start_time, end_time):
            raise serializers.ValidationError('该时间段已被预约')
        
        return data


class ReservationSerializer(serializers.ModelSerializer):
    instrument = InstrumentSerializer(read_only=True)
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Reservation
        fields = [
            'id', 'user', 'instrument', 'start_time', 'end_time',
            'status', 'purpose', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'instrument', 'status', 'created_at', 'updated_at']


class UsageRecordSerializer(serializers.ModelSerializer):
    instrument = InstrumentSerializer(read_only=True)
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = UsageRecord
        fields = [
            'id', 'reservation', 'user', 'instrument', 'start_time',
            'end_time', 'duration_minutes', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'reservation', 'user', 'instrument', 'start_time', 'end_time', 'duration_minutes', 'created_at', 'updated_at']


class CalibrationPlanSerializer(serializers.ModelSerializer):
    instrument = InstrumentSerializer(read_only=True)
    performed_by = UserSerializer(read_only=True)
    
    class Meta:
        model = CalibrationPlan
        fields = [
            'id', 'instrument', 'scheduled_date', 'performed_date',
            'performed_by', 'status', 'notes', 'certificate_number',
            'next_scheduled_date', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'instrument', 'performed_date', 'performed_by', 'status', 'created_at', 'updated_at']


class CalibrationPerformSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    certificate_number = serializers.CharField(required=False, allow_blank=True)


class AuditLogSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'user', 'instrument', 'reservation', 'action',
            'action_display', 'description', 'ip_address', 'created_at'
        ]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)
