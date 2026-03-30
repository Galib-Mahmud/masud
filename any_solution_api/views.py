import logging
from django.conf import settings
from django.db.models import Q
from rest_framework import status, generics, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated, AllowAny

from .models import User, Post, District, ServiceOption
from .serializers import (
    UserSerializer, UserUpdateSerializer,
    PostListSerializer, PostCreateSerializer, PostUpdateSerializer,
    SendOTPSerializer, VerifyOTPSerializer,
    DistrictSerializer, ServiceOptionSerializer,
)
from .otp_service import process_send_otp, verify_otp_cache
from .permissions import IsOwnerOrReadOnly

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# AUTH VIEWS
# ─────────────────────────────────────────────

class SendOTPView(APIView):
    """
    POST /api/auth/send-otp/
    Body: { "phone": "+8801XXXXXXXXX" }
    Generates OTP and sends via WhatsApp (Twilio).
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        phone = serializer.validated_data['phone']
        success, message = process_send_otp(phone)

        if not success:
            return Response({'error': message}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        return Response({'message': message, 'phone': phone}, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    """
    POST /api/auth/verify-otp/
    Body: { "phone": "+8801XXXXXXXXX", "otp": "123456" }
    Verifies OTP, creates user if new, returns token.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        phone = serializer.validated_data['phone']
        otp = serializer.validated_data['otp']

        # Verify against cache
        is_valid, message = verify_otp_cache(phone, otp)
        if not is_valid:
            return Response({'error': message}, status=status.HTTP_400_BAD_REQUEST)

        # Get or create user
        user, created = User.objects.get_or_create(phone=phone)
        if created:
            logger.info(f'New user registered: {phone}')

        # Get or create auth token
        token, _ = Token.objects.get_or_create(user=user)

        user_serializer = UserSerializer(user, context={'request': request})
        return Response({
            'token': token.key,
            'user': user_serializer.data,
            'is_new_user': created,
        }, status=status.HTTP_200_OK)


class ProfileView(APIView):
    """
    GET  /api/auth/profile/     → Get current user profile
    PATCH /api/auth/profile/    → Update name / profile image
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        serializer = UserSerializer(request.user, context={'request': request})
        return Response(serializer.data)

    def patch(self, request):
        serializer = UserUpdateSerializer(
            request.user, data=request.data, partial=True, context={'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(
                UserSerializer(request.user, context={'request': request}).data
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DeleteAccountView(APIView):
    """
    DELETE /api/auth/delete-account/
    Permanently deletes the authenticated user and all their posts.
    """
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        user = request.user
        logger.info(f'Account deletion requested: {user.phone}')

        # Delete profile image file
        if user.profile_image:
            user.profile_image.delete(save=False)

        # Delete all post images
        for post in user.posts.all():
            if post.image:
                post.image.delete(save=False)

        # Delete token first
        Token.objects.filter(user=user).delete()

        # Delete user (cascade deletes posts)
        user.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


# ─────────────────────────────────────────────
# POST VIEWS
# ─────────────────────────────────────────────

class PostListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/posts/    → Paginated list, filter by ?district=X&service=Y
    POST /api/posts/    → Create new post (auth required)
    """
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return PostCreateSerializer
        return PostListSerializer

    def get_queryset(self):
        queryset = Post.objects.filter(is_active=True).select_related('user')

        district = self.request.query_params.get('district')
        service = self.request.query_params.get('service')
        search = self.request.query_params.get('search')

        if district:
            queryset = queryset.filter(district__icontains=district)
        if service:
            queryset = queryset.filter(service_option__icontains=service)
        if search:
            queryset = queryset.filter(
                Q(description__icontains=search) |
                Q(service_option__icontains=search) |
                Q(district__icontains=search) |
                Q(user__name__icontains=search)
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PostDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/posts/{id}/   → Full post detail (auth shows phone)
    PATCH  /api/posts/{id}/   → Update (owner only)
    DELETE /api/posts/{id}/   → Delete (owner only)
    """
    queryset = Post.objects.filter(is_active=True).select_related('user')
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method in ['PATCH', 'PUT', 'DELETE']:
            return [IsAuthenticated(), IsOwnerOrReadOnly()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.request.method in ['PATCH', 'PUT']:
            return PostUpdateSerializer
        return PostListSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def destroy(self, request, *args, **kwargs):
        post = self.get_object()

        # Check ownership
        if post.user != request.user:
            return Response(
                {'error': 'You can only delete your own posts.'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Delete image file
        if post.image:
            post.image.delete(save=False)

        post.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyPostsView(generics.ListAPIView):
    """
    GET /api/posts/my/  → All posts by the current user
    """
    serializer_class = PostListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Post.objects.filter(
            user=self.request.user, is_active=True
        ).select_related('user')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


# ─────────────────────────────────────────────
# FILTER OPTIONS
# ─────────────────────────────────────────────

class FilterOptionsView(APIView):
    """
    GET /api/filter-options/
    Returns all available districts and service options for the drawer filters.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        districts = list(
            District.objects.values_list('name', flat=True).order_by('name')
        )
        services = list(
            ServiceOption.objects.values_list('name', flat=True).order_by('name')
        )

        # Fallback to settings defaults if DB is empty
        if not districts:
            districts = settings.DEFAULT_DISTRICTS
        if not services:
            services = settings.DEFAULT_SERVICES

        return Response({
            'districts': districts,
            'services': services,
        })


class AddDistrictView(APIView):
    """
    POST /api/districts/add/
    Body: { "name": "Dhaka_Mohammadpur 1207" }
    Auth required — users can add custom districts.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        name = request.data.get('name', '').strip()
        if not name:
            return Response({'error': 'Name is required'}, status=status.HTTP_400_BAD_REQUEST)

        # Format: District_Area PostCode
        if '_' not in name:
            return Response(
                {'error': 'Format must be: DistrictName_AreaName PostCode (e.g. Dhaka_Mohammadpur 1207)'},
                status=status.HTTP_400_BAD_REQUEST
            )

        district, created = District.objects.get_or_create(
            name=name,
            defaults={'is_default': False, 'created_by': request.user}
        )

        return Response(
            DistrictSerializer(district).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class AddServiceView(APIView):
    """
    POST /api/services/add/
    Body: { "name": "বিয়ে_সাদি in Dhaka" }
    Auth required — users can add custom service options.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        name = request.data.get('name', '').strip()
        if not name:
            return Response({'error': 'Name is required'}, status=status.HTTP_400_BAD_REQUEST)

        service, created = ServiceOption.objects.get_or_create(
            name=name,
            defaults={'is_default': False, 'created_by': request.user}
        )

        return Response(
            ServiceOptionSerializer(service).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


# ─────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────

class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            'status': 'ok',
            'service': 'Any Solution API',
            'version': '1.0.0',
        })
