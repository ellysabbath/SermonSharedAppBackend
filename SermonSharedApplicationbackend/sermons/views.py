# sermons/views.py
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action
from django.db.models import Q, Count, Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404
from .models import (
    Sermon, SermonResponse, SermonView,
    EngagementMetric, DashboardStats, Notification
)
from .serializers import (
    SermonSerializer, SermonCreateSerializer,
    SermonResponseSerializer, SermonViewSerializer,
    EngagementMetricSerializer, DashboardStatsSerializer,
    PublicDashboardSerializer, NotificationSerializer,
    PublicUserSerializer
)
from accounts.models import User

# ========== Public Access Permissions ==========
class AllowAny(permissions.BasePermission):
    """Allow any access - no authentication required"""
    def has_permission(self, request, view):
        return True


# ========== Sermon Views ==========
class SermonViewSet(viewsets.ModelViewSet):
    """CRUD operations for sermons - Public access"""
    permission_classes = [AllowAny]
    queryset = Sermon.objects.all()
    serializer_class = SermonSerializer

    def get_serializer_class(self):
        if self.action == 'create':
            return SermonCreateSerializer
        return SermonSerializer

    def get_queryset(self):
        queryset = Sermon.objects.all()

        # Filter by status (default to active)
        status_param = self.request.query_params.get('status', 'active')
        if status_param:
            queryset = queryset.filter(status=status_param)

        # Filter by public
        public_param = self.request.query_params.get('is_public')
        if public_param is not None:
            queryset = queryset.filter(is_public=public_param.lower() == 'true')

        # Search by title
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(content__icontains=search)
            )

        # Filter by author
        author = self.request.query_params.get('author')
        if author:
            queryset = queryset.filter(author_id=author)

        return queryset.order_by('-created_at')

    @action(detail=True, methods=['post'])
    def increment_views(self, request, pk=None):
        """Increment sermon view count - Public"""
        sermon = self.get_object()
        sermon.increment_views()
        
        # Track view
        SermonView.objects.create(
            sermon=sermon,
            user=request.user if request.user.is_authenticated else None,
            session_key=request.session.session_key if hasattr(request, 'session') else None,
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        return Response({'views': sermon.views})

    @action(detail=True, methods=['get'])
    def questions(self, request, pk=None):
        """Get questions for a sermon - Public"""
        sermon = self.get_object()
        return Response(sermon.questions)

    @action(detail=True, methods=['post'])
    def add_question(self, request, pk=None):
        """Add a question to a sermon"""
        sermon = self.get_object()
        question = sermon.add_question(request.data)
        return Response(question)

    @action(detail=True, methods=['put'], url_path='questions/(?P<question_id>[^/.]+)')
    def update_question(self, request, pk=None, question_id=None):
        """Update a specific question"""
        sermon = self.get_object()
        question = sermon.update_question(question_id, request.data)
        if question:
            return Response(question)
        return Response({'error': 'Question not found'}, status=404)

    @action(detail=True, methods=['delete'], url_path='questions/(?P<question_id>[^/.]+)')
    def delete_question(self, request, pk=None, question_id=None):
        """Delete a specific question"""
        sermon = self.get_object()
        sermon.remove_question(question_id)
        return Response({'status': 'question deleted'})


# ========== Response Views ==========
class SermonResponseViewSet(viewsets.ModelViewSet):
    """Manage responses to sermons - Public access"""
    permission_classes = [AllowAny]
    serializer_class = SermonResponseSerializer
    queryset = SermonResponse.objects.all()

    def get_queryset(self):
        queryset = SermonResponse.objects.all()

        # Filter by sermon
        sermon_id = self.request.query_params.get('sermon')
        if sermon_id:
            queryset = queryset.filter(sermon_id=sermon_id)

        # Filter by user
        user_id = self.request.query_params.get('user')
        if user_id:
            queryset = queryset.filter(user_id=user_id)

        # Filter by approval status
        approved = self.request.query_params.get('approved')
        if approved is not None:
            queryset = queryset.filter(is_approved=approved.lower() == 'true')

        return queryset.order_by('-created_at', '-likes')

    def perform_create(self, serializer):
        """Save the response with the request context"""
        # Get the request context
        request = self.request
        
        # Prepare data for serializer
        data = {}
        
        # Set user if authenticated
        if request.user.is_authenticated:
            data['user'] = request.user
        else:
            data['user'] = None
        
        # Auto-approve for public access
        data['is_approved'] = True
        
        # Save the serializer with the prepared data
        serializer.save(**data)

    @action(detail=True, methods=['post'])
    def like(self, request, pk=None):
        """Like a response - Public"""
        response = self.get_object()
        response.likes += 1
        response.save()
        return Response({'likes': response.likes})


# ========== Sermon View Views ==========
class SermonViewViewSet(viewsets.ReadOnlyModelViewSet):
    """View sermon view records - Public access to stats"""
    permission_classes = [AllowAny]
    serializer_class = SermonViewSerializer
    queryset = SermonView.objects.all()

    def get_queryset(self):
        queryset = SermonView.objects.all()
        
        # Filter by sermon
        sermon_id = self.request.query_params.get('sermon')
        if sermon_id:
            queryset = queryset.filter(sermon_id=sermon_id)
        
        return queryset.order_by('-viewed_at')


# ========== User Views ==========
class PublicUserView(generics.ListAPIView):
    """Get public user information"""
    permission_classes = [AllowAny]
    serializer_class = PublicUserSerializer
    queryset = User.objects.all()

    def get_queryset(self):
        queryset = User.objects.all()
        
        # Filter by role
        role = self.request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)
        
        # Search by name
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(name__icontains=search)
        
        return queryset


