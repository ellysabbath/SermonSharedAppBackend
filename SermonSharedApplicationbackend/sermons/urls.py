# sermons/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from sermons import views

router = DefaultRouter()
router.register(r'sermons', views.SermonViewSet, basename='sermon')
router.register(r'responses', views.SermonResponseViewSet, basename='response')
router.register(r'sermon-views', views.SermonViewViewSet, basename='sermon-view')
router.register(r'notifications', views.NotificationViewSet, basename='notification')

urlpatterns = [
    # User endpoints - Public
    path('users/', views.PublicUserView.as_view(), name='public-users'),
    path('users/<int:id>/', views.PublicUserDetailView.as_view(), name='public-user-detail'),
    
    # Dashboard endpoints - Public
    path('dashboard/public/', views.PublicDashboardView.as_view(), name='public-dashboard'),
    
    # Analytics endpoints - Public
    path('analytics/public/', views.PublicAnalyticsView.as_view(), name='public-analytics'),
    
    # Health check
    path('health/', views.HealthCheckView.as_view(), name='health-check'),
    
    # Include router URLs
    path('', include(router.urls)),
]