from rest_framework import serializers
from django.conf import settings
from .models import User, Post, District, ServiceOption


class UserSerializer(serializers.ModelSerializer):
    profile_image = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'phone', 'name', 'profile_image', 'districts', 'services', 'created_at']
        read_only_fields = ['id', 'phone', 'created_at']

    def get_profile_image(self, obj):
        if obj.profile_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_image.url)
            return obj.profile_image.url
        return None


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['name', 'profile_image', 'districts', 'services']

    def update(self, instance, validated_data):
        instance.name = validated_data.get('name', instance.name)
        if 'profile_image' in validated_data:
            # Delete old image to save storage
            if instance.profile_image:
                instance.profile_image.delete(save=False)
            instance.profile_image = validated_data['profile_image']
        if 'districts' in validated_data:
            instance.districts = validated_data['districts']
        if 'services' in validated_data:
            instance.services = validated_data['services']
        instance.save()
        return instance


class PostListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list view — works for both guest and auth users"""
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    user_name = serializers.SerializerMethodField()
    user_profile_image = serializers.SerializerMethodField()
    user_phone = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    short_description = serializers.ReadOnlyField()

    class Meta:
        model = Post
        fields = [
            'id', 'user_id', 'user_name', 'user_profile_image', 'user_phone',
            'service_option', 'description', 'short_description',
            'district', 'image', 'created_at'
        ]

    def get_user_name(self, obj):
        return obj.user.display_name

    def get_user_profile_image(self, obj):
        if obj.user.profile_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.user.profile_image.url)
            return obj.user.profile_image.url
        return None

    def get_user_phone(self, obj):
        # Only expose phone to authenticated users
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.user.phone
        return None

    def get_image(self, obj):
        if obj.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
            return obj.image.url
        return None


class PostCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ['id', 'service_option', 'description', 'district', 'image', 'created_at']
        read_only_fields = ['id', 'created_at']

    def create(self, validated_data):
        user = self.context['request'].user
        post = Post.objects.create(user=user, **validated_data)

        # Auto-add district/service to user's saved list
        if post.district not in user.districts:
            user.districts.append(post.district)
        if post.service_option not in user.services:
            user.services.append(post.service_option)
        user.save(update_fields=['districts', 'services'])

        # Add to global District and ServiceOption tables if new
        District.objects.get_or_create(
            name=post.district,
            defaults={'is_default': False, 'created_by': user}
        )
        ServiceOption.objects.get_or_create(
            name=post.service_option,
            defaults={'is_default': False, 'created_by': user}
        )

        return post


class PostUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ['service_option', 'description', 'district', 'image']

    def update(self, instance, validated_data):
        if 'image' in validated_data and validated_data['image']:
            if instance.image:
                instance.image.delete(save=False)
        return super().update(instance, validated_data)


class SendOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)

    def validate_phone(self, value):
        # Must start with +880 and have 13 chars total
        cleaned = value.replace(' ', '').replace('-', '')
        if not cleaned.startswith('+880'):
            raise serializers.ValidationError('Phone must start with +880')
        if len(cleaned) != 14:
            raise serializers.ValidationError('Invalid Bangladesh phone number (+880XXXXXXXXX)')
        return cleaned


class VerifyOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)
    otp = serializers.CharField(min_length=6, max_length=6)

    def validate_phone(self, value):
        cleaned = value.replace(' ', '').replace('-', '')
        if not cleaned.startswith('+880'):
            raise serializers.ValidationError('Phone must start with +880')
        return cleaned

    def validate_otp(self, value):
        if not value.isdigit():
            raise serializers.ValidationError('OTP must be 6 digits')
        return value


class DistrictSerializer(serializers.ModelSerializer):
    class Meta:
        model = District
        fields = ['id', 'name', 'is_default']


class ServiceOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceOption
        fields = ['id', 'name', 'is_default']
