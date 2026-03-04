# sermons/serializers.py
from rest_framework import serializers
from django.utils import timezone
from .models import (
    Sermon, SermonResponse, SermonView,
    EngagementMetric, DashboardStats, Notification
)
from accounts.models import User

# ========== User Serializer (Public) ==========
class PublicUserSerializer(serializers.ModelSerializer):
    """Minimal user info for public display"""
    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'profile_picture']


# ========== Sermon Serializers ==========
class SermonSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.name', read_only=True)
    author_info = PublicUserSerializer(source='author', read_only=True)
    response_count = serializers.IntegerField(source='sermon_responses.count', read_only=True)
    
    class Meta:
        model = Sermon
        fields = [
            'id', 'title', 'description', 'content', 'author', 'author_name', 'author_info',
            'views', 'responses_count', 'status', 'is_public', 'published_at',
            'tags', 'cover_image', 'questions', 'response_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'views', 'responses_count', 'created_at', 'updated_at', 'published_at']


class SermonCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sermon
        fields = ['title', 'description', 'content', 'tags', 'cover_image', 'status', 'is_public', 'questions']

    def create(self, validated_data):
        # Auto-set author if user is authenticated, otherwise set to None or default
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['author'] = request.user
        else:
            # Create with first admin user or handle appropriately
            admin_user = User.objects.filter(is_superuser=True).first()
            validated_data['author'] = admin_user if admin_user else None
        
        return super().create(validated_data)


# ========== Response Serializers ==========
class SermonResponseSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.name', read_only=True)
    sermon_title = serializers.CharField(source='sermon.title', read_only=True)
    
    class Meta:
        model = SermonResponse
        fields = [
            'id', 'sermon', 'sermon_title', 'user', 'user_name',
            'respondent_name', 'respondent_email', 'answers',
            'is_approved', 'likes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'is_approved', 'likes', 'created_at', 'updated_at']

    def create(self, validated_data):
        # Remove any fields that might cause issues
        # The user field is handled in the view's perform_create
        return SermonResponse.objects.create(**validated_data)


# ========== Sermon View Serializer ==========
class SermonViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = SermonView
        fields = ['id', 'sermon', 'user', 'session_key', 'ip_address', 'viewed_at']
        read_only_fields = ['id', 'viewed_at']


# ========== Engagement Metric Serializers ==========
class EngagementMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = EngagementMetric
        fields = ['id', 'date', 'total_responses', 'total_sermons', 'total_views', 'unique_visitors']
        read_only_fields = ['id']


# ========== Dashboard Stats Serializer ==========
class DashboardStatsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DashboardStats
        fields = ['id', 'total_sermons', 'total_responses', 'total_views', 'calculated_at']


# ========== Notification Serializers ==========
class NotificationSerializer(serializers.ModelSerializer):
    time_ago = serializers.SerializerMethodField()
    
    class Meta:
        model = Notification
        fields = [
            'id', 'user', 'email', 'title', 'message', 'notification_type',
            'related_object_id', 'deep_link', 'is_read', 'read_at',
            'created_at', 'time_ago'
        ]
        read_only_fields = ['id', 'created_at']

    def get_time_ago(self, instance):
        now = timezone.now()
        diff = now - instance.created_at
        
        if diff.days > 0:
            return f"{diff.days} day{'s' if diff.days > 1 else ''} ago"
        elif diff.seconds // 3600 > 0:
            hours = diff.seconds // 3600
            return f"{hours} hour{'s' if hours > 1 else ''} ago"
        elif diff.seconds // 60 > 0:
            minutes = diff.seconds // 60
            return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
        else:
            return "Just now"


# ========== Public Dashboard Serializer ==========
class PublicDashboardSerializer(serializers.Serializer):
    """Public dashboard data - no authentication required"""
    stats = DashboardStatsSerializer()
    recent_sermons = SermonSerializer(many=True)
    popular_sermons = SermonSerializer(many=True)
    engagement_data = EngagementMetricSerializer(many=True)