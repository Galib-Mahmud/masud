from django.urls import path
from .views import (
    SendOTPView, VerifyOTPView, ProfileView, DeleteAccountView,
    PostListCreateView, PostDetailView, MyPostsView,
    FilterOptionsView, AddDistrictView, AddServiceView,
    HealthCheckView,
)

urlpatterns = [
    # Health
    path('health/', HealthCheckView.as_view(), name='health'),

    # Auth
    path('auth/send-otp/', SendOTPView.as_view(), name='send-otp'),
    path('auth/verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    path('auth/profile/', ProfileView.as_view(), name='profile'),
    path('auth/delete-account/', DeleteAccountView.as_view(), name='delete-account'),

    # Posts
    path('posts/', PostListCreateView.as_view(), name='post-list-create'),
    path('posts/my/', MyPostsView.as_view(), name='my-posts'),
    path('posts/<int:pk>/', PostDetailView.as_view(), name='post-detail'),

    # Filter options
    path('filter-options/', FilterOptionsView.as_view(), name='filter-options'),

    # Custom district/service additions
    path('districts/add/', AddDistrictView.as_view(), name='add-district'),
    path('services/add/', AddServiceView.as_view(), name='add-service'),
]
