from django.db import models
from django.shortcuts import render

# Create your views here.
from rest_framework import status, generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.utils import timezone
from django.core.mail import send_mail
from datetime import timedelta 
from django.conf import settings
from .models import User, UserProfile, UserActivity
from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer, UserProfileSerializer,
    UserProfileDetailSerializer, ChangePasswordSerializer, ForgotPasswordSerializer,
    ResetPasswordSerializer, VerifyEmailSerializer, UserActivitySerializer,PublicUserListSerializer,
    PublicUserDetailSerializer,PublicUserCreateSerializer,PublicUserUpdateSerializer
)
import secrets
import string
from datetime import timedelta


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.save()
            
            # Generate tokens
            refresh = RefreshToken.for_user(user)
            
            # Prepare response data
            response_data = {
                'success': True,
                'message': 'Registration successful!',
                'user': {
                    'id': user.id,
                    'name': user.name,
                    'email': user.email,
                    'role': user.role,
                },
                'tokens': {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                }
            }
            
            return Response(response_data, status=status.HTTP_201_CREATED)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        
        if serializer.is_valid():
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']
            
            # Authenticate user
            user = authenticate(request, username=email, password=password)
            
            if user is not None and user.is_active:
                # Update last login
                user.last_login = timezone.now()
                user.save(update_fields=['last_login'])
                
                # Log activity
                UserActivity.objects.create(
                    user=user,
                    activity_type='LOGIN',
                    ip_address=self.get_client_ip(request),
                    user_agent=request.META.get('HTTP_USER_AGENT', ''),
                    details={'method': 'email'}
                )
                
                # Generate tokens
                refresh = RefreshToken.for_user(user)
                
                response_data = {
                    'success': True,
                    'message': 'Login successful!',
                    'user': {
                        'id': user.id,
                        'name': user.name,
                        'email': user.email,
                        'role': user.role,
                        'profile_picture': user.get_profile_picture_url(),
                    },
                    'tokens': {
                        'access': str(refresh.access_token),
                        'refresh': str(refresh),
                    }
                }
                
                return Response(response_data, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'error': 'Invalid email or password.'
                }, status=status.HTTP_401_UNAUTHORIZED)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            # Log activity
            UserActivity.objects.create(
                user=request.user,
                activity_type='LOGOUT',
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
            )
            
            # Blacklist the refresh token if provided
            refresh_token = request.data.get('refresh_token')
            if refresh_token:
                try:
                    token = RefreshToken(refresh_token)
                    token.blacklist()
                except:
                    pass
            
            return Response({
                'success': True,
                'message': 'Logout successful.'
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class UserProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileDetailSerializer

    def get_object(self):
        return self.request.user

    def put(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        
        if serializer.is_valid():
            self.perform_update(serializer)
            
            # Log activity
            UserActivity.objects.create(
                user=request.user,
                activity_type='PROFILE_UPDATE',
                details={'fields': list(request.data.keys())}
            )
            
            return Response({
                'success': True,
                'message': 'Profile updated successfully.',
                'user': serializer.data
            })
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        
        if serializer.is_valid():
            user = request.user
            
            # Check old password
            if not user.check_password(serializer.validated_data['old_password']):
                return Response({
                    'success': False,
                    'error': 'Current password is incorrect.'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Set new password
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            
            # Log activity
            UserActivity.objects.create(
                user=user,
                activity_type='PASSWORD_CHANGE',
                ip_address=self.get_client_ip(request),
            )
            
            return Response({
                'success': True,
                'message': 'Password changed successfully.'
            }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class ForgotPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            try:
                user = User.objects.get(email=email)
                
                # Generate reset token
                token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(50))
                user.reset_password_token = token
                user.reset_password_expires = timezone.now() + timedelta(hours=24)
                user.save()
                
                
                # For development, just return the token
                
                return Response({
                    'success': True,
                    'message': 'Password reset email sent.',
                    'reset_token': token  # Remove in production
                }, status=status.HTTP_200_OK)
                
            except User.DoesNotExist:
                # Don't reveal that user doesn't exist for security
                return Response({
                    'success': True,
                    'message': 'If an account exists with this email, you will receive password reset instructions.'
                }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class ResetPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        
        if serializer.is_valid():
            token = serializer.validated_data['token']
            
            try:
                user = User.objects.get(
                    reset_password_token=token,
                    reset_password_expires__gt=timezone.now()
                )
                
                # Set new password
                user.set_password(serializer.validated_data['new_password'])
                user.reset_password_token = None
                user.reset_password_expires = None
                user.save()
                
                return Response({
                    'success': True,
                    'message': 'Password reset successful.'
                }, status=status.HTTP_200_OK)
                
            except User.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Invalid or expired reset token.'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        
        if serializer.is_valid():
            token = serializer.validated_data['token']
            
            try:
                user = User.objects.get(email_verification_token=token)
                user.email_verified = True
                user.email_verification_token = None
                user.save()
                
                return Response({
                    'success': True,
                    'message': 'Email verified successfully.'
                }, status=status.HTTP_200_OK)
                
            except User.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Invalid verification token.'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class ResendVerificationEmailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        
        if user.email_verified:
            return Response({
                'success': False,
                'error': 'Email already verified.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Generate new verification token
        token = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(50))
        user.email_verification_token = token
        user.save()
        
    
        # For development, just return the token
        
        return Response({
            'success': True,
            'message': 'Verification email sent.',
            'verification_token': token  # Remove in production
        }, status=status.HTTP_200_OK)


class UserActivityView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserActivitySerializer

    def get_queryset(self):
        return UserActivity.objects.filter(user=self.request.user)


class DeleteAccountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        user = request.user
        
        # Log activity before deletion
        UserActivity.objects.create(
            user=user,
            activity_type='ACCOUNT_DELETION',
            ip_address=self.get_client_ip(request),
        )
        
        # Deactivate account instead of deleting
        user.is_active = False
        user.save()
        
        return Response({
            'success': True,
            'message': 'Account deactivated successfully.'
        }, status=status.HTTP_200_OK)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class CheckAuthStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        
        return Response({
            'success': True,
            'isAuthenticated': True,
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role,
                'profile_picture': user.get_profile_picture_url(),
            }
        }, status=status.HTTP_200_OK)


# =========================//for  UPDATING   with      CRUD USER//================
# views.py (add these at the bottom)

class PublicUserListView(generics.ListAPIView):
    """
    Public endpoint to list all active users
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserListSerializer
    queryset = User.objects.filter(is_active=True).order_by('-date_joined')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PublicUserDetailView(generics.RetrieveAPIView):
    """
    Public endpoint to view user details
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserDetailSerializer
    queryset = User.objects.filter(is_active=True)
    lookup_field = 'id'
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PublicUserCreateView(generics.CreateAPIView):
    """
    Public endpoint to create a new user (registration)
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserCreateSerializer
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Log activity
        UserActivity.objects.create(
            user=user,
            activity_type='PUBLIC_REGISTRATION',
            ip_address=self.get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        # Generate tokens
        refresh = RefreshToken.for_user(user)
        
        response_data = {
            'success': True,
            'message': 'User created successfully!',
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role,
            },
            'tokens': {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            }
        }
        
        return Response(response_data, status=status.HTTP_201_CREATED)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class PublicUserByRoleView(generics.ListAPIView):
    """
    Public endpoint to list users by role
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserListSerializer
    
    def get_queryset(self):
        role = self.kwargs.get('role')
        if role == 'leaders':
            return User.objects.filter(
                is_active=True,
                role__in=[User.Role.TOP_LEADER, User.Role.MIDDLE_MAN]
            ).order_by('-date_joined')
        elif role == 'followers':
            return User.objects.filter(
                is_active=True,
                role=User.Role.FINAL_USER
            ).order_by('-date_joined')
        else:
            return User.objects.filter(is_active=True).order_by('-date_joined')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PublicSearchUsersView(generics.ListAPIView):
    """
    Public endpoint to search users
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserListSerializer
    
    def get_queryset(self):
        query = self.request.query_params.get('q', '')
        if query:
            return User.objects.filter(
                is_active=True
            ).filter(
                models.Q(name__icontains=query) | 
                models.Q(bio__icontains=query) |
                models.Q(location__icontains=query)
            ).order_by('-date_joined')[:20]
        return User.objects.none()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PublicUserStatsView(generics.RetrieveAPIView):
    """
    Public endpoint to view user statistics
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    queryset = User.objects.filter(is_active=True)
    lookup_field = 'id'
    
    def retrieve(self, request, *args, **kwargs):
        user = self.get_object()
        
        try:
            profile = user.profile
            stats = {
                'id': user.id,
                'name': user.name,
                'role': user.role,
                'total_sermons_shared': profile.total_sermons_shared,
                'total_followers': profile.total_followers,
                'total_following': profile.total_following,
                'date_joined': user.date_joined,
                'last_active': user.last_login,
            }
        except UserProfile.DoesNotExist:
            stats = {
                'id': user.id,
                'name': user.name,
                'role': user.role,
                'total_sermons_shared': 0,
                'total_followers': 0,
                'total_following': 0,
                'date_joined': user.date_joined,
                'last_active': user.last_login,
            }
        
        return Response({
            'success': True,
            'stats': stats
        })


class PublicFeaturedUsersView(generics.ListAPIView):
    """
    Public endpoint to get featured users (top leaders with most sermons)
    No authentication required
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicUserListSerializer
    
    def get_queryset(self):
        # Get users with profiles that have most sermons
        from django.db.models import Count, F, Value, IntegerField
        from django.db.models.functions import Coalesce
        
        users = User.objects.filter(
            is_active=True,
            role__in=[User.Role.TOP_LEADER, User.Role.MIDDLE_MAN]
        ).annotate(
            sermon_count=Coalesce(F('profile__total_sermons_shared'), Value(0), output_field=IntegerField())
        ).order_by('-sermon_count')[:10]
        
        return users
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    





from rest_framework import serializers
# views.py - Add these new views

class PublicUserUpdateView(generics.UpdateAPIView):
    """
    Public endpoint to update user details
    PUT /api/public/users/{id}/update/
    PATCH /api/public/users/{id}/update/
    """
    permission_classes = [permissions.AllowAny]  # Consider adding authentication in production
    serializer_class = PublicUserUpdateSerializer
    queryset = User.objects.filter(is_active=True)
    lookup_field = 'id'
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        
        if serializer.is_valid():
            self.perform_update(serializer)
            
            # Log activity
            UserActivity.objects.create(
                user=instance,
                activity_type='PROFILE_UPDATE',
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                details={'fields_updated': list(request.data.keys())}
            )
            
            # Return updated user details
            detail_serializer = PublicUserDetailSerializer(instance, context={'request': request})
            return Response({
                'success': True,
                'message': 'User updated successfully',
                'user': detail_serializer.data
            }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class PublicUserDeleteView(generics.DestroyAPIView):
    """
    Public endpoint to delete/deactivate user
    DELETE /api/public/users/{id}/delete/
    """
    permission_classes = [permissions.AllowAny]  # Consider adding authentication in production
    queryset = User.objects.all()
    lookup_field = 'id'
    
    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Option 1: Hard delete (permanent)
        user_id = instance.id
        user_name = instance.name
        
        # Log activity before deletion
        UserActivity.objects.create(
            user=instance,
            activity_type='ACCOUNT_DELETED',
            ip_address=self.get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )
        
        # Perform delete
        instance.delete()
        
        return Response({
            'success': True,
            'message': f'User {user_name} deleted successfully',
            'deleted_id': user_id
        }, status=status.HTTP_200_OK)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# Optional: Soft delete view (deactivate instead of delete)
class PublicUserDeactivateView(generics.UpdateAPIView):
    """
    Public endpoint to deactivate user (soft delete)
    POST /api/public/users/{id}/deactivate/
    """
    permission_classes = [permissions.AllowAny]
    queryset = User.objects.all()
    lookup_field = 'id'
    
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.save()
        
        # Log activity
        UserActivity.objects.create(
            user=instance,
            activity_type='ACCOUNT_DEACTIVATED',
            ip_address=self.get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )
        
        return Response({
            'success': True,
            'message': 'User deactivated successfully',
            'user': {
                'id': instance.id,
                'name': instance.name,
                'is_active': False
            }
        }, status=status.HTTP_200_OK)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# Optional: Reactivate user
class PublicUserReactivateView(generics.UpdateAPIView):
    """
    Public endpoint to reactivate user
    POST /api/public/users/{id}/reactivate/
    """
    permission_classes = [permissions.AllowAny]
    queryset = User.objects.all()
    lookup_field = 'id'
    
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = True
        instance.save()
        
        # Log activity
        UserActivity.objects.create(
            user=instance,
            activity_type='ACCOUNT_REACTIVATED',
            ip_address=self.get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )
        
        return Response({
            'success': True,
            'message': 'User reactivated successfully',
            'user': {
                'id': instance.id,
                'name': instance.name,
                'is_active': True
            }
        }, status=status.HTTP_200_OK)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip