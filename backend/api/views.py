import uuid
import io
import base64
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from rest_framework import status, viewsets, permissions, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.db import transaction
from django.db.models import Q
from django.core.files.storage import default_storage
from django.core.serializers.json import DjangoJSONEncoder
import json
from .models import User, Shop, Product, Order, Transaction, ShopLog, StudentAnalytics, StudentLog
from .serializers import (
    UserSerializer, UserRegistrationSerializer, UserLoginSerializer,
    ShopSerializer, ProductSerializer, OrderSerializer, TransactionSerializer,
    ShopLogSerializer, StudentAnalyticsSerializer
)
from .utils import convert_uuids_to_str_recursive
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from .authentication import ParentSessionAuthentication  # use dedicated module
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.shortcuts import redirect
from django.conf import settings
import logging
from .payu import build_payu_params, verify_payu_response_hash, generate_txnid
from .payu_verify import verify_payu_transaction

payu_logger = logging.getLogger("api.payu")


class IsPlatformAdmin(permissions.BasePermission):
    message = 'Only admins can do this.'

    def has_permission(self, request, view):
        return getattr(request.user, 'role', None) == 'admin'


class IsShopStaff(permissions.BasePermission):
    message = 'Only shop staff can do this.'

    def has_permission(self, request, view):
        return getattr(request.user, 'role', None) in ('admin', 'shopAdmin')

logger = logging.getLogger(__name__)
import time
from django.db.models import Count, Avg, Sum
from rest_framework.decorators import api_view, permission_classes

# Check if channels is available for WebSocket support
try:
    from channels.layers import get_channel_layer
    from asgiref.sync import async_to_sync
    _channels_available = True
except ImportError:
    _channels_available = False

# Custom media serving view for production
from django.http import FileResponse, Http404, JsonResponse
from django.conf import settings
import os

def serve_media_file(request, path):
    """Serve an uploaded image (normally nginx does this directly). Only real files
    inside MEDIA_ROOT, only image types, never folder listings."""
    if settings.AZURE_STORAGE_CONNECTION_STRING:
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(f"{settings.MEDIA_URL}{path}")
    root = os.path.realpath(settings.MEDIA_ROOT)
    file_path = os.path.realpath(os.path.join(root, path))
    if not file_path.startswith(root + os.sep) or not os.path.isfile(file_path):
        raise Http404('Not found')
    content_types = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
                     '.gif': 'image/gif', '.webp': 'image/webp'}
    content_type = content_types.get(os.path.splitext(file_path)[1].lower())
    if not content_type:
        raise Http404('Not found')
    response = FileResponse(open(file_path, 'rb'), content_type=content_type)
    response['Cache-Control'] = 'public, max-age=31536000'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


class UUIDEncoder(DjangoJSONEncoder):
    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            return str(obj)
        return super().default(obj)


