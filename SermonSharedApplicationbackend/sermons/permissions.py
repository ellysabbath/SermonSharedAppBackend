from rest_framework import permissions
from .models import SermonAssignment
from accounts.models import User
from .models import Sermon


class IsTopLeader(permissions.BasePermission):
    """Allow access only to top leaders"""
    
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role == User.Role.TOP_LEADER
        )


class IsMiddleMan(permissions.BasePermission):
    """Allow access only to middle men"""
    
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role == User.Role.MIDDLE_MAN
        )


class IsFinalUser(permissions.BasePermission):
    """Allow access only to final users"""
    
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role == User.Role.FINAL_USER
        )


class IsMiddleManOrTopLeader(permissions.BasePermission):
    """Allow access to middle men and top leaders"""
    
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role in [User.Role.MIDDLE_MAN, User.Role.TOP_LEADER]
        )


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Allow edit only to owners, read to anyone authenticated"""
    
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated user
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions only to the owner
        if hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'author'):
            return obj.author == request.user
        elif hasattr(obj, 'middle_man'):
            return obj.middle_man == request.user
        else:
            return obj == request.user


class IsAssignedOrTopLeader(permissions.BasePermission):
    """Allow access to assigned middle men and top leaders"""
    
    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.TOP_LEADER:
            return True
        
        if hasattr(obj, 'middle_man'):
            return obj.middle_man == request.user
        elif hasattr(obj, 'assigned_to'):
            return obj.assigned_to == request.user
        elif hasattr(obj, 'sermon') and hasattr(obj.sermon, 'author'):
            return obj.sermon.author == request.user
        
        return False


class CanApproveResponse(permissions.BasePermission):
    """Allow approval only to top leaders and middle men"""
    
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.role in [User.Role.TOP_LEADER, User.Role.MIDDLE_MAN]
        )
    
    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.TOP_LEADER:
            return True
        
        # Middle men can approve responses to sermons assigned to them
        if request.user.role == User.Role.MIDDLE_MAN:
            return SermonAssignment.objects.filter(
                sermon=obj.sermon,
                middle_man=request.user
            ).exists()
        
        return False


class CanViewSermon(permissions.BasePermission):
    """Check if user can view a sermon"""
    
    def has_object_permission(self, request, view, obj):
        # Author can always view
        if obj.author == request.user:
            return True
        
        # Public sermons are viewable by everyone
        if obj.is_public and obj.status == Sermon.Status.ACTIVE:
            return True
        
        # Assigned middle men can view
        if request.user.role == User.Role.MIDDLE_MAN:
            return SermonAssignment.objects.filter(
                sermon=obj,
                middle_man=request.user
            ).exists()
        
        return False