class PublicUserDetailView(generics.RetrieveAPIView):
    """Get public user details"""
    permission_classes = [AllowAny]
    serializer_class = PublicUserSerializer
    queryset = User.objects.all()
    lookup_field = 'id'


# ========== Dashboard Views ==========
class PublicDashboardView(APIView):
    """Get public dashboard data - No authentication required"""
    permission_classes = [AllowAny]

    def get(self, request):
        # Refresh stats
        stats = DashboardStats.refresh_stats()
        
        # Get recent sermons
        recent_sermons = Sermon.objects.filter(
            status=Sermon.Status.ACTIVE,
            is_public=True
        ).order_by('-created_at')[:10]
        
        # Get popular sermons (by views)
        popular_sermons = Sermon.objects.filter(
            status=Sermon.Status.ACTIVE,
            is_public=True
        ).order_by('-views', '-responses_count')[:10]
        
        # Get engagement data for last 30 days
        thirty_days_ago = timezone.now().date() - timezone.timedelta(days=30)
        engagement_data = EngagementMetric.objects.filter(
            date__gte=thirty_days_ago
        ).order_by('date')
        
        data = {
            'stats': stats,
            'recent_sermons': recent_sermons,
            'popular_sermons': popular_sermons,
            'engagement_data': engagement_data
        }
        
        serializer = PublicDashboardSerializer(data)
        return Response(serializer.data)


# ========== Analytics Views ==========
class PublicAnalyticsView(APIView):
    """Get public analytics - No authentication required"""
    permission_classes = [AllowAny]

    def get(self, request):
        # Get date range from query params
        days = int(request.query_params.get('days', 30))
        start_date = timezone.now().date() - timezone.timedelta(days=days)
        
        # Get engagement metrics
        metrics = EngagementMetric.objects.filter(
            date__gte=start_date
        ).order_by('date')
        
        # Get popular sermons
        popular_sermons = Sermon.objects.filter(
            status=Sermon.Status.ACTIVE,
            is_public=True,
            created_at__date__gte=start_date
        ).order_by('-views', '-responses_count')[:10]
        
        data = {
            'metrics': EngagementMetricSerializer(metrics, many=True).data,
            'popular_sermons': SermonSerializer(popular_sermons, many=True).data,
            'total_sermons': Sermon.objects.filter(status=Sermon.Status.ACTIVE).count(),
            'total_responses': SermonResponse.objects.count(),
            'total_views': Sermon.objects.aggregate(total=Sum('views'))['total'] or 0
        }
        
        return Response(data)


# ========== Notification Views ==========
class NotificationViewSet(viewsets.ModelViewSet):
    """Manage public notifications"""
    permission_classes = [AllowAny]
    serializer_class = NotificationSerializer
    queryset = Notification.objects.all()

    def get_queryset(self):
        queryset = Notification.objects.all()
        
        # Filter by email (for anonymous users)
        email = self.request.query_params.get('email')
        if email:
            queryset = queryset.filter(email=email)
        
        # Filter by user (for authenticated users)
        user_id = self.request.query_params.get('user')
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        # Filter by read status
        is_read = self.request.query_params.get('is_read')
        if is_read is not None:
            queryset = queryset.filter(is_read=is_read.lower() == 'true')
        
        return queryset.order_by('-created_at')

    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark a notification as read"""
        notification = self.get_object()
        notification.mark_as_read()
        return Response({'status': 'notification marked as read'})

    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """Mark all notifications as read for a user/email"""
        email = request.data.get('email')
        user_id = request.data.get('user')
        
        if email:
            Notification.objects.filter(email=email, is_read=False).update(
                is_read=True, read_at=timezone.now()
            )
        elif user_id:
            Notification.objects.filter(user_id=user_id, is_read=False).update(
                is_read=True, read_at=timezone.now()
            )
        
        return Response({'status': 'all notifications marked as read'})


# ========== Health Check View ==========
class HealthCheckView(APIView):
    """Health check endpoint - Public"""
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            'status': 'healthy',
            'timestamp': timezone.now(),
            'services': {
                'database': 'connected',
                'api': 'running'
            }
        })