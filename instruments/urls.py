from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AuthViewSet,
    InstrumentViewSet,
    ReservationViewSet,
    UsageRecordViewSet,
    CalibrationPlanViewSet,
    AuditLogViewSet,
)

router = DefaultRouter()
router.register(r'auth', AuthViewSet, basename='auth')
router.register(r'instruments', InstrumentViewSet, basename='instrument')
router.register(r'reservations', ReservationViewSet, basename='reservation')
router.register(r'usage-records', UsageRecordViewSet, basename='usage-record')
router.register(r'calibration-plans', CalibrationPlanViewSet, basename='calibration-plan')
router.register(r'audit-logs', AuditLogViewSet, basename='audit-log')

urlpatterns = [
    path('', include(router.urls)),
]
