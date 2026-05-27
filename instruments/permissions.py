from rest_framework import permissions


class IsLabUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'lab_user'


class IsInstrumentAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'instrument_admin'


class IsLabUserOrInstrumentAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in ['lab_user', 'instrument_admin']


class IsOwnerOrAdmin(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.role == 'instrument_admin':
            return True
        if hasattr(obj, 'user'):
            return obj.user == request.user
        return False