class FileUploadViewSet(viewsets.ViewSet):
    # Only shop staff and admins upload (shop and product photos)
    permission_classes = [permissions.IsAuthenticated, IsShopStaff]

    @action(detail=False, methods=['post'])
    def single(self, request):
        """Upload a photo. The file is opened as an image (the browser's claimed type and
        file name are not trusted) and saved under a random name with the real extension."""
        from PIL import Image
        from django.core.files.base import ContentFile
        file = request.FILES.get('image')
        if not file:
            return Response({'error': 'No image file provided'}, status=status.HTTP_400_BAD_REQUEST)
        if file.size > 5 * 1024 * 1024:
            return Response({'error': 'File size too large. Maximum size is 5MB'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            img = Image.open(file)
            img.verify()  # raises if this is not a valid image
            fmt = (img.format or '').upper()
        except Exception:
            return Response({'error': 'This file is not a valid image'}, status=status.HTTP_400_BAD_REQUEST)
        ext = {'JPEG': 'jpg', 'PNG': 'png', 'GIF': 'gif', 'WEBP': 'webp'}.get(fmt)
        if not ext:
            return Response({'error': 'Only JPEG, PNG, GIF and WebP images are allowed'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            file.seek(0)
            file_path = default_storage.save(f'uploads/{uuid.uuid4().hex}.{ext}', ContentFile(file.read()))
            file_url = default_storage.url(file_path) if hasattr(default_storage, 'url') else f'/media/{file_path}'
            return Response({'filePath': file_url, 'filename': os.path.basename(file_path)}, status=status.HTTP_201_CREATED)
        except Exception as exc:
            logger.error('Upload failed: %s', exc)
            return Response({'error': 'Upload failed'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        # Creating/editing/deleting user records directly is for platform admins only
        # (students edit themselves via update_profile; shop admins have their own actions).
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [permissions.IsAuthenticated(), IsPlatformAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        if getattr(self.request.user, 'role', None) == 'admin' and getattr(self.request.user, 'is_authenticated', False):
            return User.objects.all()
        elif getattr(self.request.user, 'role', None) == 'shopAdmin' and getattr(self.request.user, 'is_authenticated', False):
            return User.objects.filter(shop=self.request.user.shop)
        else:
            if getattr(self.request.user, 'is_authenticated', False):
                return User.objects.filter(id=self.request.user.id)
            return User.objects.none()

    @action(detail=False, methods=['post'], permission_classes=[permissions.AllowAny])
    def login(self, request):
        # Check if login is enabled
        from startup.models import SiteConfiguration
        config = SiteConfiguration.get_config()
        if not config.login_enabled:
            return Response(
                {"error": "Login is currently disabled. Please try again later."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            refresh = RefreshToken.for_user(user)
            
            # Log login for ALL users (students, shop admins, sub-admins, admins)
            try:
                # For users with shops (shop admins, sub-admins)
                if user.shop:
                    ShopLog.objects.create(
                        shop=user.shop,
                        action='user_login',
                        performed_by=user,
                        details={
                            'user_name': user.name,
                            'user_email': user.email,
                            'user_role': user.role,
                            'user_id': str(user.id),
                            'is_sub_admin': getattr(user, 'is_sub_admin', False),
                            'login_time': timezone.now().isoformat(),
                            'ip_address': self._get_client_ip(request),
                            'login_type': 'shop_user'
                        }
                    )
                # For students and other users without shops
                else:
                    # Find the first shop to log to (for system-wide logging)
                    from api.models import Shop
                    default_shop = Shop.objects.first()
                    if default_shop:
                        ShopLog.objects.create(
                            shop=default_shop,
                            action='user_login',
                            performed_by=user,
                            details={
                                'user_name': user.name,
                                'user_email': user.email,
                                'user_role': user.role,
                                'user_id': str(user.id),
                                'is_sub_admin': getattr(user, 'is_sub_admin', False),
                                'login_time': timezone.now().isoformat(),
                                'ip_address': self._get_client_ip(request),
                                'login_type': 'student_user',
                                'note': 'Student login logged to default shop for system-wide tracking'
                            }
                        )
                    else:
                        print(f"[WARNING] No shops found to log user login for {user.email}")
                
                logger.debug(f"[DEBUG] User login logged successfully for {user.email} (role: {user.role})")
                
            except Exception as e:
                print(f"[ERROR] Failed to log user login for {user.email}: {str(e)}")
                # Don't fail the login if logging fails
            
            return Response({
                '_id': str(user.id),
                'name': user.name,
                'email': user.email,
                'role': user.role,
                'shop': user.shop.id if user.shop else None,
                'balance': float(user.balance),
                'is_sub_admin': False,
                'parent_admin': None,
                'token': str(refresh.access_token),
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def _get_client_ip(self, request):
        """Get client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    @action(detail=False, methods=['get'], permission_classes=[permissions.AllowAny])
    def profile(self, request):
        # If regular authenticated user, return real profile
        if getattr(request.user, 'is_authenticated', False):
            serializer = UserSerializer(request.user)
            data = serializer.data
            data['id'] = str(request.user.id)
            if getattr(request.user, 'shop', None):
                data['shop'] = str(request.user.shop.id)
            return Response(data)

        # Parent session (anonymous user with auth set to session_id)
        session_id = getattr(request, 'auth', None)
        if session_id:
            return Response({
                'id': None,
                'name': 'Parent User',
                'email': None,
                'role': 'parent',
                'balance': 0,
                'shop': None,
            })

        # Otherwise unauthorized
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    @action(detail=False, methods=['put'])
    def update_profile(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            old_user_data = {
                'name': request.user.name,
                'email': request.user.email,
                'balance': float(request.user.balance)
            }
            
            serializer.save()
            data = serializer.data
            
            # Log profile updates for shop admins and sub-admins
            if request.user.role in ['shopAdmin', 'admin'] and request.user.shop:
                updated_fields = []
                for field, value in serializer.validated_data.items():
                    if hasattr(request.user, field) and getattr(request.user, field) != value:
                        updated_fields.append(field)
                
                if updated_fields:
                    ShopLog.objects.create(
                        shop=request.user.shop,
                        action='profile_updated',
                        performed_by=request.user,
                        details={
                            'user_name': request.user.name,
                            'user_email': request.user.email,
                            'updated_fields': updated_fields,
                            'old_values': {field: old_user_data.get(field) for field in updated_fields if field in old_user_data},
                            'new_values': {field: getattr(request.user, field) for field in updated_fields if hasattr(request.user, field)}
                        }
                    )
            
            # Ensure UUIDs are converted to strings
            data['id'] = str(request.user.id)
            if request.user.shop:
                data['shop'] = str(request.user.shop.id)
            return Response(data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        """Delete an account only when nothing depends on it.

        Orders, payments and shops are tied to the user with CASCADE, so deleting an
        account with history would silently wipe money records. Refuse with a clear reason.
        """
        target = self.get_object()
        if target.pk == request.user.pk:
            return Response({'error': 'You cannot delete your own account.'}, status=status.HTTP_400_BAD_REQUEST)
        reasons = []
        if target.orders.exists():
            reasons.append('orders')
        if target.transactions.exists():
            reasons.append('payments')
        if target.balance and target.balance != 0:
            reasons.append(f'a wallet balance of ₹{target.balance}')
        if target.administered_shops.exists():
            reasons.append('a shop it manages')
        if reasons:
            return Response({'error': f"{target.name} can't be deleted because the account has "
                                      f"{', '.join(reasons)}. These records must be kept."},
                            status=status.HTTP_409_CONFLICT)
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['delete'], url_path='remove-sub-admin')
    def remove_sub_admin(self, request, pk=None):
        """Remove a shop sub-admin: the login is turned off and unlinked from the shop.
        The account is kept (not deleted) so the shop's activity history stays intact.
        - admin: any shop's sub-admin
        - main shop admin: only sub-admins of their own shop
        """
        role = getattr(request.user, 'role', None)
        if role == 'shopAdmin' and getattr(request.user, 'is_sub_admin', False):
            return Response({'error': 'Only the main shop admin can remove sub-admins.'},
                            status=status.HTTP_403_FORBIDDEN)
        if role not in ('admin', 'shopAdmin'):
            return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        target = User.objects.filter(pk=pk, is_sub_admin=True).first()
        if target is None or (role == 'shopAdmin' and target.shop_id != request.user.shop_id):
            return Response({'error': 'This sub-admin was not found. It may already be removed.'},
                            status=status.HTTP_404_NOT_FOUND)
        shop = target.shop
        target.is_active = False
        target.shop = None
        target.save(update_fields=['is_active', 'shop'])
        if shop is not None:
            try:
                ShopLog.objects.create(shop=shop, action='sub_admin_removed', performed_by=request.user,
                                       details={'email': target.email, 'name': target.name})
            except Exception:
                pass
        return Response({'message': f'{target.name} was removed.'})

    @action(detail=False, methods=['get'])
    def sub_shop_admins(self, request):
        """Get sub-shop admins for a shop.
        - shopAdmin: own shop
        - admin: must provide shop_id query param
        """
        if request.user.role == 'shopAdmin':
            if not request.user.shop:
                return Response({'error': 'No shop associated with this user'}, status=status.HTTP_400_BAD_REQUEST)
            target_shop = request.user.shop
        elif request.user.role == 'admin':
            shop_id = request.query_params.get('shop_id') or request.query_params.get('shop')
            if not shop_id:
                return Response({'error': 'shop_id query parameter is required for admins'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                target_shop = Shop.objects.get(id=shop_id)
            except Shop.DoesNotExist:
                return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        sub_admins = User.objects.filter(shop=target_shop, role='shopAdmin', is_sub_admin=True)
        serializer = UserSerializer(sub_admins, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def sub_shop_admin(self, request):
        """Create a sub-shop admin (shopAdmin: own shop, admin: must provide shop_id)."""
        if request.user.role == 'shopAdmin':
            if not request.user.shop:
                return Response({'error': 'No shop associated with this user'}, status=status.HTTP_400_BAD_REQUEST)
            target_shop = request.user.shop
            parent_admin = request.user
        elif request.user.role == 'admin':
            shop_id = request.data.get('shop_id') or request.data.get('shop')
            if not shop_id:
                return Response({'error': 'shop_id is required for admins'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                target_shop = Shop.objects.get(id=shop_id)
            except Shop.DoesNotExist:
                return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
            parent_admin = None
        else:
            return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        name = request.data.get('name')
        email = request.data.get('email')
        password = request.data.get('password')

        if not all([name, email, password]):
            return Response({'error': 'Name, email, and password are required'}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(email=email).exists():
            return Response({'error': 'A user with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)

        user_data = {
            'name': name,
            'email': email,
            'password': password,
            'confirm_password': password,
            'role': 'shopAdmin',
            'roll_no': f'SUB_ADMIN_{email.split("@")[0]}_{int(time.time())}'
        }

        user_serializer = UserRegistrationSerializer(data=user_data)
        if not user_serializer.is_valid():
            return Response(user_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = user_serializer.save()
            user.shop = target_shop
            user.is_sub_admin = True
            user.parent_admin = parent_admin
            user.is_verified = True
            user.save()

            # Log the sub-admin creation
            ShopLog.objects.create(
                shop=target_shop,
                action='sub_admin_created',
                performed_by=request.user,
                details={
                    'sub_admin_name': user.name,
                    'sub_admin_email': user.email
                }
            )

            return Response({
                'message': 'Sub-shop admin created successfully',
                'user': UserSerializer(user).data
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['delete'])
    def delete_sub_admin(self, request):
        """Delete a sub-shop admin (shopAdmin: own shop, admin: must provide shop_id)."""
        if request.user.role == 'shopAdmin':
            if not request.user.shop:
                return Response({'error': 'No shop associated with this user'}, status=status.HTTP_400_BAD_REQUEST)
            target_shop = request.user.shop
            # Shop admins can only delete their own sub-admins
            if not request.user.is_sub_admin:
                return Response({'error': 'Only main shop admins can delete sub-admins'}, status=status.HTTP_403_FORBIDDEN)
        elif request.user.role == 'admin':
            shop_id = request.data.get('shop_id') or request.data.get('shop')
            if not shop_id:
                return Response({'error': 'shop_id is required for admins'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                target_shop = Shop.objects.get(id=shop_id)
            except Shop.DoesNotExist:
                return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        sub_admin_email = request.data.get('email')
        if not sub_admin_email:
            return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            sub_admin = User.objects.get(
                email=sub_admin_email,
                shop=target_shop,
                role='shopAdmin',
                is_sub_admin=True
            )
            
            # Log the sub-admin deletion
            ShopLog.objects.create(
                shop=target_shop,
                action='sub_admin_deleted',
                performed_by=request.user,
                details={
                    'sub_admin_name': sub_admin.name,
                    'sub_admin_email': sub_admin.email,
                    'deleted_by_role': request.user.role,
                    'deleted_by_name': request.user.name
                }
            )
            
            # Delete the sub-admin
            sub_admin.delete()
            
            return Response({
                'message': 'Sub-shop admin deleted successfully'
            }, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response({'error': 'Sub-shop admin not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def change_shop_admin_password(self, request):
        """Change password for a shop admin user (admin only)"""
        if request.user.role != 'admin':
            return Response({'error': 'Only admins can change shop admin passwords'}, status=status.HTTP_403_FORBIDDEN)
        
        shop_id = request.data.get('shop_id')
        new_password = request.data.get('new_password')
        
        if not shop_id:
            return Response({'error': 'shop_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        if not new_password:
            return Response({'error': 'new_password is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        if len(new_password) < 6:
            return Response({'error': 'Password must be at least 6 characters long'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            shop = Shop.objects.get(id=shop_id)
        except Shop.DoesNotExist:
            return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
        
        if not shop.shop_admin:
            return Response({'error': 'Shop has no admin user'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Change the password
        shop.shop_admin.set_password(new_password)
        shop.shop_admin.save()
        
        # Log the action
        ShopLog.objects.create(
            shop=shop,
            action='admin_password_changed',
            performed_by=request.user,
            details={
                'admin_user': shop.shop_admin.email,
                'changed_by': request.user.email
            }
        )
        
        return Response({
            'message': f'Password changed successfully for shop "{shop.name}" admin',
            'admin_email': shop.shop_admin.email
        }, status=status.HTTP_200_OK)











    @action(detail=False, methods=['post'])
    def shop_admin(self, request):
        """Create a shop admin user and shop"""
        try:
            # Only the main admin can create shop admins
            if request.user.role != 'admin':
                return Response({'error': 'Only admins can create shop admins'}, status=status.HTTP_403_FORBIDDEN)
            # Extract data from request
            shop_name = request.data.get('shopName')
            shop_description = request.data.get('shopDescription')
            shop_location = request.data.get('shopLocation')
            shop_image = request.data.get('shopImage', '')
            admin_name = request.data.get('name')
            admin_email = request.data.get('email')
            admin_password = request.data.get('password')
            final_validity_time = request.data.get('final_validity_time')
            qr_validity_minutes = request.data.get('qr_validity_minutes', request.data.get('qrValidityMinutes', 20))

            # Validate required fields
            if not all([shop_name, shop_description, shop_location, admin_name, admin_email, admin_password]):
                missing_fields = []
                if not shop_name: missing_fields.append('shopName')
                if not shop_description: missing_fields.append('shopDescription')
                if not shop_location: missing_fields.append('shopLocation')
                if not admin_name: missing_fields.append('name')
                if not admin_email: missing_fields.append('email')
                if not admin_password: missing_fields.append('password')
                error_msg = f'Missing required fields: {", ".join(missing_fields)}'
                return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

            # Create shop admin user
            user_data = {
                'name': admin_name,
                'email': admin_email,
                'password': admin_password,
                'confirm_password': admin_password,
                'role': 'shopAdmin',
                'roll_no': f'SHOP_ADMIN_{admin_email.split("@")[0]}'
            }
            
            user_serializer = UserRegistrationSerializer(data=user_data)
            if not user_serializer.is_valid():
                if 'email' in user_serializer.errors and 'unique' in str(user_serializer.errors['email']):
                    return Response({'error': 'A user with this email already exists. Please use a different email address.'}, status=status.HTTP_400_BAD_REQUEST)
                return Response(user_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            # Create user
            user = user_serializer.save()
            user.is_verified = True  # Auto-verify shop admin
            user.save()
            
            # Create shop
            shop_data = {
                'name': shop_name,
                'description': shop_description,
                'location': shop_location,
                'shop_admin_id': user.id,
                'final_validity_time': final_validity_time,
                'next_opening_time': final_validity_time,
                'qr_validity_minutes': qr_validity_minutes,
                'order_flow_enabled': bool(request.data.get('order_flow_enabled', False)),
                'order_flow_stages': request.data.get('order_flow_stages') or [],
            }
            
            # Only add image if it's not empty
            if shop_image and shop_image.strip():
                shop_data['image'] = shop_image
            
            shop_serializer = ShopSerializer(data=shop_data)
            if not shop_serializer.is_valid():
                # Delete the user if shop creation fails
                user.delete()
                return Response(shop_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            shop = shop_serializer.save()
            
            # Update user with shop reference
            user.shop = shop
            user.save()
            
            return Response({
                'message': 'Shop and admin created successfully',
                'shop': ShopSerializer(shop).data,
                'admin': UserSerializer(user).data
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response({'error': f'Failed to create shop admin: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PublicListCacheMixin:
    """Lunch-rush relief: the public shop/product lists are the same for every
    student, so keep each answer for a few seconds in Redis. Staff always get
    fresh data. Stock shown may be up to PUBLIC_LIST_CACHE_SECONDS old; the
    real stock is always checked again when an order is placed."""
    PUBLIC_LIST_CACHE_SECONDS = 3

    def list(self, request, *args, **kwargs):
        from django.core.cache import cache
        if getattr(request.user, 'role', None) in ('admin', 'shopAdmin'):
            return super().list(request, *args, **kwargs)
        key = f'publist:{self.__class__.__name__}:{request.get_full_path()}'
        try:
            data = cache.get(key)
        except Exception:
            data = None
        if data is not None:
            return Response(data)
        response = super().list(request, *args, **kwargs)
        if response.status_code == 200:
            try:
                cache.set(key, response.data, self.PUBLIC_LIST_CACHE_SECONDS)
            except Exception:
                pass
        return response


class ShopViewSet(PublicListCacheMixin, viewsets.ModelViewSet):
    queryset = Shop.objects.all()
    serializer_class = ShopSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        if self.action in ['create', 'destroy']:
            return [permissions.IsAuthenticated(), IsPlatformAdmin()]
        if self.action in ['update', 'partial_update', 'toggle', 'analytics', 'transaction_stats']:
            return [permissions.IsAuthenticated(), IsShopStaff()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = getattr(self.request, 'user', None)
        if getattr(user, 'is_authenticated', False):
            if getattr(user, 'role', None) == 'admin':
                return Shop.objects.all()
            elif getattr(user, 'role', None) == 'shopAdmin' and getattr(user, 'shop', None):
                return Shop.objects.filter(id=user.shop.id)
        # For unauthenticated/parent sessions (homepage), show all shops
        return Shop.objects.all()

    def perform_create(self, serializer):
        shop = serializer.save()
        
        # Log the shop creation
        ShopLog.objects.create(
            shop=shop,
            action='shop_created',
            performed_by=self.request.user,
            details={
                'shop_name': shop.name,
                'shop_admin': shop.shop_admin.name,
                'location': shop.location
            }
        )
        
        return shop

    def perform_update(self, serializer):
        old_shop = self.get_object()
        shop = serializer.save()
        
        # Determine what fields were updated
        updated_fields = []
        for field, value in serializer.validated_data.items():
            if hasattr(old_shop, field) and getattr(old_shop, field) != value:
                updated_fields.append(field)
        
        if updated_fields:
            # Special logging for disabled categories changes
            if 'disabled_categories' in updated_fields:
                old_categories = getattr(old_shop, 'disabled_categories', [])
                new_categories = getattr(shop, 'disabled_categories', [])
                
                ShopLog.objects.create(
                    shop=shop,
                    action='categories_updated',
                    performed_by=self.request.user,
                    details={
                        'old_disabled_categories': old_categories,
                        'new_disabled_categories': new_categories,
                        'categories_added': [cat for cat in new_categories if cat not in old_categories],
                        'categories_removed': [cat for cat in old_categories if cat not in new_categories],
                        'updated_by_role': getattr(self.request.user, 'role', 'unknown')
                    }
                )
            
            # Special logging for final validity time changes
            if 'final_validity_time' in updated_fields:
                old_time = getattr(old_shop, 'final_validity_time', None)
                new_time = getattr(shop, 'final_validity_time', None)
                
                ShopLog.objects.create(
                    shop=shop,
                    action='validity_time_updated',
                    performed_by=self.request.user,
                    details={
                        'old_final_validity_time': old_time.isoformat() if old_time else None,
                        'new_final_validity_time': new_time.isoformat() if new_time else None,
                        'updated_by_role': getattr(self.request.user, 'role', 'unknown')
                    }
                )
            
            # Special logging for QR validity minutes changes
            if 'qr_validity_minutes' in updated_fields:
                old_minutes = getattr(old_shop, 'qr_validity_minutes', None)
                new_minutes = getattr(shop, 'qr_validity_minutes', None)
                
                ShopLog.objects.create(
                    shop=shop,
                    action='qr_validity_updated',
                    performed_by=self.request.user,
                    details={
                        'old_qr_validity_minutes': old_minutes,
                        'new_qr_validity_minutes': new_minutes,
                        'updated_by_role': getattr(self.request.user, 'role', 'unknown')
                    }
                )
            
            # General logging for other updates
            other_fields = [f for f in updated_fields if f not in ['disabled_categories', 'final_validity_time', 'qr_validity_minutes']]
            if other_fields:
                ShopLog.objects.create(
                    shop=shop,
                    action='settings_updated',
                    performed_by=self.request.user,
                    details={
                        'updated_fields': other_fields,
                        'shop_name': shop.name,
                        'updated_by_role': getattr(self.request.user, 'role', 'unknown')
                    }
                )
        
        return shop

    def update(self, request, *args, **kwargs):
        """Allow partial updates (including single-field updates like disabled_categories) via PUT/PATCH."""
        partial = True
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    @action(detail=True, methods=['put', 'post'])
    def toggle(self, request, pk=None):
        shop = self.get_object()
        shop.is_open = not shop.is_open
        shop.save()
        
        # Log the action
        ShopLog.objects.create(
            shop=shop,
            action='toggle_open',
            performed_by=request.user,
            details={'is_open': shop.is_open}
        )
        
        return Response(ShopSerializer(shop).data)

    @action(detail=True, methods=['get'])
    def analytics(self, request, pk=None):
        """Get shop analytics data"""
        try:
            shop = self.get_object()
            
            # Get products count
            total_products = Product.objects.filter(shop=shop).count()
            out_of_stock = Product.objects.filter(shop=shop, stock=0).count()
            
            # Get order statistics
            orders = Order.objects.filter(shop=shop)
            total_orders = orders.count()
            total_paid_orders = orders.filter(is_paid=True).count()
            total_verified_orders = orders.filter(is_verified=True).count()
            total_expired_orders = orders.filter(status='expired').count()
            total_revenue = sum(order.total_price for order in orders.filter(is_paid=True))
            
            # Get daily stats for the last 30 days
            end_date = timezone.now()
            start_date = end_date - timedelta(days=30)
            
            daily_stats = []
            current_date = start_date
            while current_date <= end_date:
                day_orders = orders.filter(created_at__date=current_date.date())
                daily_stats.append({
                    '_id': {'date': current_date.strftime('%Y-%m-%d')},
                    'totalOrders': day_orders.count(),
                    'paidOrders': day_orders.filter(is_paid=True).count(),
                    'verifiedOrders': day_orders.filter(is_verified=True).count(),
                    'expiredOrders': day_orders.filter(status='expired').count(),
                    'revenue': sum(order.total_price for order in day_orders.filter(is_paid=True))
                })
                current_date += timedelta(days=1)
            
            # Get monthly sales for the last 12 months
            monthly_sales = []
            for i in range(12):
                month_date = end_date - timedelta(days=30*i)
                month_orders = orders.filter(
                    created_at__year=month_date.year,
                    created_at__month=month_date.month
                )
                monthly_sales.append({
                    '_id': {'month': month_date.month, 'year': month_date.year},
                    'count': month_orders.count(),
                    'total': sum(order.total_price for order in month_orders.filter(is_paid=True))
                })
            
            # Get top products from order_items JSON
            from collections import defaultdict
            top_products_map = defaultdict(lambda: {'totalSold': 0, 'totalRevenue': Decimal('0')})
            paid_orders = orders.filter(is_paid=True)
            for order in paid_orders:
                items = order.order_items or []
                for item in items:
                    name = item.get('name') or 'Unknown'
                    try:
                        quantity = int(item.get('quantity') or 0)
                    except (TypeError, ValueError):
                        quantity = 0
                    price_val = item.get('price')
                    try:
                        price = Decimal(str(price_val)) if price_val is not None else Decimal('0')
                    except Exception:
                        price = Decimal('0')
                    top_products_map[name]['totalSold'] += quantity
                    top_products_map[name]['totalRevenue'] += (price * quantity)
            
            top_products = [
                {
                    'name': name,
                    'totalSold': data['totalSold'],
                    'totalRevenue': data['totalRevenue']
                }
                for name, data in top_products_map.items()
            ]
            # Sort by revenue desc and limit 10
            top_products.sort(key=lambda x: x['totalRevenue'], reverse=True)
            top_products = top_products[:10]
            
            analytics_data = {
                'totalProducts': total_products,
                'outOfStock': out_of_stock,
                'orderStats': {
                    'totalOrders': total_orders,
                    'totalPaidOrders': total_paid_orders,
                    'totalVerifiedOrders': total_verified_orders,
                    'totalExpiredOrders': total_expired_orders,
                    'totalRevenue': total_revenue
                },
                'dailyStats': daily_stats,
                'monthlySales': monthly_sales,
                'topProducts': top_products
            }
            
            return Response(analytics_data)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

    @action(detail=True, methods=['get'])
    def transaction_stats(self, request, pk=None):
        """Get shop transaction statistics"""
        try:
            shop = self.get_object()
            
            # Get transaction statistics by type
            stats = Transaction.objects.filter(
                order__shop=shop
            ).values('type').annotate(
                count=Count('id'),
                total_amount=Sum('amount'),
                avg_amount=Avg('amount')
            )
            
            # Get daily transaction stats
            end_date = timezone.now()
            start_date = end_date - timedelta(days=30)
            
            daily_stats = []
            current_date = start_date
            while current_date <= end_date:
                day_transactions = Transaction.objects.filter(
                    order__shop=shop,
                    created_at__date=current_date.date()
                )
                
                for transaction_type in ['payment', 'refund']:
                    type_transactions = day_transactions.filter(type=transaction_type)
                    daily_stats.append({
                        '_id': {
                            'date': current_date.strftime('%Y-%m-%d'),
                            'type': transaction_type
                        },
                        'count': type_transactions.count(),
                        'amount': sum(t.amount for t in type_transactions)
                    })
                
                current_date += timedelta(days=1)
            
            transaction_stats = {
                'stats': [
                    {
                        '_id': stat['type'],
                        'count': stat['count'],
                        'totalAmount': stat['total_amount'],
                        'avgAmount': stat['avg_amount']
                    }
                    for stat in stats
                ],
                'dailyStats': daily_stats
            }
            
            return Response(transaction_stats)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

    @action(detail=False, methods=['get'], permission_classes=[permissions.AllowAny])
    def debug(self, request):
        """Debug endpoint to check shops data"""
        try:
            all_shops = Shop.objects.all()
            active_shops = Shop.objects.filter(is_active=True)
            open_shops = Shop.objects.filter(is_open=True)

            is_auth = getattr(request, 'user', None)
            is_auth_flag = getattr(is_auth, 'is_authenticated', False)
            role = getattr(is_auth, 'role', 'anonymous') if is_auth_flag else 'anonymous'

            debug_data = {
                'total_shops': all_shops.count(),
                'active_shops': active_shops.count(),
                'open_shops': open_shops.count(),
                'all_shops_data': [
                    {
                        'id': str(shop.id),
                        'name': shop.name,
                        'is_active': shop.is_active,
                        'is_open': shop.is_open,
                        'location': shop.location
                    } for shop in all_shops
                ],
                'user_authenticated': is_auth_flag,
                'user_role': role,
                'cors_debug': {'origin': request.META.get('HTTP_ORIGIN')}
            }

            response = Response(debug_data)
            return response
        except Exception as e:
            logger.debug(f"DEBUG: Error in debug endpoint: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ProductViewSet(PublicListCacheMixin, viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        
        shop_id = self.request.query_params.get('shop_id') or self.request.query_params.get('shop')
        name = self.request.query_params.get('name')
        
        # For mutation/detail actions, don't filter by is_available so we can update disabled items
        if getattr(self, 'action', None) in ['retrieve', 'update', 'partial_update', 'destroy']:
            if self.request.user.role == 'shopAdmin':
                # Limit to the current shop admin's products
                try:
                    return Product.objects.filter(shop=self.request.user.shop)
                except Exception:
                    return Product.objects.none()
            return Product.objects.all()

        # Shop admins viewing their own shop and admins see ALL products (incl. hidden ones)
        role = getattr(self.request.user, 'role', None)
        user_shop = getattr(self.request.user, 'shop', None) if role == 'shopAdmin' else None
        if shop_id and ((user_shop and str(user_shop.id) == str(shop_id)) or role == 'admin'):
            return Product.objects.filter(shop=shop_id)

        # Public listing: only available products (optionally by shop)
        queryset = Product.objects.filter(is_available=True)
        if shop_id:
            queryset = queryset.filter(shop=shop_id)
        if name:
            queryset = queryset.filter(name__icontains=name)
        return queryset

    def get_permissions(self):
        if self.action in ['list', 'categories']:
            return [permissions.AllowAny()]
        if self.action in ['create', 'update', 'partial_update', 'destroy', 'bulk_update']:
            return [permissions.IsAuthenticated(), IsShopStaff()]
        return [permissions.IsAuthenticated()]

    @action(detail=False, methods=['get'], permission_classes=[permissions.AllowAny])
    def categories(self, request):
        """Return distinct active product categories instantly."""
        cats = list(Product.objects.filter(is_available=True, stock__gt=0).values_list('category', flat=True).distinct())
        sorted_cats = sorted([c.lower() for c in set(cats) if c])
        return Response(["All"] + sorted_cats)

    def perform_create(self, serializer):
        """Log product creation"""
        product = serializer.save()
        
        # Log the product creation with error handling
        try:
            ShopLog.objects.create(
                shop=product.shop,
                action='product_created',
                performed_by=self.request.user,
                details={
                    'product_name': product.name,
                    'product_id': str(product.id),
                    'price': float(product.price),
                    'stock': product.stock,
                    'category': product.category.name if product.category else 'No Category'
                }
            )
            logger.debug(f"[DEBUG] Product creation logged successfully for {product.name}")
            
            # Broadcast product creation via WebSocket
            try:
                from .websocket_utils import broadcast_product_update
                broadcast_product_update(
                    product_id=str(product.id),
                    shop_id=str(product.shop.id),
                    changes={'action': 'created', 'name': product.name, 'price': float(product.price), 'stock': product.stock}
                )
                logger.debug(f"[DEBUG] Product creation broadcasted via WebSocket for {product.name}")
            except Exception as e:
                print(f"[ERROR] Failed to broadcast product creation: {e}")
                
        except Exception as e:
            print(f"[ERROR] Failed to log product creation for {product.name}: {str(e)}")
            # Don't fail the product creation if logging fails
        
        return product

    def perform_update(self, serializer):
        """Log product updates"""
        old_product = self.get_object()
        product = serializer.save()
        
        # Determine what fields were updated
        updated_fields = []
        for field, value in serializer.validated_data.items():
            if hasattr(old_product, field) and getattr(old_product, field) != value:
                updated_fields.append(field)
        
        if updated_fields:
            # Special logging for stock changes
            if 'stock' in updated_fields:
                old_stock = getattr(old_product, 'stock', 0)
                new_stock = getattr(product, 'stock', 0)
                stock_change = new_stock - old_stock
                
                try:
                    ShopLog.objects.create(
                        shop=product.shop,
                        action='stock_updated',
                        performed_by=self.request.user,
                        details={
                            'product_name': product.name,
                            'product_id': str(product.id),
                            'old_stock': old_stock,
                            'new_stock': new_stock,
                            'stock_change': stock_change,
                            'change_type': 'increase' if stock_change > 0 else 'decrease' if stock_change < 0 else 'no_change',
                            'updated_by_role': getattr(self.request.user, 'role', 'unknown')
                        }
                    )
                    logger.debug(f"[DEBUG] Stock update logged successfully for {product.name}")
                    
                    # Broadcast stock update via WebSocket
                    try:
                        from .websocket_utils import broadcast_stock_update
                        broadcast_stock_update(
                            product_id=str(product.id),
                            stock=new_stock,
                            shop_id=str(product.shop.id)
                        )
                        logger.debug(f"[DEBUG] Stock update broadcasted via WebSocket for {product.name}")
                    except Exception as e:
                        print(f"[ERROR] Failed to broadcast stock update: {e}")
                        
                except Exception as e:
                    print(f"[ERROR] Failed to log stock update for {product.name}: {str(e)}")
            
            # General logging for other updates
            if any(field != 'stock' for field in updated_fields):
                try:
                    ShopLog.objects.create(
                        shop=product.shop,
                        action='product_updated',
                        performed_by=self.request.user,
                        details={
                            'product_name': product.name,
                            'product_id': str(product.id),
                            'updated_fields': [f for f in updated_fields if f != 'stock'],
                            'old_values': {field: getattr(old_product, field) for field in updated_fields if field != 'stock' and hasattr(old_product, field)},
                            'new_values': {field: getattr(product, field) for field in updated_fields if field != 'stock' and hasattr(product, field)}
                        }
                    )
                    logger.debug(f"[DEBUG] Product update logged successfully for {product.name}")
                    
                    # Broadcast product update via WebSocket
                    try:
                        from .websocket_utils import broadcast_product_update
                        changes = {field: getattr(product, field) for field in updated_fields if field != 'stock' and hasattr(product, field)}
                        broadcast_product_update(
                            product_id=str(product.id),
                            shop_id=str(product.shop.id),
                            changes=changes
                        )
                        logger.debug(f"[DEBUG] Product update broadcasted via WebSocket for {product.name}")
                    except Exception as e:
                        print(f"[ERROR] Failed to broadcast product update: {e}")
                        
                except Exception as e:
                    print(f"[ERROR] Failed to log product update for {product.name}: {str(e)}")
        
        return product

    def perform_destroy(self, instance):
        """Log product deletion"""
        # Log the product deletion before deleting
        try:
            ShopLog.objects.create(
                shop=instance.shop,
                action='product_deleted',
                performed_by=self.request.user,
                details={
                    'product_name': instance.name,
                    'product_id': str(instance.id),
                    'price': float(instance.price),
                    'stock': instance.stock
                }
            )
            logger.debug(f"[DEBUG] Product deletion logged successfully for {instance.name}")
        except Exception as e:
            print(f"[ERROR] Failed to log product deletion for {instance.name}: {str(e)}")
            # Don't fail the deletion if logging fails
        
        instance.delete()

    def update(self, request, *args, **kwargs):
        """Custom update method to handle product availability updates"""
        try:
            instance = self.get_object()
            
            # For shop admins, ensure they can only update their own shop's products
            if request.user.role == 'shopAdmin':
                if str(instance.shop.id) != str(request.user.shop.id):
                    return Response({'error': 'You can only update products for your own shop'}, status=status.HTTP_403_FORBIDDEN)
            
            # For admins, they can update any product (no additional restrictions needed)
            # The get_queryset method already filters products appropriately
            
            # Always allow partial updates for flexibility
            kwargs['partial'] = True
            serializer = self.get_serializer(instance, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            
            return Response(serializer.data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def partial_update(self, request, *args, **kwargs):
        """Handle PATCH requests for partial updates"""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """Custom create method to validate shop_id for shop admins and admins"""
        try:
            # Get the data
            data = request.data.copy()
            shop_id = data.get('shop_id')
            
            # Validate shop_id for shop admins
            if request.user.role == 'shopAdmin':
                if not shop_id:
                    return Response({'error': 'Shop ID is required for shop admins'}, status=status.HTTP_400_BAD_REQUEST)
                
                # Ensure shop admin can only create products for their own shop
                if str(request.user.shop.id) != str(shop_id):
                    return Response({'error': 'You can only create products for your own shop'}, status=status.HTTP_403_FORBIDDEN)
            
            # For both admin and shopAdmin users, verify shop exists
            if shop_id:
                try:
                    shop = Shop.objects.get(id=shop_id)
                except Shop.DoesNotExist:
                    return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
            
            # Validate shop_id for admins
            elif request.user.role == 'admin':
                if not shop_id:
                    return Response({'error': 'Shop ID is required for admins'}, status=status.HTTP_400_BAD_REQUEST)
                
                # Verify shop exists
                try:
                    shop = Shop.objects.get(id=shop_id)
                except Shop.DoesNotExist:
                    return Response({'error': 'Shop not found'}, status=status.HTTP_404_NOT_FOUND)
            
            # Create the product using perform_create for logging
            serializer = self.get_serializer(data=data)
            serializer.is_valid(raise_exception=True)
            product = self.perform_create(serializer)
            
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def bulk_update(self, request):
        """Bulk update products (e.g., stock, availability, etc.)"""
        try:
            products_data = request.data.get('products', [])
            if not products_data:
                return Response({'error': 'No products data provided'}, status=status.HTTP_400_BAD_REQUEST)
            
            updated_products = []
            failed_products = []
            
            for product_data in products_data:
                try:
                    product_id = product_data.get('id')
                    if not product_id:
                        failed_products.append({'id': 'unknown', 'error': 'Missing product ID'})
                        continue
                    
                    # Get the product
                    try:
                        product = Product.objects.get(id=product_id)
                    except Product.DoesNotExist:
                        failed_products.append({'id': product_id, 'error': 'Product not found'})
                        continue
                    
                    # Check permissions
                    if request.user.role == 'shopAdmin':
                        if str(product.shop.id) != str(request.user.shop.id):
                            failed_products.append({'id': product_id, 'error': 'Access denied'})
                            continue
                    
                    # Update the product
                    old_data = {
                        'stock': product.stock,
                        'is_available': product.is_available,
                        'price': float(product.price)
                    }
                    
                    # Apply updates
                    for field, value in product_data.items():
                        if field != 'id' and hasattr(product, field):
                            setattr(product, field, value)
                    
                    product.save()
                    updated_products.append(product)
                    
                    # Log the bulk update
                    ShopLog.objects.create(
                        shop=product.shop,
                        action='product_bulk_updated',
                        performed_by=request.user,
                        details={
                            'product_name': product.name,
                            'product_id': str(product.id),
                            'updated_fields': [f for f in product_data.keys() if f != 'id'],
                            'old_values': old_data,
                            'new_values': {
                                'stock': product.stock,
                                'is_available': product.is_available,
                                'price': float(product.price)
                            },
                            'bulk_operation': True
                        }
                    )
                    
                except Exception as e:
                    failed_products.append({'id': product_data.get('id', 'unknown'), 'error': str(e)})
            
            # Log the overall bulk operation
            if updated_products:
                ShopLog.objects.create(
                    shop=updated_products[0].shop,
                    action='bulk_operation_completed',
                    performed_by=request.user,
                    details={
                        'operation_type': 'bulk_product_update',
                        'total_products': len(products_data),
                        'successful_updates': len(updated_products),
                        'failed_updates': len(failed_products),
                        'updated_product_ids': [str(p.id) for p in updated_products],
                        'failed_product_details': failed_products
                    }
                )
            
            return Response({
                'message': f'Bulk update completed. {len(updated_products)} products updated, {len(failed_products)} failed.',
                'updated_products': len(updated_products),
                'failed_products': len(failed_products),
                'failed_details': failed_products
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def confirm_payu_order(order, txnid, mihpayid=None, raw_payload=None, request=None):
    """
    Atomically confirm an order paid via PayU:
    1. Idempotency guard: if already paid, skip double processing.
    2. Atomically deduct stock for regular products.
    3. Mark order is_paid=True, paid_at=now, status='pending' (ready for shop preparation).
    4. Record Transaction model with payment_method='payu'.
    5. Log to ShopLog and StudentLog.
    6. Broadcast stock update and order creation event to WebSocket / SSE.
    """
    from django.db.models import F
    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(id=order.id)
        if locked_order.is_paid:
            payu_logger.info("Order %s (%s) already paid. Skipping duplicate confirmation.", locked_order.order_id, locked_order.id)
            return locked_order

        # Stock was already taken at checkout (stock_reserved). Never take it twice.
        from .inventory import order_expiry, try_reserve_order_stock, broadcast_stock, order_lines
        late = locked_order.status != 'pending' or not locked_order.stock_reserved
        if late:
            if try_reserve_order_stock(locked_order):
                # Payment came after the checkout timed out, food is still there: revive the order.
                locked_order.expires_at = order_expiry(locked_order.shop)
                broadcast_stock([str(l['product'].id) for l in order_lines(locked_order)], locked_order.shop_id)
            else:
                # Paid, but the items are gone: record the payment and refund it to the wallet.
                from .order_ops import refund_to_wallet
                locked_order.is_paid = True
                locked_order.paid_at = timezone.now()
                locked_order.status = 'expired'
                locked_order.payment_result = {**(locked_order.payment_result or {}), 'method': 'payu',
                                               'status': 'refunded_to_wallet', 'txnid': txnid,
                                               'mihpayid': mihpayid or ''}
                locked_order.save()
                Transaction.objects.get_or_create(
                    order=locked_order, type='payment',
                    defaults={'user': locked_order.user, 'shop': locked_order.shop,
                              'amount': locked_order.total_price, 'payment_method': 'payu',
                              'status': 'success', 'description': f'PayU payment for order {locked_order.order_id}',
                              'metadata': {'txnid': txnid, 'mihpayid': mihpayid or ''}})
                refund_to_wallet(locked_order, reason='late_payment_refund',
                                 description=f'Order {locked_order.order_id}: payment arrived after the items '
                                             f'sold out, amount credited to wallet.')
                payu_logger.warning("Late PayU payment for %s refunded to wallet", locked_order.order_id)
                return locked_order

        # Mark order paid
        locked_order.is_paid = True
        locked_order.paid_at = timezone.now()
        locked_order.status = 'pending'

        pay_res = locked_order.payment_result or {}
        if not isinstance(pay_res, dict):
            pay_res = {}
        pay_res.update({
            'method': 'payu',
            'status': 'success',
            'txnid': txnid,
            'mihpayid': mihpayid or pay_res.get('mihpayid', ''),
            'verified_at': timezone.now().isoformat(),
        })
        if raw_payload and isinstance(raw_payload, dict):
            safe_payload = {k: v for k, v in raw_payload.items() if k != 'hash'}
            pay_res['payu_response'] = safe_payload

        locked_order.payment_result = pay_res
        locked_order.save()

        # Create Transaction record idempotently
        Transaction.objects.get_or_create(
            order=locked_order,
            type='payment',
            defaults={
                'user': locked_order.user,
                'shop': locked_order.shop,
                'amount': locked_order.total_price,
                'type': 'payment',
                'payment_method': 'payu',
                'status': 'success',
                'description': f'PayU payment for order {locked_order.order_id}',
                'metadata': {'txnid': txnid, 'mihpayid': mihpayid or ''}
            }
        )

        # Log order creation for shop
        ShopLog.objects.create(
            shop=locked_order.shop,
            action='order_created',
            performed_by=locked_order.user if getattr(locked_order.user, 'role', '') != 'student' else None,
            details={
                'order_id': locked_order.order_id,
                'total_price': float(locked_order.total_price),
                'payment_method': 'payu',
                'items_count': len(locked_order.order_items or []),
                'customer_name': getattr(locked_order.user, 'name', '')
            }
        )

        # Log student/staff activity
        if getattr(locked_order.user, 'role', '') in ['student', 'staff']:
            try:
                from .student_logger import log_student_activity
                log_student_activity(
                    user=locked_order.user,
                    action='place_order',
                    description=f'Placed order #{locked_order.order_id} for ₹{locked_order.total_price}',
                    shop=locked_order.shop,
                    order=locked_order,
                    metadata={'payment_method': 'payu', 'total_price': float(locked_order.total_price)},
                    request=request
                )
            except Exception as e:
                payu_logger.warning("Failed to log student activity for order %s: %s", locked_order.order_id, e)

        # Broadcast order event so shop admin dashboard & kitchen see it immediately
        try:
            from .event_bus import publish_order_update
            publish_order_update(locked_order, 'created')
        except Exception:
            pass

        try:
            from .tasks import queue_order_email
            queue_order_email('confirmation', locked_order.id)
        except Exception:
            pass
        payu_logger.info("Order %s confirmed successfully via PayU (txnid=%s, mihpayid=%s)", locked_order.order_id, txnid, mihpayid)
        return locked_order


@method_decorator(csrf_exempt, name='dispatch')
class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def initialize_request(self, request, *args, **kwargs):
        req = super().initialize_request(request, *args, **kwargs)
        if any(p in getattr(request, 'path', '') for p in ['/payu/success', '/payu/failure', '/payu/webhook']):
            req.authenticators = ()
        return req

    def get_permissions(self):
        # Allow parent sessions and PayU webhooks/redirects to access without JWT
        action = getattr(self, 'action', None)
        if action in ['create', 'myorders', 'verify_payment', 'payu_success', 'payu_failure', 'payu_webhook']:
            return [permissions.AllowAny()]
        if action in self.STAFF_ONLY_ACTIONS:
            return [permissions.IsAuthenticated(), IsShopStaff()]
        return super().get_permissions()

    # Only admins / shop admins may change orders or hand food out.
    STAFF_ONLY_ACTIONS = {
        'update', 'partial_update', 'verify', 'reject', 'mark_item_bought', 'search', 'shop',
        'scan_qr', 'scan_qr_code', 'update_expiry', 'set_stage',
    }

    def get_authenticators(self):
        # Bypass JWT authentication for PayU browser redirects and S2S webhooks
        action = getattr(self, 'action', None)
        if action in ['payu_success', 'payu_failure', 'payu_webhook']:
            return []
        return super().get_authenticators()

    def get_queryset(self):
        role = getattr(self.request.user, 'role', None)
        if role == 'admin' and getattr(self.request.user, 'is_authenticated', False):
            return Order.objects.all()
        if role == 'shopAdmin' and getattr(self.request.user, 'is_authenticated', False):
            # Shop staff only ever see their own shop's orders
            return Order.objects.filter(shop_id=getattr(self.request.user, 'shop_id', None))
        if getattr(self.request.user, 'is_authenticated', False):
            return Order.objects.filter(user=self.request.user)
        # For parent session, no listing here (use myorders which returns [])
        return Order.objects.none()

    def _get_or_create_parent_guest_user(self) -> User:
        # A shared guest user for parent sessions
        email = 'parent-guest@kiosk.local'
        roll_no = 'PARENT_GUEST'
        defaults = {
            'username': 'parent_guest',
            'name': 'Parent Guest',
            'role': 'student',
            'is_verified': True,
        }
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            user = User.objects.create_user(email=email, password=None, roll_no=roll_no, **defaults)
        return user

    @action(detail=False, methods=['get'])
    def search(self, request):
        """Admin/ShopAdmin search for orders by code or date/user.
        Query params: q (order code/user), date (YYYY-MM-DD), shop_id (optional)
        """
        try:
            if getattr(request.user, 'role', None) not in ['admin', 'shopAdmin']:
                return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

            qs = self.get_queryset().order_by('-created_at')
            q = request.query_params.get('q')
            date = request.query_params.get('date')
            shop_id = request.query_params.get('shop_id')
            if q:
                from django.db.models import Q
                qs = qs.filter(Q(order_id__icontains=q) | Q(user__email__icontains=q) | Q(user__name__icontains=q))
            if date:
                try:
                    from datetime import datetime
                    d = datetime.fromisoformat(date)
                    qs = qs.filter(created_at__date=d.date())
                except Exception:
                    pass
            if shop_id:
                qs = qs.filter(shop__id=shop_id)
            data = OrderSerializer(qs[:50], many=True).data
            return Response({'results': data})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject an order and refund wallet if paid by balance."""
        try:
            user = request.user
            
            # Check user role
            user_role = getattr(user, 'role', None)
            logger.debug(f"[DEBUG] Reject order - User: {getattr(user, 'email', 'unknown')}, Role: {user_role}")
            
            # Allow admin, shopAdmin, and sub-admins
            if user_role not in ['admin', 'shopAdmin']:
                print(f"[ERROR] User role '{user_role}' not authorized to reject orders")
                return Response({
                    'error': 'Forbidden - Only admins and shop admins can reject orders',
                    'user_role': user_role
                }, status=status.HTTP_403_FORBIDDEN)

            try:
                order = self.get_object()
            except Exception:
                try:
                    order = self.get_queryset().get(order_id=pk)
                except Order.DoesNotExist:
                    return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
            
            # Shop context check - ensure shop admin can only reject orders from their shop
            if user_role == 'shopAdmin':
                user_shop_id = str(user.shop.id) if hasattr(user, 'shop') and user.shop else None
                order_shop_id = str(order.shop.id)
                
                if user_shop_id != order_shop_id:
                    print(f"[ERROR] Shop admin trying to reject order from different shop")
                    return Response({
                        'error': 'You can only reject orders from your own shop'
                    }, status=status.HTTP_403_FORBIDDEN)

            if order.status in ['expired', 'completed']:
                # No-op: already finalized; return current state for idempotency
                return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)

            from .order_ops import refund_to_wallet
            from .inventory import broadcast_stock, release_order_stock
            with transaction.atomic():
                order = Order.objects.select_for_update().select_related('user', 'shop').get(pk=order.pk)
                if order.status in ['expired', 'completed', 'cancelled'] or order.is_verified:
                    return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)
                # Refund paid orders to the wallet exactly once, and give the stock back
                if order.is_paid:
                    refund_to_wallet(order, reason='admin_reject', tx_type='refund',
                                     description=f'Refund for rejected order {order.order_id}')
                broadcast_stock(release_order_stock(order), order.shop_id)
                # Mark order as expired and unpaid after refund so it won't reappear in verification queue
                order.status = 'expired'
                order.is_verified = False
                order.is_paid = False
                # Optionally annotate payment_result to reflect refund
                try:
                    pr = order.payment_result or {}
                    pr.update({'status': 'refunded', 'refunded_at': timezone.now().isoformat()})
                    order.payment_result = pr
                except Exception:
                    pass
                order.save()
                # Always record a cancellation transaction for audit trail (amount 0 when no refund)
                try:
                    performer = getattr(request, 'user', None)
                    performer_name = getattr(performer, 'name', getattr(performer, 'username', '')) if performer else 'System'
                    performer_email = getattr(performer, 'email', '') if performer else ''
                    performer_role = getattr(performer, 'role', '') if performer else ''
                    Transaction.objects.create(
                        user=order.user,
                        shop=order.shop,
                        order=order,
                        amount=0,
                        type='cancellation',
                        status='success',
                        description=f"Order {order.order_id} rejected by {performer_name}",
                        metadata={
                            'cancelled_by': {
                                'id': str(getattr(performer, 'id', '')) if performer else None,
                                'name': performer_name,
                                'email': performer_email,
                                'role': performer_role,
                            }
                        }
                    )
                except Exception:
                    pass
            # Log the rejection in shop logs
            try:
                ShopLog.objects.create(
                    shop=order.shop,
                    action='order_rejected',
                    performed_by=request.user,
                    details={
                        'order_id': order.order_id,
                        'total_price': float(order.total_price),
                        'rejected_at': timezone.now().isoformat(),
                        'reason': 'admin_reject',
                    }
                )
            except Exception:
                pass
            # Broadcast update so clients refresh order state in real-time
            try:
                from .websocket_utils import broadcast_order_verification
                order_data = OrderSerializer(order).data
                broadcast_order_verification(
                    order_id=str(order.id),
                    shop_id=str(order.shop.id),
                    order_data=order_data
                )
            except Exception:
                pass
            return Response(OrderSerializer(order).data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['get'])
    def bill(self, request, pk=None):
        """Return a simple bill HTML for the order."""
        try:
            try:
                order = self.get_object()
            except Exception:
                order = self.get_queryset().get(order_id=pk)

            items_html = ''.join([
                f"<tr><td style='padding:6px 8px;border:1px solid #e5e7eb'>{i.get('name')}</td>"
                f"<td style='padding:6px 8px;border:1px solid #e5e7eb;text-align:right'>{i.get('quantity')}</td>"
                f"<td style='padding:6px 8px;border:1px solid #e5e7eb;text-align:right'>₹{i.get('price')}</td>"
                f"<td style='padding:6px 8px;border:1px solid #e5e7eb;text-align:right'>₹{float(i.get('price'))*int(i.get('quantity'))}</td></tr>"
                for i in (order.order_items or [])
            ])
            # Prefer paid time if available; fall back to created time
            display_dt = order.paid_at or order.created_at
            try:
                # Determine timezone preference: query param tz, header X-Timezone, env var LOCAL_TIME_ZONE,
                # else Django settings.TIME_ZONE, else UTC
                from django.conf import settings as django_settings
                try:
                    from zoneinfo import ZoneInfo
                    tz_param = request.query_params.get('tz') or request.GET.get('tz')
                    tz_header = request.headers.get('X-Timezone') or request.META.get('HTTP_X_TIMEZONE')
                    tz_name = (tz_param or tz_header or os.environ.get('LOCAL_TIME_ZONE') 
                               or getattr(django_settings, 'TIME_ZONE', 'UTC'))
                    local_dt = display_dt.astimezone(ZoneInfo(tz_name))
                except Exception:
                    # Fallback to Django's timezone helper (uses settings.TIME_ZONE)
                    local_dt = timezone.localtime(display_dt)
            except Exception:
                local_dt = display_dt

            display_dt_str = local_dt.strftime('%Y-%m-%d %I:%M %p %Z')

            discount_rows = ''
            if order.discount_amount and order.discount_amount > 0:
                offer_name = order.offer_code or order.offer_title or 'Offer'
                cell = "style='text-align:right;padding:8px;border:1px solid #e5e7eb'"
                discount_rows = (f"<tr><td colspan='3' {cell}>Item total</td><td {cell}>₹{order.subtotal}</td></tr>"
                                 f"<tr><td colspan='3' style='text-align:right;padding:8px;border:1px solid #e5e7eb;color:#047857'>Offer discount ({offer_name})</td>"
                                 f"<td style='text-align:right;padding:8px;border:1px solid #e5e7eb;color:#047857'>− ₹{order.discount_amount}</td></tr>")
            html = f"""
<!doctype html>
<html><head><meta charset='utf-8'><title>REC Food bill {order.order_id}</title></head>
<body style='font-family:Arial,Helvetica,sans-serif;color:#111827'>
  <div style='max-width:720px;margin:24px auto;padding:16px;border:1px solid #e5e7eb;border-radius:8px'>
    <div style='font-size:13px;color:#6d28d9;font-weight:700;letter-spacing:.02em'>REC Food · Rajalakshmi Engineering College</div>
    <h2 style='margin:4px 0 8px 0'>Bill</h2>
    <div style='font-size:14px;color:#374151'>
      <div><strong>Order ID:</strong> {order.order_id}</div>
      <div><strong>Date:</strong> {display_dt_str}</div>
      <div><strong>Shop:</strong> {order.shop.name}</div>
      <div><strong>Customer:</strong> {order.user.name}</div>
    </div>
    <table style='width:100%;border-collapse:collapse;margin-top:12px;font-size:14px'>
      <thead>
        <tr style='background:#f3f4f6'>
          <th style='text-align:left;padding:8px;border:1px solid #e5e7eb'>Item</th>
          <th style='text-align:right;padding:8px;border:1px solid #e5e7eb'>Qty</th>
          <th style='text-align:right;padding:8px;border:1px solid #e5e7eb'>Price</th>
          <th style='text-align:right;padding:8px;border:1px solid #e5e7eb'>Total</th>
        </tr>
      </thead>
      <tbody>
        {items_html}
      </tbody>
      <tfoot>
        {discount_rows}
        <tr>
          <td colspan='3' style='text-align:right;padding:8px;border:1px solid #e5e7eb'><strong>{'Amount paid' if order.is_paid else 'Grand Total'}</strong></td>
          <td style='text-align:right;padding:8px;border:1px solid #e5e7eb'><strong>₹{order.total_price}</strong></td>
        </tr>
      </tfoot>
    </table>
  </div>
</body></html>
"""
            return Response({'html': html})
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def perform_update(self, serializer):
        """Log order updates"""
        old_order = self.get_object()
        order = serializer.save()
        
        # Determine what fields were updated
        updated_fields = []
        for field, value in serializer.validated_data.items():
            if hasattr(old_order, field) and getattr(old_order, field) != value:
                updated_fields.append(field)
        
        if updated_fields:
            # Special logging for status changes
            if 'status' in updated_fields:
                old_status = getattr(old_order, 'status', 'unknown')
                new_status = getattr(order, 'status', 'unknown')
                
                ShopLog.objects.create(
                    shop=order.shop,
                    action='order_status_changed',
                    performed_by=self.request.user,
                    details={
                        'order_id': order.order_id,
                        'old_status': old_status,
                        'new_status': new_status,
                        'total_price': float(order.total_price),
                        'customer_name': order.user.name if order.user else 'Unknown',
                        'changed_by_role': getattr(self.request.user, 'role', 'unknown'),
                        'changed_by_name': getattr(self.request.user, 'name', 'Unknown')
                    }
                )
                
                # Broadcast order status update via WebSocket
                try:
                    from .websocket_utils import broadcast_order_update
                    broadcast_order_update(
                        order_id=str(order.id),
                        status=new_status,
                        shop_id=str(order.shop.id)
                    )
                    logger.debug(f"[DEBUG] Order status update broadcasted via WebSocket for order {order.order_id}")
                except Exception as e:
                    print(f"[ERROR] Failed to broadcast order status update: {e}")
            
            # Special logging for verification changes
            if 'is_verified' in updated_fields:
                old_verified = getattr(old_order, 'is_verified', False)
                new_verified = getattr(order, 'is_verified', False)
                
                if new_verified and not old_verified:
                    # Order was verified
                    ShopLog.objects.create(
                        shop=order.shop,
                        action='order_verified',
                        performed_by=self.request.user,
                        details={
                            'order_id': order.order_id,
                            'total_price': float(order.total_price),
                            'verified_at': order.verified_at.isoformat() if hasattr(order, 'verified_at') and order.verified_at else None,
                            'verifier_role': getattr(self.request.user, 'role', 'unknown'),
                            'verifier_name': getattr(self.request.user, 'name', 'Unknown'),
                            'customer_name': order.user.name if order.user else 'Unknown'
                        }
                    )
                elif old_verified and not new_verified:
                    # Order was unverified
                    ShopLog.objects.create(
                        shop=order.shop,
                        action='order_unverified',
                        performed_by=self.request.user,
                        details={
                            'order_id': order.order_id,
                            'total_price': float(order.total_price),
                            'unverified_by_role': getattr(self.request.user, 'role', 'unknown'),
                            'unverified_by_name': getattr(self.request.user, 'name', 'Unknown'),
                            'customer_name': order.user.name if order.user else 'Unknown'
                        }
                    )
            
            # General logging for other updates
            other_fields = [f for f in updated_fields if f not in ['status', 'is_verified']]
            if other_fields:
                ShopLog.objects.create(
                    shop=order.shop,
                    action='order_updated',
                    performed_by=self.request.user,
                    details={
                        'order_id': order.order_id,
                        'updated_fields': other_fields,
                        'old_values': {field: getattr(old_order, field) for field in other_fields if hasattr(old_order, field)},
                        'new_values': {field: getattr(order, field) for field in other_fields if hasattr(order, field)}
                    }
                )
        
        return order

    def destroy(self, request, *args, **kwargs):
        from .inventory import broadcast_stock, release_order_stock
        order = self.get_object()  # students only see their own orders
        is_staff = getattr(request.user, 'role', None) in ('admin', 'shopAdmin')
        with transaction.atomic():
            locked = Order.objects.select_for_update().get(pk=order.pk)
            if locked.is_paid and locked.status == 'pending':
                return Response({'error': 'A paid order that is not collected yet cannot be deleted. '
                                          'Ask the shop to reject it for a refund.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if locked.is_paid and not is_staff:
                return Response({'error': 'Paid orders are kept as your receipt and cannot be deleted.'},
                                status=status.HTTP_400_BAD_REQUEST)
            changed = release_order_stock(locked)
            broadcast_stock(changed, locked.shop_id)
            self.perform_destroy(locked)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def perform_destroy(self, instance):
        """Log order deletion"""
        # Log the order deletion before deleting
        ShopLog.objects.create(
            shop=instance.shop,
            action='order_deleted',
            performed_by=self.request.user,
            details={
                'order_id': instance.order_id,
                'total_price': float(instance.total_price),
                'customer_name': instance.user.name if instance.user else 'Unknown'
            }
        )
        
        instance.delete()

    def create(self, request, *args, **kwargs):
        """Create a single-shop order (checkout).

        Rush-safe: prices come from the database, and stock, wallet and the order
        row are written in ONE transaction, so an order either fully happens or
        not at all. Two students buying the last item at the same moment cannot
        both get it, and a wallet can never be spent twice.
        """
        from django.db import IntegrityError
        from startup.models import SiteConfiguration
        from .inventory import (
            InsufficientBalance, broadcast_stock, debit_wallet, items_json, money,
            next_order_id, order_expiry, reserve_stock, validate_cart,
        )

        config = SiteConfiguration.get_config()
        if not config.ordering_enabled:
            return Response({"error": "Ordering is currently disabled. Please try again later."},
                            status=status.HTTP_403_FORBIDDEN)

        payment_method = request.data.get('paymentMethod', 'balance')
        if payment_method not in ('balance', 'payu', 'razorpay'):
            return Response({'error': 'Invalid payment method'}, status=status.HTTP_400_BAD_REQUEST)

        if getattr(request.user, 'is_authenticated', False):
            acting_user = request.user
            if acting_user.role == 'student' and not config.is_ordering_allowed(
                    year=acting_user.year, department=acting_user.department):
                return Response({"error": "Ordering is currently restricted for your year or department. "
                                          "Please contact administration."},
                                status=status.HTTP_403_FORBIDDEN)
        elif getattr(request, 'auth', None):
            if payment_method == 'balance':
                return Response({'error': 'Parent session cannot pay with balance.'},
                                status=status.HTTP_400_BAD_REQUEST)
            acting_user = self._get_or_create_parent_guest_user()
        else:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_401_UNAUTHORIZED)

        if payment_method == 'razorpay' and not getattr(settings, 'RAZORPAY_KEY_ID', ''):
            return Response({'error': 'Razorpay is not enabled.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            shop, lines, total = validate_cart(request.data.get('order_items'), request.data.get('shop_id'))
        except serializers.ValidationError as exc:
            detail = exc.detail[0] if isinstance(exc.detail, list) else exc.detail
            return Response({'error': str(detail)}, status=status.HTTP_400_BAD_REQUEST)

        # Offers: server decides the discount (coupon code or best automatic offer)
        from .offers import OfferError, pick_offer, redeem
        subtotal = total
        try:
            offer, discount, _msg = pick_offer(shop, acting_user if getattr(acting_user, 'pk', None) else None,
                                               subtotal, request.data.get('offer_code'))
        except OfferError as exc:
            return Response({'error': str(exc), 'code': 'OFFER_INVALID'}, status=status.HTTP_400_BAD_REQUEST)
        total = money(subtotal - discount)

        client_total = request.data.get('total_price')
        if client_total is not None:
            try:
                if abs(money(client_total) - total) > Decimal('0.01'):
                    return Response({'error': f'Prices have changed. New total is ₹{total}. '
                                              'Please refresh your cart.',
                                     'code': 'PRICE_CHANGED', 'total_price': str(total)},
                                    status=status.HTTP_409_CONFLICT)
            except Exception:
                return Response({'error': 'Invalid total price'}, status=status.HTTP_400_BAD_REQUEST)

        order = None
        new_balance = None
        for attempt in range(3):
            try:
                with transaction.atomic():
                    order = Order.objects.create(
                        order_id=next_order_id(),
                        user=acting_user,
                        shop=shop,
                        order_items=items_json(lines, shop),
                        total_price=total,
                        expires_at=order_expiry(shop),
                        stock_reserved=True,
                        status='pending',
                        payment_result={'method': payment_method, 'status': 'pending'},
                        subtotal=subtotal,
                        discount_amount=discount,
                        offer_title=offer.title if offer else '',
                        offer_code=offer.code if offer else '',
                        # Status steps only when the shop is made-to-order AND the cart has an
                        # item that is cooked after ordering (ready items keep the normal flow).
                        flow_stages=(list(shop.order_flow_stages or [])
                                     if shop.order_flow_enabled and any(l['product'].made_to_order for l in lines)
                                     else []),
                    )
                    if offer and redeem(offer, acting_user, order, subtotal) != discount:
                        raise OfferError('This offer just changed. Please review your cart.')
                    if payment_method == 'balance':
                        new_balance = debit_wallet(acting_user.id, total)
                        order.is_paid = True
                        order.paid_at = timezone.now()
                        order.payment_result = {'method': 'balance', 'status': 'success'}
                        order.save(update_fields=['is_paid', 'paid_at', 'payment_result', 'updated_at'])
                        Transaction.objects.create(
                            user=acting_user, shop=shop, order=order, amount=total,
                            type='payment', payment_method='balance', status='success',
                            description=f'Payment for order {order.order_id}',
                        )
                        ShopLog.objects.create(
                            shop=shop, action='order_created',
                            performed_by=acting_user if acting_user.role != 'student' else None,
                            details={'order_id': order.order_id, 'total_price': float(total),
                                     'payment_method': 'balance', 'items_count': len(lines),
                                     'customer_name': acting_user.name},
                        )
                    # Take stock LAST: the product row stays locked only until commit
                    # (a few ms), so a popular item doesn't make everyone queue.
                    reserve_stock(lines)
                    broadcast_stock([str(l['product'].id) for l in lines], shop.id)
                break
            except InsufficientBalance:
                return Response({'error': 'Insufficient balance'}, status=status.HTTP_400_BAD_REQUEST)
            except OfferError as exc:
                return Response({'error': str(exc), 'code': 'OFFER_INVALID'}, status=status.HTTP_409_CONFLICT)
            except serializers.ValidationError as exc:
                detail = exc.detail[0] if isinstance(exc.detail, list) else exc.detail
                return Response({'error': str(detail)}, status=status.HTTP_409_CONFLICT)
            except IntegrityError:
                # Order number clash (only possible if Redis was reset mid-day): try again.
                if attempt == 2:
                    raise
                continue

        if payment_method == 'balance':
            try:
                from api.tasks import send_wallet_update
                send_wallet_update(user_id=str(acting_user.id), balance=float(new_balance),
                                   change=-float(total), transaction_type='order_payment')
            except Exception:
                pass
            try:
                from .event_bus import publish_order_update
                publish_order_update(order, 'created')
            except Exception:
                pass
            try:
                from .tasks import queue_order_email
                queue_order_email('confirmation', order.id)
            except Exception:
                pass
            if acting_user.role in ['student', 'staff']:
                try:
                    from .student_logger import log_student_activity
                    log_student_activity(user=acting_user, action='place_order',
                                         description=f'Placed order #{order.order_id} for ₹{total}',
                                         shop=shop, order=order,
                                         metadata={'payment_method': 'balance', 'total_price': float(total)},
                                         request=request)
                except Exception:
                    pass
            order_data = self.get_serializer(order).data
            order_data['_id'] = str(order_data['id'])
            return Response({'message': 'Order created successfully', 'order': order_data},
                            status=status.HTTP_201_CREATED)

        if payment_method == 'payu':
            txnid = generate_txnid(order.order_id)
            payu_params = build_payu_params(order, order.user, txnid=txnid)
            order.payment_result = {'method': 'payu', 'status': 'pending', 'txnid': txnid}
            order.save(update_fields=['payment_result', 'updated_at'])
            order_data = self.get_serializer(order).data
            order_data['_id'] = str(order_data['id'])
            payu_url = getattr(settings, 'PAYU_BASE_URL', 'https://secure.payu.in/_payment')
            return Response({
                'message': 'PayU order initiated successfully',
                'order': order_data,
                'payu_url': payu_url, 'payu_params': payu_params,
                'action': payu_url, 'params': payu_params,
                'order_id': order.order_id,
            }, status=status.HTTP_201_CREATED)

        # razorpay
        import razorpay
        try:
            if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
                return Response({'error': 'Razorpay is not enabled.'}, status=status.HTTP_400_BAD_REQUEST)
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            razorpay_order = client.order.create({
                'amount': int(total * 100), 'currency': 'INR',
                'receipt': f'order_{uuid.uuid4().hex[:8]}', 'payment_capture': 1,
            })
        except Exception as exc:
            logger.error('Razorpay order create failed: %s', exc)
            return Response({'error': 'Payment gateway is not reachable. Please try again.'},
                            status=status.HTTP_502_BAD_GATEWAY)
        order.payment_result = {'method': 'razorpay', 'status': 'pending',
                                'razorpay_order_id': razorpay_order['id']}
        order.save(update_fields=['payment_result', 'updated_at'])
        order_data = self.get_serializer(order).data
        order_data['_id'] = str(order_data['id'])
        return Response({'message': 'Order created successfully', 'order': order_data,
                         'razorpay_order_id': razorpay_order['id'],
                         'razorpayKeyId': settings.RAZORPAY_KEY_ID}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def set_stage(self, request, pk=None):
        """Made-to-order: shop staff move an order to one of its status steps
        (body: {"stage": "<key>"}; "" = back to "order placed")."""
        stage = str(request.data.get('stage', '')).strip()
        with transaction.atomic():
            try:
                order = Order.objects.select_for_update().select_related('shop').get(pk=pk)
            except (Order.DoesNotExist, ValueError, Exception):
                return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
            if request.user.role == 'shopAdmin' and str(getattr(request.user, 'shop_id', '')) != str(order.shop_id):
                return Response({'error': 'You can only update orders of your own shop'}, status=status.HTTP_403_FORBIDDEN)
            if not order.flow_stages:
                return Response({'error': 'This order has no status steps'}, status=status.HTTP_400_BAD_REQUEST)
            if not order.is_paid or order.status != 'pending' or order.is_verified:
                return Response({'error': 'Only paid orders that are not collected yet can be updated'},
                                status=status.HTTP_400_BAD_REQUEST)
            stages = {st.get('key'): st for st in order.flow_stages}
            if stage and stage not in stages:
                return Response({'error': 'Unknown status step'}, status=status.HTTP_400_BAD_REQUEST)
            now = timezone.now()
            order.flow_stage = stage
            order.flow_history = list(order.flow_history or []) + [{
                'key': stage, 'label': stages[stage]['label'] if stage else 'Order placed',
                'at': now.isoformat(), 'by': getattr(request.user, 'name', '') or request.user.email,
            }]
            # The shop is working on it: give the student the normal pickup window from now,
            # so a meal that takes long to cook is never auto-expired and refunded meanwhile.
            order.expires_at = max(order.expires_at, now + timedelta(minutes=order.shop.qr_validity_minutes))
            order.save(update_fields=['flow_stage', 'flow_history', 'expires_at', 'updated_at'])
            if stage and stage == order.flow_stages[-1].get('key'):
                from .tasks import queue_order_email
                queue_order_email('ready', order.id)  # last step = ready to collect
        try:
            from .event_bus import publish_order_update
            publish_order_update(order, 'stage')
        except Exception:
            pass
        data = self.get_serializer(order).data
        data['_id'] = str(data['id'])
        return Response(data)

    @action(detail=False, methods=['get'], permission_classes=[permissions.AllowAny])
    def myorders(self, request):
        """Get orders for the current user or return empty for parent session"""
        try:
            # Parent session (anonymous) should get empty list
            if not getattr(request.user, 'is_authenticated', False):
                return Response([])

            orders = Order.objects.filter(user=request.user).order_by('-created_at')

            # Expire overdue paid orders (locked, refund-once; same code as the background job)
            from .order_ops import expire_paid_order
            for pk in Order.objects.filter(user=request.user, is_paid=True, is_verified=False, status='pending',
                                           expires_at__lt=timezone.now()).values_list('pk', flat=True)[:50]:
                try:
                    expire_paid_order(pk)
                except Exception as exc:
                    logger.error('Failed to expire order %s: %s', pk, exc)
            orders = Order.objects.filter(user=request.user).select_related('shop').order_by('-created_at')

            # Group multi-shop sibling orders by their combined QR string (identical across siblings)
            grouped = {}
            for order in orders:
                qr_key = None
                try:
                    payload = json.loads(order.qr_code or '{}')
                    if isinstance(payload, dict) and payload.get('type') == 'multi_order':
                        qr_key = order.qr_code
                except Exception:
                    pass

                if qr_key is None:
                    # Treat as standalone entry (single shop order)
                    grouped_key = f"single::{order.id}"
                    grouped[grouped_key] = {
                        '_id': str(order.id),
                        'order_id': order.order_id,
                        'total_price': float(order.total_price),
                        'is_paid': order.is_paid,
                        'is_verified': order.is_verified,
                        'bill_printed_at': order.bill_printed_at.isoformat() if order.bill_printed_at else None,
                        'bill_station_name': order.bill_station.name if order.bill_printed_at and order.bill_station_id else '',
                        'status': order.status,
                        'order_items': order.order_items,
                        'qr_code': order.qr_code,
                        'qr_valid_until': order.qr_valid_until.isoformat() if order.qr_valid_until else None,
                        'balance_amount': float(order.balance_amount),
                        'final_validity': order.final_validity.isoformat() if order.final_validity else None,
                        'createdAt': order.created_at.isoformat() if order.created_at else None,
                        'payment_result': order.payment_result,
                    }
                    continue

                # Initialize group entry if first time seen
                if qr_key not in grouped:
                    grouped[qr_key] = {
                        '_id': str(order.id),  # representative id for details routing
                        'order_id': order.order_id,
                        'total_price': 0.0,
                        'is_paid': True,      # will be ANDed across siblings
                        'is_verified': True,  # will be ANDed across siblings
                        'status': 'pending',
                        'order_items': [],
                        'qr_code': order.qr_code,
                        'qr_valid_until': order.qr_valid_until.isoformat() if order.qr_valid_until else None,
                        'balance_amount': 0.0,
                        'final_validity': order.final_validity.isoformat() if order.final_validity else None,
                        'createdAt': order.created_at.isoformat() if order.created_at else None,
                        'payment_result': order.payment_result,
                        '_order_statuses': [],  # internal helper
                    }

                entry = grouped[qr_key]
                entry['total_price'] += float(order.total_price)
                entry['is_paid'] = entry['is_paid'] and order.is_paid
                entry['is_verified'] = entry['is_verified'] and order.is_verified
                entry['order_items'].extend(order.order_items or [])
                entry['balance_amount'] += float(order.balance_amount or 0)
                entry['_order_statuses'].append(order.status)

                # Keep earliest qr_valid_until within the group
                if order.qr_valid_until:
                    if not entry['qr_valid_until']:
                        entry['qr_valid_until'] = order.qr_valid_until.isoformat()
                    else:
                        try:
                            from datetime import datetime
                            current = datetime.fromisoformat(entry['qr_valid_until'].replace('Z', '+00:00'))
                            if order.qr_valid_until < current:
                                entry['qr_valid_until'] = order.qr_valid_until.isoformat()
                        except Exception:
                            entry['qr_valid_until'] = order.qr_valid_until.isoformat()

            # Finalize statuses for grouped entries
            orders_data = []
            for key, entry in grouped.items():
                if '_order_statuses' in entry:
                    statuses = entry.pop('_order_statuses')
                    if any(s == 'expired' for s in statuses):
                        entry['status'] = 'expired'
                    elif all(s == 'completed' for s in statuses):
                        entry['status'] = 'completed'
                    else:
                        entry['status'] = 'pending'
                orders_data.append(entry)

            # Maintain reverse chronological order by createdAt
            orders_data.sort(key=lambda x: x.get('createdAt') or '', reverse=True)
            return Response(orders_data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def shop(self, request):
        """Get orders for a specific shop (optional ?days=N to limit history)."""
        from .order_ops import expire_paid_order, expire_unpaid_order
        shop_id = request.query_params.get('shop_id') or request.query_params.get('id')
        if not shop_id:
            return Response({'error': 'Shop ID is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            shop_id = str(uuid.UUID(str(shop_id)))
        except Exception:
            return Response({'error': 'Invalid shop ID'}, status=status.HTTP_400_BAD_REQUEST)
        if request.user.role == 'shopAdmin' and str(getattr(request.user, 'shop_id', '')) != shop_id:
            return Response({'error': 'You can only view orders of your own shop'}, status=status.HTTP_403_FORBIDDEN)

        # Expire overdue orders first (locked, refund-once; safe to run alongside the background job)
        now = timezone.now()
        for pk, is_paid in Order.objects.filter(shop_id=shop_id, status='pending', is_verified=False,
                                                expires_at__lt=now).values_list('pk', 'is_paid')[:200]:
            try:
                if is_paid:
                    expire_paid_order(pk)
                else:
                    expire_unpaid_order(pk, reason='validity_passed')
            except Exception as exc:
                logger.error('Failed to expire order %s: %s', pk, exc)

        qs = Order.objects.filter(shop_id=shop_id).select_related('user').order_by('-created_at')
        days = request.query_params.get('days')
        if days:
            try:
                qs = qs.filter(created_at__gte=now - timedelta(days=max(1, min(int(days), 3650))))
            except ValueError:
                pass
        orders = list(qs.only('id', 'order_id', 'user__name', 'user__email', 'user__roll_no', 'total_price',
                              'is_paid', 'payment_result', 'is_verified', 'status', 'order_items', 'created_at',
                              'flow_stages', 'flow_stage'))
        product_ids = {str(it.get('product_id')) for o in orders for it in (o.order_items or []) if it.get('product_id')}
        valid_ids = []
        for pid in product_ids:
            try:
                valid_ids.append(str(uuid.UUID(pid)))
            except Exception:
                pass
        products = {str(pid): (name, float(price)) for pid, name, price in
                    Product.objects.filter(id__in=valid_ids).values_list('id', 'name', 'price')}

        orders_data = []
        for order in orders:
            processed_items = []
            for item in (order.order_items or []):
                name, price = products.get(str(item.get('product_id')), ('Product Not Found', 0))
                processed_items.append({'product': {'name': name, 'price': price},
                                        'quantity': item.get('quantity', 0)})
            pr = order.payment_result if isinstance(order.payment_result, dict) else {}
            orders_data.append({
                '_id': str(order.id),
                'order_id': order.order_id,
                'user': {'name': order.user.name, 'email': order.user.email, 'rollNo': order.user.roll_no},
                'total_price': float(order.total_price),
                'is_paid': order.is_paid,
                'payment_result': order.payment_result,
                'is_verified': order.is_verified,
                'bill_printed_at': order.bill_printed_at.isoformat() if order.bill_printed_at else None,
                'bill_station_name': order.bill_station.name if order.bill_printed_at and order.bill_station_id else '',
                'status': order.status,
                'order_items': processed_items,
                'createdAt': order.created_at.isoformat() if order.created_at else None,
                'flow_stages': order.flow_stages or [],
                'flow_stage': order.flow_stage or '',
                # Helps the UI tell an admin rejection from a natural expiry
                'is_rejected': order.status == 'expired' and not order.is_paid and (
                    pr.get('status') == 'refunded' or 'refunded_at' in pr or pr.get('reason') == 'admin_reject'),
            })
        return Response(orders_data)

    # Multi-shop endpoint removed

    @action(detail=False, methods=['get', 'post'])
    def scan_qr_code(self, request):
        """Scan a QR string/payload and return the associated order details.

        Accepts either:
        - qr_code_data: full QR JSON payload string
        - order_id: a direct order id like "ORD-XXXX"
        Works with GET (query params) and POST (JSON/form body).
        """
        try:
            # Support both GET and POST sources
            raw_qr = request.data.get('qr_code_data') or request.query_params.get('qr_code_data')
            explicit_order_id = request.data.get('order_id') or request.query_params.get('order_id')

            order_id = None
            if explicit_order_id:
                order_id = str(explicit_order_id).strip()
            elif raw_qr:
                # Try parse JSON payload to extract order_id
                try:
                    payload = json.loads(raw_qr)
                    if isinstance(payload, dict) and payload.get('order_id'):
                        order_id = str(payload.get('order_id')).strip()
                    else:
                        # Walk nested structures to find first order_id
                        def collect_first_order_id(node):
                            if not node:
                                return None
                            if isinstance(node, dict):
                                if 'order_id' in node:
                                    return str(node['order_id']).strip()
                                for v in node.values():
                                    found = collect_first_order_id(v)
                                    if found:
                                        return found
                            if isinstance(node, list):
                                for v in node:
                                    found = collect_first_order_id(v)
                                    if found:
                                        return found
                            return None
                        order_id = collect_first_order_id(payload)
                except Exception:
                    # Fallback: attempt to regex order_id from plain string
                    import re
                    m = re.search(r'"order_id"\s*:\s*"([^"]+)"', raw_qr)
                    if m:
                        order_id = m.group(1)

            if not order_id:
                return Response({'error': 'Order ID not found in QR data'}, status=status.HTTP_400_BAD_REQUEST)

            # Lookup by order_id or UUID
            try:
                order = self.get_queryset().get(order_id=order_id)
            except Order.DoesNotExist:
                # Try UUID lookup via primary key
                try:
                    order = Order.objects.get(id=order_id)
                except Exception:
                    return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

            serializer = self.get_serializer(order)
            return Response(serializer.data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def perform_create(self, serializer):
        # The serializer already handles order creation, so we just need to handle post-creation tasks
        order = serializer.save()
        
        # QR generation removed: do not set qr_code/qr_valid_until
        return order

    @action(detail=True, methods=['patch'])
    def mark_item_bought(self, request, pk=None):
        """Mark specific items within an order as bought."""
        try:
            # Try to get order by UUID first, then by order_id
            try:
                order = self.get_object()
            except:
                # If that fails, try to get by order_id
                try:
                    order = self.get_queryset().get(order_id=pk)
                except Order.DoesNotExist:
                    return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
            
            item_ids_to_mark = request.data.get('item_ids', [])

            if not item_ids_to_mark:
                return Response({'error': 'No item IDs provided to mark as bought'}, status=status.HTTP_400_BAD_REQUEST)

            updated_items = []
            for item_id in item_ids_to_mark:
                found = False
                for item in order.order_items:
                    if str(item.get('product_id')) == str(item_id):
                        # Check if item is already bought
                        if item.get('is_bought', False):
                            return Response({'error': f'Item {item.get("name", "Unknown")} is already marked as bought'}, status=status.HTTP_400_BAD_REQUEST)
                        
                        item['is_bought'] = True
                        updated_items.append(item)
                        found = True
                        break
                if not found:
                    return Response({'error': f'Item with ID {item_id} not found in order'}, status=status.HTTP_404_NOT_FOUND)

            order.save()  # Save the updated order_items
            serializer = self.get_serializer(order)
            return Response(serializer.data)

        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['get'])
    def scan_qr(self, request, pk=None):
        """Scan a QR code and return order details without marking as verified."""
        try:
            # Try to get order by UUID first, then by order_id
            try:
                order = self.get_object()
            except:
                # If that fails, try to get by order_id
                try:
                    order = self.get_queryset().get(order_id=pk)
                except Order.DoesNotExist:
                    return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
            
            # Return order details without marking as verified
            serializer = self.get_serializer(order)
            return Response(serializer.data)
            
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['get'])
    def group_details(self, request, pk=None):
        """Return combined details for a multi-shop order group using the combined QR payload.

        If the order has a combined QR (type == 'multi_order'), this returns:
        {
          combined_qr: str,
          total_price: str,
          shops: [{ order_id, shop_id, shop_name, is_paid, is_verified, total_price, items: [...] }]
        }
        Otherwise, returns a single-shop structure with the current order only.
        """
        try:
            # Try to get order by UUID first, then by order_id
            try:
                order = self.get_object()
            except Exception:
                order = self.get_queryset().get(order_id=pk)

            # Parse QR payload
            try:
                qr_payload = json.loads(order.qr_code or '{}')
            except Exception:
                qr_payload = {}

            # If not a multi-order QR, just return current order wrapped in shops list
            if not isinstance(qr_payload, dict) or qr_payload.get('type') != 'multi_order':
                shop_entry = {
                    'order_id': order.order_id,
                    'shop_id': str(order.shop.id),
                    'shop_name': order.shop.name,
                    'is_paid': order.is_paid,
                    'is_verified': order.is_verified,
                    'bill_printed_at': order.bill_printed_at.isoformat() if order.bill_printed_at else None,
                    'bill_station_name': order.bill_station.name if order.bill_printed_at and order.bill_station_id else '',
                    'total_price': str(order.total_price),
                    'items': order.order_items or [],
                }
                return Response({
                    'combined_qr': order.qr_code,
                    'total_price': str(order.total_price),
                    'shops': [shop_entry],
                })

            # Resolve sibling orders from the payload's orders[] list for authoritative mapping
            shops = []
            total = Decimal('0.0')
            orders_list = qr_payload.get('orders') or []
            for entry in orders_list:
                oid = entry.get('order_id')
                if not oid:
                    continue
                try:
                    o = self.get_queryset().get(order_id=oid)
                except Order.DoesNotExist:
                    # Skip missing orders
                    continue
                shops.append({
                    'order_id': o.order_id,
                    'shop_id': str(o.shop.id),
                    'shop_name': o.shop.name,
                    'is_paid': o.is_paid,
                    'is_verified': o.is_verified,
                    'total_price': str(o.total_price),
                    'items': o.order_items or [],
                })
                total += o.total_price

            return Response({
                'combined_qr': order.qr_code,
                'total_price': str(total),
                'shops': shops,
            })
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['put', 'post'])
    def verify(self, request, pk=None):
        # Try to get order by UUID first, then by order_id
        try:
            # First try to get by UUID (primary key)
            order = self.get_object()
        except:
            # If that fails, try to get by order_id
            try:
                order = self.get_queryset().get(order_id=pk)
            except Order.DoesNotExist:
                return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        # --- SHOP CONTEXT CHECK ---
        user = request.user
        selected_shop_id = None
        if hasattr(user, 'role') and user.role == 'shopAdmin' and hasattr(user, 'shop') and user.shop:
            selected_shop_id = str(user.shop.id)
        elif hasattr(user, 'role') and user.role == 'admin' and hasattr(user, 'selected_shop_id'):
            selected_shop_id = str(user.selected_shop_id)
        elif 'selected_shop_id' in request.data:
            selected_shop_id = str(request.data['selected_shop_id'])
        if selected_shop_id and str(order.shop.id) != selected_shop_id:
            return Response({'error': 'You can only verify orders for your own shop.'}, status=status.HTTP_403_FORBIDDEN)
        # --- END SHOP CONTEXT CHECK ---

        if order.is_verified:
            # Idempotent success
            return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)

        # Mark as verified
        order.is_verified = True
        order.verified_at = timezone.now()
        order.status = 'completed'
        order.save()

        # Log the order verification
        ShopLog.objects.create(
            shop=order.shop,
            action='order_verified',
            performed_by=request.user,
            details={
                'order_id': order.order_id,
                'total_price': float(order.total_price),
                'verified_at': order.verified_at.isoformat(),
                'verifier_role': getattr(request.user, 'role', 'unknown'),
                'verifier_name': getattr(request.user, 'name', 'Unknown'),
                'customer_name': order.user.name if order.user else 'Unknown'
            }
        )

        # Multiorder QR update logic
        try:
            # Only update if this order has a multiorder QR
            import json
            qr_payload = json.loads(order.qr_code or '{}')
            if isinstance(qr_payload, dict) and qr_payload.get('type') == 'multi_order':
                # Find all sibling orders in this group
                sibling_orders = []
                orders_list = qr_payload.get('orders') or []
                for entry in orders_list:
                    oid = entry.get('order_id')
                    if not oid:
                        continue
                    try:
                        o = self.get_queryset().get(order_id=oid)
                        sibling_orders.append(o)
                    except Order.DoesNotExist:
                        continue
                # Remove verified orders from the QR payload
                unverified_orders = [o for o in sibling_orders if not o.is_verified]
                if unverified_orders:
                    # Update QR for all unverified siblings
                    new_orders_list = []
                    for o in unverified_orders:
                        # Use latest items for each order
                        item_summary = [
                            {
                                'name': it.get('name'),
                                'quantity': it.get('quantity'),
                            }
                            for it in (o.order_items or [])
                        ]
                        new_orders_list.append({
                            'order_id': o.order_id,
                            'shop_id': str(o.shop.id),
                            'shop_name': o.shop.name,
                            'items': item_summary,
                        })
                    new_qr_payload = {
                        'type': 'multi_order',
                        'user_id': str(order.user.id),
                        'orders': new_orders_list,
                        'total_price': str(sum([float(o.total_price) for o in unverified_orders])),
                    }
                    new_qr_str = json.dumps(new_qr_payload)
                    for o in unverified_orders:
                        o.qr_code = new_qr_str
                        o.save()
                else:
                    # All verified, clear QR for all siblings
                    for o in sibling_orders:
                        o.qr_code = None
                        o.save()
        except Exception as e:
            pass  # Non-fatal, don't block verification

        # Create transaction for verification, recording who verified
        try:
            verifier = getattr(request, 'user', None)
            verified_by = None
            if getattr(verifier, 'is_authenticated', False):
                verified_by = {
                    'id': str(getattr(verifier, 'id', '')),
                    'name': getattr(verifier, 'name', getattr(verifier, 'username', '')),
                    'email': getattr(verifier, 'email', ''),
                    'role': getattr(verifier, 'role', ''),
                    'shop': {
                        'id': str(getattr(getattr(verifier, 'shop', None), 'id', '')) if getattr(verifier, 'shop', None) else None,
                        'name': getattr(getattr(verifier, 'shop', None), 'name', None) if getattr(verifier, 'shop', None) else None,
                    }
                }
            Transaction.objects.create(
                user=order.user,
                shop=order.shop,
                order=order,
                amount=order.total_price,
                type='verification',
                description=f'Order verification for {order.order_id}',
                metadata={
                    'verified_by': verified_by,
                    'verified_at': timezone.now().isoformat(),
                }
            )
        except Exception:
            # Fail-safe: still create a minimal record
            Transaction.objects.create(
                user=order.user,
                shop=order.shop,
                order=order,
                amount=order.total_price,
                type='verification',
                description=f'Order verification for {order.order_id}'
            )

        # Broadcast WebSocket update for real-time order verification
        try:
            from .websocket_utils import broadcast_order_verification
            order_data = OrderSerializer(order).data
            logger.debug(f"DEBUG: About to broadcast order verification")
            logger.debug(f"DEBUG: Order ID: {order.id} (type: {type(order.id)})")
            logger.debug(f"DEBUG: Shop ID: {order.shop.id} (type: {type(order.shop.id)})")
            logger.debug(f"DEBUG: Order data keys: {list(order_data.keys())}")
            logger.debug(f"DEBUG: Order data ID: {order_data.get('id')} (type: {type(order_data.get('id'))})")
            logger.debug(f"DEBUG: Order verification status: {order_data.get('is_verified')}")
            
            broadcast_order_verification(
                order_id=str(order.id),
                shop_id=str(order.shop.id),
                order_data=order_data
            )
            logger.debug(f"DEBUG: Order verification broadcast completed successfully")
        except Exception as e:
            logger.debug(f"DEBUG: Failed to broadcast order verification update: {e}")
            import traceback
            traceback.print_exc()
            # Non-fatal, don't block the response

        return Response(OrderSerializer(order).data)

    @action(detail=False, methods=['post'], url_path='verify-razorpay-payment')
    def verify_razorpay_payment(self, request):
        """
        Verify Razorpay payment and update pending order to paid.
        This endpoint is called after successful Razorpay payment.
        """
        import razorpay
        from django.conf import settings
        from django.db.models import F
        
        # Check authentication
        if not request.user.is_authenticated:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        
        razorpay_payment_id = request.data.get('razorpay_payment_id')
        razorpay_order_id = request.data.get('razorpay_order_id')
        razorpay_signature = request.data.get('razorpay_signature')
        
        if not all([razorpay_payment_id, razorpay_order_id, razorpay_signature]):
            return Response({'error': 'Missing Razorpay payment details'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify signature
        try:
            if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
                return Response({'error': 'Razorpay is not enabled.'}, status=status.HTTP_400_BAD_REQUEST)
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            params_dict = {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature
            }
            client.utility.verify_payment_signature(params_dict)
            
        except Exception as e:
            return Response({'error': f'Payment verification failed: {str(e)}'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        # Find pending order by razorpay_order_id
        try:
            pending_order = Order.objects.get(
                payment_result__razorpay_order_id=razorpay_order_id,
                is_paid=False,
                user=request.user
            )
        except Order.DoesNotExist:
            return Response({'error': 'Order not found. Please contact support if payment was deducted.'}, 
                          status=status.HTTP_404_NOT_FOUND)
        except Order.MultipleObjectsReturned:
            # Get the most recent one
            pending_order = Order.objects.filter(
                payment_result__razorpay_order_id=razorpay_order_id,
                is_paid=False,
                user=request.user
            ).order_by('-created_at').first()
        
        # Update order and deduct stock
        try:
            with transaction.atomic():
                # Deduct stock for each item
                for item in pending_order.order_items:
                    product_id = item.get('product_id')
                    quantity = item.get('quantity')
                    
                    # Lock product row
                    product = Product.objects.select_for_update().get(id=product_id)
                    
                    # Deduct stock for regular stock products
                    if product.stock_mode == 'stock':
                        updated = Product.objects.filter(id=product.id, stock__gte=quantity).update(stock=F('stock') - quantity)
                        if updated != 1:
                            raise serializers.ValidationError(f"Not enough stock for {product.name}. Please contact support.")
                    
                    # Broadcast stock update
                    if _channels_available:
                        try:
                            from .websocket_utils import broadcast_stock_update
                            product.refresh_from_db()
                            broadcast_stock_update(
                                product_id=str(product.id),
                                stock=int(product.stock),
                                shop_id=str(pending_order.shop.id)
                            )
                        except Exception:
                            pass
                
                # Update order to paid
                pending_order.is_paid = True
                pending_order.paid_at = timezone.now()
                pending_order.payment_result = {
                    'method': 'razorpay',
                    'status': 'success',
                    'razorpay_payment_id': razorpay_payment_id,
                    'razorpay_order_id': razorpay_order_id,
                    'razorpay_signature': razorpay_signature
                }
                pending_order.save()
                
                # Create transaction record
                Transaction.objects.create(
                    user=request.user,
                    shop=pending_order.shop,
                    order=pending_order,
                    amount=pending_order.total_price,
                    type='payment',
                    payment_method='razorpay',
                    status='success',
                    description=f'Razorpay payment for order {pending_order.order_id}'
                )
                
                # Log order payment
                ShopLog.objects.create(
                    shop=pending_order.shop,
                    action='order_created',
                    performed_by=request.user if request.user.role != 'student' else None,
                    details={
                        'order_id': pending_order.order_id,
                        'total_price': float(pending_order.total_price),
                        'payment_method': 'razorpay',
                        'items_count': len(pending_order.order_items),
                        'customer_name': request.user.name
                    }
                )
                
                # Log student/staff activity
                if request.user.role in ['student', 'staff']:
                    from .student_logger import log_student_activity
                    log_student_activity(
                        user=request.user,
                        action='place_order',
                        description=f'Placed order #{pending_order.order_id} for ₹{pending_order.total_price}',
                        shop=pending_order.shop,
                        order=pending_order,
                        metadata={'payment_method': 'razorpay', 'total_price': float(pending_order.total_price)},
                        request=request
                    )
                
                serializer = self.get_serializer(pending_order)
                return Response({
                    'message': 'Payment successful',
                    'order': serializer.data
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            return Response({'error': f'Failed to process payment: {str(e)}'}, 
                          status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'], url_path='cancel-razorpay')
    def cancel_razorpay_order(self, request):
        """Cancel a pending Razorpay order (before payment completion)."""
        razorpay_order_id = request.data.get('razorpay_order_id')
        
        if not razorpay_order_id:
            return Response({'error': 'Razorpay order ID required'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Only the student's own unpaid order; stock goes back (row kept for late payments)
        from .order_ops import expire_unpaid_order
        for pk in self.get_queryset().filter(payment_result__razorpay_order_id=razorpay_order_id,
                                             is_paid=False).values_list('pk', flat=True):
            expire_unpaid_order(pk, reason='cancelled_by_student')
        
        return Response({'message': 'Order cancelled successfully'}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get', 'post'], url_path='payu/success', permission_classes=[AllowAny])
    def payu_success(self, request):
        """Browser redirect callback after PayU success (surl)."""
        params = request.POST.dict() if hasattr(request, 'POST') and request.POST else request.query_params.dict()
        txnid = (params.get('txnid') or '').strip()
        udf1 = (params.get('udf1') or '').strip()
        mihpayid = (params.get('mihpayid') or '').strip()
        status_val = (params.get('status') or '').strip().lower()

        frontend_url = getattr(settings, 'FRONTEND_URL', 'https://foodapp.gokulakrishnank.in').rstrip('/')

        # Find order by udf1 (UUID) or txnid
        order = None
        if udf1:
            try:
                order = Order.objects.get(id=udf1)
            except Exception:
                order = None

        if not order and txnid:
            order = Order.objects.filter(payment_result__txnid=txnid).first()

        if not order:
            udf2 = (params.get('udf2') or '').strip()
            if udf2:
                order = Order.objects.filter(order_id=udf2).first()

        if not order:
            payu_logger.error("PayU success callback: Order not found for txnid=%s, udf1=%s", txnid, udf1)
            return redirect(f"{frontend_url}/orders?payment=failed&reason=order_not_found")

        # Verify hash
        hash_valid = verify_payu_response_hash(params)

        if hash_valid and status_val in ('success', 'captured'):
            confirm_payu_order(order, txnid, mihpayid=mihpayid, raw_payload=params, request=request)
            return redirect(f"{frontend_url}/order/{order.id}?payment=success")

        # If hash check failed or status was unusual, double-check authoritatively with PayU server
        verify_res = verify_payu_transaction(txnid)
        if verify_res.ok and verify_res.payu_status == 'success':
            confirm_payu_order(order, txnid, mihpayid=verify_res.mihpayid or mihpayid, raw_payload=verify_res.raw, request=request)
            return redirect(f"{frontend_url}/order/{order.id}?payment=success")

        payu_logger.warning("PayU payment unverified for order %s: status=%s, hash_valid=%s", order.order_id, status_val, hash_valid)
        return redirect(f"{frontend_url}/order/{order.id}?payment=failed")

    @action(detail=False, methods=['get', 'post'], url_path='payu/failure', permission_classes=[AllowAny])
    def payu_failure(self, request):
        """Browser redirect callback after PayU failure/cancellation (furl)."""
        params = request.POST.dict() if hasattr(request, 'POST') and request.POST else request.query_params.dict()
        txnid = (params.get('txnid') or '').strip()
        udf1 = (params.get('udf1') or '').strip()

        frontend_url = getattr(settings, 'FRONTEND_URL', 'https://foodapp.gokulakrishnank.in').rstrip('/')

        order = None
        if udf1:
            try:
                order = Order.objects.get(id=udf1)
            except Exception:
                order = None
        if not order and txnid:
            order = Order.objects.filter(payment_result__txnid=txnid).first()

        # Guard against false failures: check authoritative verify_payment API
        if txnid and order:
            verify_res = verify_payu_transaction(txnid)
            if verify_res.ok and verify_res.payu_status == 'success':
                confirm_payu_order(order, txnid, mihpayid=verify_res.mihpayid, raw_payload=verify_res.raw, request=request)
                return redirect(f"{frontend_url}/order/{order.id}?payment=success")

        order_dest = f"/order/{order.id}" if order else "/orders"
        return redirect(f"{frontend_url}{order_dest}?payment=cancelled")

    @action(detail=False, methods=['get', 'post'], url_path='payu/webhook', permission_classes=[AllowAny])
    def payu_webhook(self, request):
        """Server-to-server (S2S) webhook from PayU."""
        if request.method == 'GET':
            return Response({'status': 'ok', 'message': 'PayU webhook endpoint is active'})

        params = request.POST.dict() if hasattr(request, 'POST') and request.POST else request.data
        txnid = (params.get('txnid') or '').strip()
        udf1 = (params.get('udf1') or '').strip()
        mihpayid = (params.get('mihpayid') or '').strip()
        status_val = (params.get('status') or '').strip().lower()

        order = None
        if udf1:
            try:
                order = Order.objects.get(id=udf1)
            except Exception:
                pass
        if not order and txnid:
            order = Order.objects.filter(payment_result__txnid=txnid).first()

        if order and verify_payu_response_hash(params) and status_val in ('success', 'captured'):
            confirm_payu_order(order, txnid, mihpayid=mihpayid, raw_payload=params, request=request)

        return Response({'status': 'ok'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get', 'post'], url_path='reconcile-payu')
    def reconcile_payu(self, request, pk=None):
        """Student or client queries to verify/reconcile payment with PayU in real time."""
        try:
            order = self.get_object()
        except Exception:
            try:
                order = self.get_queryset().get(order_id=pk)
            except Order.DoesNotExist:
                return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        if order.is_paid:
            return Response({'is_paid': True, 'status': order.status, 'order': OrderSerializer(order).data})

        pay_res = order.payment_result or {}
        txnid = pay_res.get('txnid') if isinstance(pay_res, dict) else None
        if not txnid:
            return Response({'is_paid': False, 'message': 'No PayU transaction ID for order', 'order': OrderSerializer(order).data})

        verify_res = verify_payu_transaction(txnid)
        if verify_res.ok and verify_res.payu_status == 'success':
            confirm_payu_order(order, txnid, mihpayid=verify_res.mihpayid, raw_payload=verify_res.raw, request=request)
            order.refresh_from_db()
            return Response({
                'is_paid': True,
                'message': 'Payment confirmed successfully',
                'order': OrderSerializer(order).data
            })

        return Response({
            'is_paid': False,
            'payu_status': verify_res.payu_status,
            'order': OrderSerializer(order).data
        })

    @action(detail=True, methods=['put'])
    def cancel(self, request, pk=None):
        """Cancel an order and restock items when unpaid"""
        order = self.get_object()

        if order.is_paid:
            return Response({'error': 'Cannot cancel a paid order'}, status=status.HTTP_400_BAD_REQUEST)

        if order.status == 'cancelled':
            return Response({'error': 'Order is already cancelled'}, status=status.HTTP_400_BAD_REQUEST)

        from django.db import transaction as db_transaction
        from .models import Product as _Product
        with db_transaction.atomic():
            # Restock items for unpaid order
            try:
                for it in (order.order_items or []):
                    pid = it.get('product_id')
                    qty = int(it.get('quantity') or 0)
                    if not pid or qty <= 0:
                        continue
                    try:
                        p = _Product.objects.select_for_update().get(id=pid)
                        # Only restock regular stock products, not live stock products
                        if p.stock_mode == 'stock':
                            p.stock = p.stock + qty
                            p.save()
                        # For live stock products, no restocking needed
                    except _Product.DoesNotExist:
                        pass
            except Exception:
                pass

            order.status = 'cancelled'
            order.save()

        return Response({'message': 'Order cancelled successfully'})

    @action(detail=False, methods=['post'], permission_classes=[permissions.AllowAny])
    def verify_payment(self, request):
        """Verify Razorpay payment and mark order as paid.
        Accepts: razorpay_order_id, razorpay_payment_id, razorpay_signature
        """
        try:
            razorpay_order_id = request.data.get('razorpay_order_id')
            razorpay_payment_id = request.data.get('razorpay_payment_id')
            razorpay_signature = request.data.get('razorpay_signature')
            if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
                return Response({'error': 'Missing payment verification fields'}, status=status.HTTP_400_BAD_REQUEST)

            # Find order with matching stored razorpay_order_id
            order = Order.objects.filter(payment_result__razorpay_order_id=razorpay_order_id).order_by('-created_at').first()
            if not order:
                return Response({'error': 'Order not found for given razorpay_order_id'}, status=status.HTTP_404_NOT_FOUND)

            # Verify signature with Razorpay
            import razorpay
            from django.conf import settings
            if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
                return Response({'error': 'Razorpay is not enabled.'}, status=status.HTTP_400_BAD_REQUEST)
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            try:
                client.utility.verify_payment_signature({
                    'razorpay_order_id': razorpay_order_id,
                    'razorpay_payment_id': razorpay_payment_id,
                    'razorpay_signature': razorpay_signature,
                })
            except Exception as e:
                return Response({'error': 'Payment signature verification failed', 'details': str(e)}, status=status.HTTP_400_BAD_REQUEST)

            # Mark order as paid
            order.is_paid = True
            order.paid_at = timezone.now()
            pr = order.payment_result or {}
            pr.update({
                'status': 'success',
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature,
            })
            order.payment_result = pr
            order.save()

            # Create transaction record
            Transaction.objects.create(
                user=order.user,
                shop=order.shop,
                order=order,
                amount=order.total_price,
                type='payment',
                payment_method='razorpay',
                description=f'Razorpay payment verified for order {order.order_id}'
            )

            data = self.get_serializer(order).data
            data['_id'] = str(order.id)
            return Response({'message': 'Payment verified', 'order': data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


    @action(detail=True, methods=['post', 'patch'])
    def update_expiry(self, request, pk=None):
        """Update or extend an order's expiry time.

        Accepts either:
        - add_minutes: int (positive) to extend from current expires_at
        - new_expires_at: ISO datetime string to set absolute expiry

        Constraints:
        - Only for pending, unverified orders
        - Cannot set beyond shop.final_validity_time if present
        - Requires admin or shopAdmin
        """
        try:
            if getattr(request.user, 'role', None) not in ['admin', 'shopAdmin']:
                return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

            try:
                order = self.get_object()
            except Exception:
                try:
                    order = self.get_queryset().get(order_id=pk)
                except Order.DoesNotExist:
                    return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

            if order.status != 'pending' or order.is_verified:
                return Response({'error': 'Only pending, unverified orders can be updated'}, status=status.HTTP_400_BAD_REQUEST)

            add_minutes = request.data.get('add_minutes')
            new_expires_at = request.data.get('new_expires_at')

            from django.utils.dateparse import parse_datetime
            target = None
            if add_minutes is not None:
                try:
                    delta = int(add_minutes)
                except Exception:
                    return Response({'error': 'add_minutes must be an integer'}, status=status.HTTP_400_BAD_REQUEST)
                if delta <= 0:
                    return Response({'error': 'add_minutes must be > 0'}, status=status.HTTP_400_BAD_REQUEST)
                base = order.expires_at or timezone.now()
                target = base + timedelta(minutes=delta)
            elif new_expires_at:
                dt = parse_datetime(str(new_expires_at))
                if not dt:
                    return Response({'error': 'new_expires_at must be an ISO datetime'}, status=status.HTTP_400_BAD_REQUEST)
                target = dt
            else:
                return Response({'error': 'Provide add_minutes or new_expires_at'}, status=status.HTTP_400_BAD_REQUEST)

            # Respect shop final validity cap
            try:
                shop_cap = getattr(order.shop, 'final_validity_time', None)
                if shop_cap and target > shop_cap:
                    target = shop_cap
            except Exception:
                pass

            if target <= timezone.now():
                return Response({'error': 'Expiry must be in the future'}, status=status.HTTP_400_BAD_REQUEST)

            order.expires_at = target
            order.save(update_fields=['expires_at', 'updated_at'])

            # Optional: reflect in qr_valid_until when reserved/unpaid flows use it
            try:
                if not order.is_paid:
                    order.qr_valid_until = target
                    order.save(update_fields=['qr_valid_until', 'updated_at'])
            except Exception:
                pass

            return Response(OrderSerializer(order).data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class TransactionViewSet(viewsets.ModelViewSet):
    queryset = Transaction.objects.all()
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    # Payment records are written only by the server (orders, refunds, top-ups); nobody edits them.
    http_method_names = ['get', 'head', 'options']

    def get_queryset(self):
        if self.request.user.role == 'admin':
            return Transaction.objects.all()
        if self.request.user.role == 'shopAdmin':
            return Transaction.objects.filter(shop_id=self.request.user.shop_id)
        return Transaction.objects.filter(user=self.request.user)

    @action(detail=False, methods=['get'])
    def shop(self, request):
        """Get transactions for a specific shop"""
        try:
            shop_id = request.query_params.get('shop_id')
            if not shop_id:
                return Response({'error': 'shop_id parameter is required'}, status=400)

            role = getattr(request.user, 'role', None)
            if role not in ('admin', 'shopAdmin') or (role == 'shopAdmin' and str(request.user.shop_id) != str(shop_id)):
                return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
            # Get shop transactions
            transactions = Transaction.objects.filter(shop_id=shop_id).order_by('-created_at')

            # Apply filters
            transaction_type = request.query_params.get('type')
            if transaction_type:
                transactions = transactions.filter(type=transaction_type)

            status_filter = request.query_params.get('status')
            if status_filter:
                transactions = transactions.filter(status=status_filter)

            start_date = request.query_params.get('startDate')
            if start_date:
                transactions = transactions.filter(created_at__date__gte=start_date)

            end_date = request.query_params.get('endDate')
            if end_date:
                transactions = transactions.filter(created_at__date__lte=end_date)

            search = request.query_params.get('search')
            if search:
                transactions = transactions.filter(
                    Q(user__name__icontains=search) |
                    Q(description__icontains=search) |
                    Q(order__order_id__icontains=search)
                )

            # Pagination
            page = int(request.query_params.get('page', 1))
            limit = int(request.query_params.get('limit', 50))
            offset = (page - 1) * limit

            total = transactions.count()
            transactions = transactions[offset:offset + limit]

            # Serialize with additional context
            serializer = self.get_serializer(transactions, many=True)
            data = serializer.data

            # Add pagination info
            response_data = {
                'results': data,
                'total': total,
                'currentPage': page,
                'totalPages': (total + limit - 1) // limit,
                'hasNext': offset + limit < total,
                'hasPrevious': page > 1
            }

            return Response(response_data)
        except Exception as e:
            return Response({'error': str(e)}, status=500)


class ShopLogViewSet(viewsets.ModelViewSet):
    queryset = ShopLog.objects.all()
    serializer_class = ShopLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        logger.debug(f"[DEBUG] ShopLogViewSet - User: {user}, Role: {getattr(user, 'role', 'None')}, Is Superuser: {getattr(user, 'is_superuser', False)}")
        
        # Admin users should see all logs
        if getattr(user, 'role', None) == 'admin' or getattr(user, 'is_superuser', False):
            logger.debug(f"[DEBUG] Admin user - returning all logs")
            return ShopLog.objects.all().order_by('-created_at')
        elif getattr(user, 'role', None) == 'shopAdmin':
            logger.debug(f"[DEBUG] Shop admin user - filtering by shop")
            return ShopLog.objects.filter(shop_id=getattr(user, 'shop_id', None)).order_by('-created_at')
        else:
            logger.debug(f"[DEBUG] Regular user - no logs")
            return ShopLog.objects.none()

    @action(detail=False, methods=['get'])
    def admin_all_logs(self, request):
        """Get all logs for admin users with enhanced filtering"""
        if not (getattr(request.user, 'role', None) == 'admin' or getattr(request.user, 'is_superuser', False)):
            return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            # Get query parameters
            shop_id = request.query_params.get('shop_id')
            action = request.query_params.get('action')
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            performed_by = request.query_params.get('performed_by')
            page = int(request.query_params.get('page', 1))
            limit = int(request.query_params.get('limit', 50))
            
            # Start with all logs
            queryset = ShopLog.objects.all()
            
            # Apply filters
            if shop_id:
                queryset = queryset.filter(shop_id=shop_id)
                logger.debug(f"[DEBUG] Filtered by shop_id: {shop_id}")
            
            if action:
                queryset = queryset.filter(action=action)
                logger.debug(f"[DEBUG] Filtered by action: {action}")
            
            if start_date:
                logger.debug(f"[DEBUG] Start date received: {start_date}, type: {type(start_date)}")
                try:
                    # Handle different date formats
                    if isinstance(start_date, str):
                        queryset = queryset.filter(created_at__date__gte=start_date)
                        logger.debug(f"[DEBUG] Filtered by start_date: {start_date}")
                    else:
                        logger.debug(f"[DEBUG] Start date is not a string, skipping filter")
                except Exception as e:
                    logger.debug(f"[DEBUG] Error filtering by start_date: {e}")
            
            if end_date:
                logger.debug(f"[DEBUG] End date received: {end_date}, type: {type(end_date)}")
                try:
                    # Handle different date formats
                    if isinstance(end_date, str):
                        queryset = queryset.filter(created_at__date__lte=end_date)
                        logger.debug(f"[DEBUG] Filtered by end_date: {end_date}")
                    else:
                        logger.debug(f"[DEBUG] End date is not a string, skipping filter")
                except Exception as e:
                    logger.debug(f"[DEBUG] Error filtering by end_date: {e}")
            
            if performed_by:
                queryset = queryset.filter(performed_by__name__icontains=performed_by)
                logger.debug(f"[DEBUG] Filtered by performed_by: {performed_by}")
            
            # Order by creation date
            queryset = queryset.order_by('-created_at')
            
            # Pagination
            offset = (page - 1) * limit
            total = queryset.count()
            logs = queryset[offset:offset + limit]
            
            # Serialize
            serializer = self.get_serializer(logs, many=True)
            
            return Response({
                'results': serializer.data,
                'total': total,
                'currentPage': page,
                'totalPages': (total + limit - 1) // limit,
                'hasNext': offset + limit < total,
                'hasPrevious': page > 1
            })
            
        except Exception as e:
            print(f"[ERROR] Admin all logs error: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def list(self, request, *args, **kwargs):
        """Override list method to add debugging and proper filtering"""
        logger.debug(f"[DEBUG] ShopLogViewSet.list called by user: {request.user}, role: {getattr(request.user, 'role', 'None')}")
        
        try:
            # Get the base queryset
            queryset = self.get_queryset()
            
            # Get query parameters for filtering
            shop_id = request.query_params.get('shop')
            action = request.query_params.get('action')
            start_date = request.query_params.get('startDate')  # Frontend sends startDate
            end_date = request.query_params.get('endDate')      # Frontend sends endDate
            performed_by = request.query_params.get('performedBy')
            page = int(request.query_params.get('page', 1))
            limit = int(request.query_params.get('limit', 50))
            
            logger.debug(f"[DEBUG] Filter params - shop: {shop_id}, action: {action}, start: {start_date}, end: {end_date}, user: {performed_by}, page: {page}, limit: {limit}")
            
            # Apply filters
            if shop_id:
                queryset = queryset.filter(shop_id=shop_id)
                logger.debug(f"[DEBUG] Filtered by shop_id: {shop_id}")
            
            if action:
                queryset = queryset.filter(action=action)
                logger.debug(f"[DEBUG] Filtered by action: {action}")
            
            if start_date:
                queryset = queryset.filter(created_at__date__gte=start_date)
                logger.debug(f"[DEBUG] Filtered by start_date: {start_date}")
            
            if end_date:
                queryset = queryset.filter(created_at__date__lte=end_date)
                logger.debug(f"[DEBUG] Filtered by end_date: {end_date}")
            
            if performed_by:
                queryset = queryset.filter(performed_by__name__icontains=performed_by)
                logger.debug(f"[DEBUG] Filtered by performed_by: {performed_by}")
            
            # Order by creation date (newest first)
            queryset = queryset.order_by('-created_at')
            
            # Get total count before pagination
            total = queryset.count()
            logger.debug(f"[DEBUG] Total logs after filtering: {total}")
            
            # Apply pagination
            offset = (page - 1) * limit
            logs = queryset[offset:offset + limit]
            logger.debug(f"[DEBUG] Pagination - offset: {offset}, limit: {limit}, returned: {len(logs)}")
            
            # Serialize the paginated results
            serializer = self.get_serializer(logs, many=True)
            
            # Return paginated response
            response_data = {
                'results': serializer.data,
                'total': total,
                'currentPage': page,
                'totalPages': (total + limit - 1) // limit,
                'hasNext': offset + limit < total,
                'hasPrevious': page > 1
            }
            
            logger.debug(f"[DEBUG] Response - total: {total}, pages: {response_data['totalPages']}, current: {page}")
            logger.debug(f"[DEBUG] Response data keys: {list(response_data.keys())}")
            logger.debug(f"[DEBUG] Results count: {len(response_data['results'])}")
            return Response(response_data)
            
        except Exception as e:
            print(f"[ERROR] ShopLogViewSet.list error: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def create_test_log(self, request):
        """Create a test log entry for debugging purposes"""
        if not (getattr(request.user, 'role', None) == 'admin' or getattr(request.user, 'is_superuser', False)):
            return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            # Get the first shop for testing
            shop = Shop.objects.first()
            if not shop:
                return Response({'error': 'No shops found'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Create a test log entry
            test_log = ShopLog.objects.create(
                shop=shop,
                action='test_log_created',
                performed_by=request.user,
                details={
                    'test_message': 'This is a test log entry',
                    'created_by': request.user.email,
                    'timestamp': timezone.now().isoformat(),
                    'purpose': 'Testing logging system'
                }
            )
            
            logger.debug(f"[DEBUG] Test log created: {test_log.id}")
            
            return Response({
                'message': 'Test log created successfully',
                'log_id': str(test_log.id),
                'shop': shop.name,
                'action': test_log.action
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            print(f"[ERROR] Test log creation error: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def debug_info(self, request):
        """Get debug information about the logging system"""
        if not (getattr(request.user, 'role', None) == 'admin' or getattr(request.user, 'is_superuser', False)):
            return Response({'error': 'Admin access required'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            # Get basic statistics
            total_logs = ShopLog.objects.count()
            logs_by_action = ShopLog.objects.values('action').annotate(count=Count('action')).order_by('-count')
            recent_logs = ShopLog.objects.order_by('-created_at')[:5]
            
            # Get user info
            user_info = {
                'id': request.user.id,
                'email': request.user.email,
                'role': getattr(request.user, 'role', 'None'),
                'is_superuser': getattr(request.user, 'is_superuser', False),
                'is_staff': getattr(request.user, 'is_staff', False)
            }
            
            return Response({
                'debug_info': {
                    'total_logs': total_logs,
                    'logs_by_action': list(logs_by_action),
                    'recent_logs': [
                        {
                            'id': str(log.id),
                            'action': log.action,
                            'shop': log.shop.name if log.shop else 'Unknown',
                            'created_at': log.created_at.isoformat(),
                            'performed_by': getattr(log.performed_by, 'name', 'System') if log.performed_by else 'System'
                        }
                        for log in recent_logs
                    ]
                },
                'user_info': user_info,
                'timestamp': timezone.now().isoformat()
            })
            
        except Exception as e:
            print(f"[ERROR] Debug info error: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class StudentAnalyticsViewSet(viewsets.ModelViewSet):
    queryset = StudentAnalytics.objects.all()
    serializer_class = StudentAnalyticsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role in ['admin', 'shopAdmin']:
            return StudentAnalytics.objects.all()
        return StudentAnalytics.objects.filter(user=self.request.user)

    @action(detail=False, methods=['get'])
    def my_analytics(self, request):
        analytics, created = StudentAnalytics.objects.get_or_create(
            user=request.user,
            defaults={
                'total_spent': 0,
                'total_orders': 0,
                'favorite_products': [],
                'spending_pattern': {}
            }
        )
        return Response(StudentAnalyticsSerializer(analytics).data)

class CreateSessionView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = [ParentSessionAuthentication]

    def options(self, request, *args, **kwargs):
        """Handle CORS preflight OPTIONS request"""
        response = Response()
        response["Access-Control-Allow-Origin"] = "*"
        response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response["Access-Control-Allow-Headers"] = "Content-Type, X-Parent-Session-ID, x-parent-session-id"
        response["Access-Control-Max-Age"] = "86400"
        return response

    def post(self, request):
        """Create a temporary session for parent users"""
        try:
            session_id = str(uuid.uuid4())
            return Response({
                'session_id': session_id,
                'message': 'Session created successfully',
                'expires_in': '24 hours'
            })
        except Exception as e:
            return Response({
                'error': 'Failed to create session',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated, IsPlatformAdmin])
def test_websocket(request):
    """Test endpoint to verify WebSocket configuration"""
    return Response({
        'status': 'success',
        'message': 'WebSocket test endpoint working',
        'websocket_url': None,  # WebSockets replaced by SSE (/api/events/stream)
        'timestamp': timezone.now().isoformat()
    })

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated, IsPlatformAdmin])
def test_wallet_update(request):
    """Test endpoint to trigger wallet update via WebSocket"""
    from api.tasks import send_wallet_update
    
    user_id = request.data.get('user_id')
    balance = request.data.get('balance', 100.0)
    change = request.data.get('change', 10.0)
    transaction_type = request.data.get('transaction_type', 'test')
    
    if not user_id:
        return Response({'error': 'user_id is required'}, status=400)
    
    # Send WebSocket update
    send_wallet_update(user_id, balance, change, transaction_type)
    
    return Response({
        'status': 'success',
        'message': f'Wallet update sent for user {user_id}',
        'balance': balance,
        'change': change,
        'transaction_type': transaction_type,
        'timestamp': timezone.now().isoformat()
    })



class StudentLogViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing student activity logs
    """
    queryset = StudentLog.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter logs based on user role"""
        user = self.request.user
        queryset = StudentLog.objects.select_related('user', 'shop', 'order', 'product').all()
        
        # Admin can see all logs
        if user.role == 'admin':
            return queryset
        
        # Shop admin can see logs related to their shop
        if user.role == 'shopAdmin':
            shop_id = user.shop_id
            if shop_id:
                return queryset.filter(shop_id=shop_id)
            return queryset.none()
        
        # Students and staff can only see their own logs
        if user.role in ['student', 'staff']:
            return queryset.filter(user=user)
        
        return queryset.none()
    
    def create(self, request):
        """Create a new student/staff activity log"""
        try:
            user = request.user
            
            # Only allow students and staff to create logs
            if user.role not in ['student', 'staff']:
                return Response(
                    {'error': 'Only students and staff can create activity logs'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Get data from request
            action = request.data.get('action')
            description = request.data.get('description')
            shop_id = request.data.get('shop_id')
            order_id = request.data.get('order_id')
            product_id = request.data.get('product_id')
            metadata = request.data.get('metadata', {})
            
            # Validate action
            valid_actions = [choice[0] for choice in StudentLog.ACTION_CHOICES]
            if action not in valid_actions:
                return Response(
                    {'error': f'Invalid action. Must be one of: {", ".join(valid_actions)}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get related objects
            shop = None
            if shop_id:
                try:
                    shop = Shop.objects.get(id=shop_id)
                except Shop.DoesNotExist:
                    pass
            
            order = None
            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                except Order.DoesNotExist:
                    pass
            
            product = None
            if product_id:
                try:
                    product = Product.objects.get(id=product_id)
                except Product.DoesNotExist:
                    pass
            
            # Get IP address and user agent
            ip_address = None
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip_address = x_forwarded_for.split(',')[0]
            else:
                ip_address = request.META.get('REMOTE_ADDR')
            
            user_agent = request.META.get('HTTP_USER_AGENT', '')
            
            # Create log
            log = StudentLog.objects.create(
                user=user,
                action=action,
                description=description,
                shop=shop,
                order=order,
                product=product,
                metadata=metadata,
                ip_address=ip_address,
                user_agent=user_agent
            )
            
            return Response({
                'success': True,
                'log_id': str(log.id),
                'message': 'Activity logged successfully'
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            print(f"[ERROR] Failed to create student log: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response(
                {'error': 'Failed to create log', 'detail': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def list(self, request):
        """List student logs with filtering and pagination"""
        try:
            user = request.user
            
            # Get query parameters
            user_id = request.query_params.get('user_id')
            action = request.query_params.get('action')
            shop_id = request.query_params.get('shop_id')
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            search = request.query_params.get('search', '')
            page = int(request.query_params.get('page', 1))
            limit = int(request.query_params.get('limit', 50))
            
            # Start with base queryset
            queryset = self.get_queryset()
            
            # Apply filters
            if user_id and user.role in ['admin', 'shopAdmin']:
                queryset = queryset.filter(user_id=user_id)
            
            if action:
                queryset = queryset.filter(action=action)
            
            if shop_id:
                queryset = queryset.filter(shop_id=shop_id)
            
            if start_date:
                queryset = queryset.filter(created_at__date__gte=start_date)
            
            if end_date:
                queryset = queryset.filter(created_at__date__lte=end_date)
            
            if search:
                queryset = queryset.filter(
                    Q(user__name__icontains=search) |
                    Q(user__roll_no__icontains=search) |
                    Q(description__icontains=search) |
                    Q(action__icontains=search)
                )
            
            # Order by creation date (newest first)
            queryset = queryset.order_by('-created_at')
            
            # Get total count
            total = queryset.count()
            
            # Pagination
            start_idx = (page - 1) * limit
            end_idx = start_idx + limit
            logs = queryset[start_idx:end_idx]
            
            # Serialize data
            results = []
            for log in logs:
                results.append({
                    '_id': str(log.id),
                    'user': {
                        '_id': str(log.user.id),
                        'name': log.user.name,
                        'email': log.user.email,
                        'rollNo': log.user.roll_no,
                    },
                    'action': log.action,
                    'description': log.description,
                    'shop': {
                        '_id': str(log.shop.id),
                        'name': log.shop.name,
                    } if log.shop else None,
                    'order': {
                        '_id': str(log.order.id),
                        'order_id': log.order.order_id,
                    } if log.order else None,
                    'product': {
                        '_id': str(log.product.id),
                        'name': log.product.name,
                    } if log.product else None,
                    'metadata': log.metadata,
                    'ip_address': log.ip_address,
                    'user_agent': log.user_agent,
                    'created_at': log.created_at.isoformat(),
                })
            
            return Response({
                'results': results,
                'total': total,
                'currentPage': page,
                'totalPages': (total + limit - 1) // limit,
                'hasNext': end_idx < total,
                'hasPrev': page > 1,
            })
            
        except Exception as e:
            print(f"[ERROR] Failed to fetch student logs: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
