from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import User, UserProfile, UserActivity
from django.shortcuts import render
from rest_framework import status, generics, permissions, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.utils import timezone
from datetime import timedelta 

from django.core.mail import send_mail
import re

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    name = serializers.CharField(required=True)
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.FINAL_USER)

    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'password', 'password2', 'role', 'phone_number', 'bio']

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("Password must be at least 6 characters long.")
        
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("Password must contain at least one uppercase letter.")
        
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("Password must contain at least one lowercase letter.")
        
        if not re.search(r'[0-9]', value):
            raise serializers.ValidationError("Password must contain at least one number.")
        
        return value

    def validate(self, data):
        if data['password'] != data['password2']:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return data

    def create(self, validated_data):
        # Remove password2 from validated_data
        validated_data.pop('password2')
        
        # Create user
        user = User.objects.create_user(
            email=validated_data['email'],
            name=validated_data['name'],
            password=validated_data['password'],
            role=validated_data.get('role', User.Role.FINAL_USER),
            phone_number=validated_data.get('phone_number', ''),
            bio=validated_data.get('bio', '')
        )
        
        # Create user profile
        UserProfile.objects.create(user=user)
        
        # Log registration activity
        UserActivity.objects.create(
            user=user,
            activity_type='REGISTRATION',
            details={'method': 'email'}
        )
        
        return user


class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, style={'input_type': 'password'}, write_only=True)


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'role', 'profile_picture', 'phone_number', 
                  'bio', 'location', 'date_joined', 'email_verified']
        read_only_fields = ['id', 'email', 'date_joined', 'email_verified']


class UserProfileDetailSerializer(serializers.ModelSerializer):
    profile = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'role', 'profile_picture', 'phone_number', 
                  'bio', 'location', 'date_joined', 'last_login', 'email_verified', 'profile']
    
    def get_profile(self, obj):
        try:
            profile = obj.profile
            return {
                'total_sermons_shared': profile.total_sermons_shared,
                'total_followers': profile.total_followers,
                'total_following': profile.total_following,
                'website': profile.website,
                'social_media_links': profile.social_media_links,
                'preferences': profile.preferences,
            }
        except UserProfile.DoesNotExist:
            return None


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, style={'input_type': 'password'})
    new_password = serializers.CharField(required=True, style={'input_type': 'password'})
    confirm_password = serializers.CharField(required=True, style={'input_type': 'password'})

    def validate_new_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("Password must be at least 6 characters long.")
        return value

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return data


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, style={'input_type': 'password'})
    confirm_password = serializers.CharField(required=True, style={'input_type': 'password'})

    def validate_new_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("Password must be at least 6 characters long.")
        return value

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return data


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)


class UserActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = UserActivity
        fields = ['id', 'activity_type', 'ip_address', 'timestamp', 'details']





# =========================================//   FOR  CRUD User//=========================
# serializers.py (add these at the bottom)

class PublicUserSerializer(serializers.ModelSerializer):
    """Public serializer for viewing user profiles - no authentication required"""
    profile_picture_url = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'name', 'role', 'profile_picture_url', 'bio', 'location']
        read_only_fields = fields

    def get_profile_picture_url(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
            return obj.profile_picture.url
        return None


class PublicUserDetailSerializer(serializers.ModelSerializer):
    """Detailed public serializer for viewing user profiles"""
    profile = serializers.SerializerMethodField()
    profile_picture_url = serializers.SerializerMethodField()
    is_online = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'name', 'role', 'profile_picture_url', 'bio', 
            'location', 'date_joined', 'is_online', 'profile'
        ]
        read_only_fields = fields

    def get_profile_picture_url(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
            return obj.profile_picture.url
        return None

    def get_is_online(self, obj):
        """Check if user was active in last 15 minutes"""
        if obj.last_login:
            return timezone.now() - obj.last_login < timedelta(minutes=15)
        return False

    def get_profile(self, obj):
        try:
            profile = obj.profile
            return {
                'total_sermons_shared': profile.total_sermons_shared,
                'total_followers': profile.total_followers,
                'total_following': profile.total_following,
                'website': profile.website,
            }
        except UserProfile.DoesNotExist:
            return {
                'total_sermons_shared': 0,
                'total_followers': 0,
                'total_following': 0,
            }


class PublicUserListSerializer(serializers.ModelSerializer):
    """Public serializer for listing users"""
    profile_picture_url = serializers.SerializerMethodField()
    sermon_count = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'name', 'role', 'profile_picture_url', 'bio', 'location', 'sermon_count']
        read_only_fields = fields

    def get_profile_picture_url(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
            return obj.profile_picture.url
        return None

    def get_sermon_count(self, obj):
        try:
            return obj.profile.total_sermons_shared
        except UserProfile.DoesNotExist:
            return 0


class PublicUserCreateSerializer(serializers.ModelSerializer):
    """Public serializer for creating users - no authentication required"""
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ['email', 'name', 'password', 'password2', 'phone_number', 'bio', 'location']

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("Password must be at least 6 characters long.")
        
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("Password must contain at least one uppercase letter.")
        
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("Password must contain at least one lowercase letter.")
        
        if not re.search(r'[0-9]', value):
            raise serializers.ValidationError("Password must contain at least one number.")
        
        return value

    def validate(self, data):
        if data['password'] != data['password2']:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return data

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')
        
        # Create user with FINAL_USER role by default for public registration
        user = User.objects.create_user(
            **validated_data,
            password=password,
            role=User.Role.FINAL_USER
        )
        
        # Create profile
        UserProfile.objects.create(user=user)
        
        return user










# serializers.py - Add these new serializers

class PublicUserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user profiles"""
    class Meta:
        model = User
        fields = ['name', 'phone_number', 'bio', 'location', 'profile_picture']
    
    def validate_phone_number(self, value):
        if value and not value.isdigit() and len(value) < 10:
            raise serializers.ValidationError("Please enter a valid phone number")
        return value

    def update(self, instance, validated_data):
        # Handle profile picture separately if needed
        profile_picture = validated_data.pop('profile_picture', None)
        
        # Update user fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        if profile_picture:
            instance.profile_picture = profile_picture
        
        instance.save()
        return instance


class PublicUserDeleteSerializer(serializers.ModelSerializer):
    """Serializer for user deletion confirmation"""
    confirm_delete = serializers.BooleanField(write_only=True, required=True)
    
    class Meta:
        model = User
        fields = ['confirm_delete']
    
    def validate_confirm_delete(self, value):
        if not value:
            raise serializers.ValidationError("Please confirm deletion by setting confirm_delete to true")
        return value