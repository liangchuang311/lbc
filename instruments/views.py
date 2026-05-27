from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter

from .models import User, Instrument, Reservation, UsageRecord, CalibrationPlan, AuditLog
from .serializers import (
    UserSerializer,
    InstrumentSerializer,
    ReservationCreateSerializer,
    ReservationSerializer,
    UsageRecordSerializer,
    CalibrationPlanSerializer,
    CalibrationPerformSerializer,
    AuditLogSerializer,
    LoginSerializer,
)
from .permissions import (
    IsLabUser,
    IsInstrumentAdmin,
    IsLabUserOrInstrumentAdmin,
    IsOwnerOrAdmin,
)


class AuthViewSet(viewsets.GenericViewSet):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer
    
    @action(detail=False, methods=['post'])
    def login(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        user = authenticate(username=username, password=password)
        if not user:
            return Response(
                {'error': '用户名或密码错误'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        refresh = RefreshToken.for_user(user)
        
        AuditLog.objects.create(
            user=user,
            action=AuditLog.ACTION_LOGIN,
            description=f'用户 {user.username} 登录成功',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT')
        )
        
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserSerializer(user).data
        })


class InstrumentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Instrument.objects.all()
    serializer_class = InstrumentSerializer
    permission_classes = [IsLabUserOrInstrumentAdmin]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['status', 'manufacturer']
    ordering_fields = ['name', 'status', 'created_at']
    
    def get_queryset(self):
        queryset = super().get_queryset()
        for instrument in queryset:
            instrument.check_calibration_due()
        return queryset


class ReservationViewSet(viewsets.ModelViewSet):
    queryset = Reservation.objects.all()
    permission_classes = [IsLabUserOrInstrumentAdmin]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['instrument', 'status']
    ordering_fields = ['start_time', 'end_time', 'created_at']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return ReservationCreateSerializer
        return ReservationSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role == User.ROLE_INSTRUMENT_ADMIN:
            return Reservation.objects.all()
        return Reservation.objects.filter(user=user)
    
    def perform_create(self, serializer):
        with transaction.atomic():
            instrument = serializer.validated_data['instrument']
            start_time = serializer.validated_data['start_time']
            end_time = serializer.validated_data['end_time']
            
            instrument = Instrument.objects.select_for_update().get(id=instrument.id)
            
            if Reservation.check_time_conflict(instrument, start_time, end_time):
                from rest_framework.exceptions import ValidationError
                raise ValidationError({'detail': '该时间段已被预约，请选择其他时间'})
            
            reservation = serializer.save(user=self.request.user)
            
            AuditLog.objects.create(
                user=self.request.user,
                instrument=instrument,
                reservation=reservation,
                action=AuditLog.ACTION_RESERVATION_CREATE,
                description=f'用户 {self.request.user.username} 为仪器 {instrument.name} 创建了预约'
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsOwnerOrAdmin])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        
        if reservation.status not in [Reservation.STATUS_PENDING, Reservation.STATUS_CONFIRMED]:
            return Response(
                {'error': '该预约状态不允许取消'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        reservation.status = Reservation.STATUS_CANCELLED
        reservation.save()
        
        AuditLog.objects.create(
            user=request.user,
            instrument=reservation.instrument,
            reservation=reservation,
            action=AuditLog.ACTION_RESERVATION_CANCEL,
            description=f'用户 {request.user.username} 取消了预约'
        )
        
        return Response(ReservationSerializer(reservation).data)
    
    @action(detail=True, methods=['post'], permission_classes=[IsOwnerOrAdmin])
    def start_usage(self, request, pk=None):
        reservation = self.get_object()
        
        if reservation.status != Reservation.STATUS_CONFIRMED:
            return Response(
                {'error': '该预约状态不允许开始使用'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        now = timezone.now()
        if now < reservation.start_time:
            return Response(
                {'error': '预约时间尚未开始'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        with transaction.atomic():
            reservation.status = Reservation.STATUS_IN_PROGRESS
            reservation.save()
            
            reservation.instrument.status = Instrument.STATUS_IN_USE
            reservation.instrument.save()
            
            usage_record = UsageRecord.objects.create(
                reservation=reservation,
                user=request.user,
                instrument=reservation.instrument,
                start_time=now
            )
            
            AuditLog.objects.create(
                user=request.user,
                instrument=reservation.instrument,
                reservation=reservation,
                action=AuditLog.ACTION_USAGE_START,
                description=f'用户 {request.user.username} 开始使用仪器 {reservation.instrument.name}'
            )
        
        return Response({
            'reservation': ReservationSerializer(reservation).data,
            'usage_record': UsageRecordSerializer(usage_record).data
        })
    
    @action(detail=True, methods=['post'], permission_classes=[IsOwnerOrAdmin])
    def end_usage(self, request, pk=None):
        reservation = self.get_object()
        
        if reservation.status != Reservation.STATUS_IN_PROGRESS:
            return Response(
                {'error': '该预约不在使用中'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        with transaction.atomic():
            reservation.status = Reservation.STATUS_COMPLETED
            reservation.save()
            
            usage_record = UsageRecord.objects.get(reservation=reservation)
            usage_record.end_time = timezone.now()
            usage_record.notes = request.data.get('notes', '')
            usage_record.calculate_duration()
            usage_record.save()
            
            instrument = reservation.instrument
            if instrument.status == Instrument.STATUS_IN_USE:
                instrument.status = Instrument.STATUS_AVAILABLE
                instrument.save()
            
            AuditLog.objects.create(
                user=request.user,
                instrument=instrument,
                reservation=reservation,
                action=AuditLog.ACTION_USAGE_END,
                description=f'用户 {request.user.username} 结束使用仪器 {instrument.name}，使用时长 {usage_record.duration_minutes} 分钟'
            )
        
        return Response({
            'reservation': ReservationSerializer(reservation).data,
            'usage_record': UsageRecordSerializer(usage_record).data
        })


class UsageRecordViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = UsageRecord.objects.all()
    serializer_class = UsageRecordSerializer
    permission_classes = [IsLabUserOrInstrumentAdmin]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['instrument', 'user']
    ordering_fields = ['start_time', 'end_time', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.role == User.ROLE_INSTRUMENT_ADMIN:
            return UsageRecord.objects.all()
        return UsageRecord.objects.filter(user=user)


class CalibrationPlanViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CalibrationPlan.objects.all()
    serializer_class = CalibrationPlanSerializer
    permission_classes = [IsLabUserOrInstrumentAdmin]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['instrument', 'status']
    ordering_fields = ['scheduled_date', 'performed_date', 'created_at']
    
    @action(
        detail=False,
        methods=['post'],
        permission_classes=[IsInstrumentAdmin]
    )
    def check_calibration_due(self, request):
        instruments = Instrument.objects.all()
        due_count = 0
        
        for instrument in instruments:
            if instrument.check_calibration_due():
                due_count += 1
        
        return Response({
            'message': f'检查完成，发现 {due_count} 台仪器校准已到期'
        })
    
    @action(
        detail=True,
        methods=['post'],
        permission_classes=[IsInstrumentAdmin],
        serializer_class=CalibrationPerformSerializer
    )
    def perform_calibration(self, request, pk=None):
        plan = self.get_object()
        
        if plan.status == CalibrationPlan.STATUS_COMPLETED:
            return Response(
                {'error': '该校准计划已完成'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        with transaction.atomic():
            plan.performed_date = timezone.now().date()
            plan.performed_by = request.user
            plan.status = CalibrationPlan.STATUS_COMPLETED
            plan.notes = serializer.validated_data.get('notes', '')
            plan.certificate_number = serializer.validated_data.get('certificate_number', '')
            
            instrument = plan.instrument
            instrument.last_calibration_date = plan.performed_date
            instrument.next_calibration_date = plan.performed_date + timezone.timedelta(
                days=instrument.calibration_interval_days
            )
            
            if instrument.status == Instrument.STATUS_CALIBRATION_DUE:
                instrument.status = Instrument.STATUS_AVAILABLE
            
            instrument.save()
            plan.save()
            
            AuditLog.objects.create(
                user=request.user,
                instrument=instrument,
                action=AuditLog.ACTION_CALIBRATION_PERFORM,
                description=f'管理员 {request.user.username} 完成了仪器 {instrument.name} 的校准，下次校准日期: {instrument.next_calibration_date}'
            )
        
        return Response(CalibrationPlanSerializer(plan).data)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsInstrumentAdmin]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['action', 'user', 'instrument']
    ordering_fields = ['created_at']
