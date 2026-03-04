from django.urls import path
from . import views
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    # Authentication endpoints
    path('auth/register/', views.RegisterView.as_view(), name='auth_register'),
    path('auth/login/', views.LoginView.as_view(), name='auth_login'),
    path('auth/logout/', views.LogoutView.as_view(), name='auth_logout'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/status/', views.CheckAuthStatusView.as_view(), name='auth_status'),
    
    # Password management
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='auth_change_password'),
    path('auth/forgot-password/', views.ForgotPasswordView.as_view(), name='auth_forgot_password'),
    path('auth/reset-password/', views.ResetPasswordView.as_view(), name='auth_reset_password'),
    
    # Email verification
    path('auth/verify-email/', views.VerifyEmailView.as_view(), name='auth_verify_email'),
    path('auth/resend-verification/', views.ResendVerificationEmailView.as_view(), name='auth_resend_verification'),
    
    # Profile management
    path('profile/', views.UserProfileView.as_view(), name='user_profile'),
    path('profile/delete/', views.DeleteAccountView.as_view(), name='delete_account'),
    path('profile/activity/', views.UserActivityView.as_view(), name='user_activity'),

    # Existing endpoints...
    path('public/users/', views.PublicUserListView.as_view(), name='public_user_list'),
    path('public/users/create/', views.PublicUserCreateView.as_view(), name='public_user_create'),
    path('public/users/<int:id>/', views.PublicUserDetailView.as_view(), name='public_user_detail'),
    path('public/users/<int:id>/stats/', views.PublicUserStatsView.as_view(), name='public_user_stats'),
    path('public/users/role/<str:role>/', views.PublicUserByRoleView.as_view(), name='public_users_by_role'),
    path('public/users/search/', views.PublicSearchUsersView.as_view(), name='public_user_search'),
    path('public/users/featured/', views.PublicFeaturedUsersView.as_view(), name='public_users_featured'),
    
    # NEW: UPDATE endpoint
    path('public/users/<int:id>/update/', views.PublicUserUpdateView.as_view(), name='public_user_update'),
    
    # NEW: DELETE endpoints (choose one or both)
    # Hard delete
    path('public/users/<int:id>/delete/', views.PublicUserDeleteView.as_view(), name='public_user_delete'),
    
    # Soft delete (deactivate)
    path('public/users/<int:id>/deactivate/', views.PublicUserDeactivateView.as_view(), name='public_user_deactivate'),
    path('public/users/<int:id>/reactivate/', views.PublicUserReactivateView.as_view(), name='public_user_reactivate'),
]