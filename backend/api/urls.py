from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.permissions import AllowAny, IsAuthenticated
from .throttles import AccountRateThrottle, AuthIPRateThrottle
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from django.utils import timezone
from datetime import timedelta
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .views import (
    UserViewSet, ShopViewSet, ProductViewSet, OrderViewSet,
    TransactionViewSet, ShopLogViewSet, StudentAnalyticsViewSet, StudentLogViewSet, FileUploadViewSet,
    test_websocket, test_wallet_update, IsPlatformAdmin
)
from .sse_views import EventStreamView
from .offer_views import OfferViewSet
from .banner_views import BannerViewSet
from .analytics_views import StudentAnalyticsOverviewView
from .print_views import (PrintStationViewSet, AvailableStationsView, PrintBillView, PrintJobStatusView,
                          AgentPairView, AgentNextView, AgentResultView)

router = DefaultRouter()
router.register(r'users', UserViewSet)
router.register(r'shops', ShopViewSet)
router.register(r'products', ProductViewSet)
router.register(r'orders', OrderViewSet)
router.register(r'offers', OfferViewSet, basename='offers')
router.register(r'banners', BannerViewSet, basename='banners')
router.register(r'print-stations', PrintStationViewSet, basename='print-stations')
router.register(r'transactions', TransactionViewSet)
router.register(r'shop-logs', ShopLogViewSet)
router.register(r'student-analytics', StudentAnalyticsViewSet)
router.register(r'student-logs', StudentLogViewSet, basename='student-logs')
router.register(r'upload', FileUploadViewSet, basename='upload')

class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]
    
    def post(self, request):
        try:
            from .models import User
            from .serializers import UserRegistrationSerializer
            from django.db import IntegrityError
            from startup.models import SiteConfiguration
            import random
            
            # Check if registration is enabled
            config = SiteConfiguration.get_config()
            if not config.registration_enabled:
                return Response(
                    {"error": "Registration is currently disabled. Please try again later."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Check year and department restrictions
            year = request.data.get('year')
            department = request.data.get('department')
            if not config.is_registration_allowed(year=year, department=department):
                return Response(
                    {"error": "Registration is currently restricted for your year or department. Please contact administration."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            print(f"DEBUG: Registration request data: {request.data}")
            
            # Check if user already exists
            email = request.data.get('email', '').strip().lower()
            role = request.data.get('role', 'student')
            # Self sign-up is only for students and staff. Admin and shop admin accounts
            # are created by an admin (Create Shop / sub-admins), never by registration.
            if role not in ('student', 'staff'):
                return Response({'message': 'Invalid role'}, status=status.HTTP_400_BAD_REQUEST)
            
            if User.objects.filter(email=email).exists():
                return Response({'message': 'User with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Role-specific duplicate checking
            if role == 'student':
                roll_no = request.data.get('roll_no', '').strip()
                if roll_no and User.objects.filter(roll_no=roll_no).exists():
                    return Response({'message': 'User with this roll number already exists'}, status=status.HTTP_400_BAD_REQUEST)
            elif role == 'staff':
                staff_code = request.data.get('staff_code', '').strip()
                if staff_code and User.objects.filter(staff_code=staff_code).exists():
                    return Response({'message': 'User with this staff code already exists'}, status=status.HTTP_400_BAD_REQUEST)
            
            serializer = UserRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                print(f"DEBUG: Serializer validated successfully")
                # Create user but don't save yet
                user_data = serializer.validated_data.copy()
                user_data.pop('confirm_password')
                user_data['username'] = user_data['email']
                user_data['is_verified'] = False  # User needs OTP verification
                
                # Generate OTP
                otp = str(random.randint(100000, 999999))
                otp_data = {
                    'otp': otp,
                    'created_at': timezone.now().isoformat(),
                    'expires_at': (timezone.now() + timedelta(minutes=6)).isoformat()
                }
                
                # Create user with OTP
                user = User.objects.create_user(**user_data)
                user.otp = otp_data
                user.otp_email_sent = False  # Will be updated after email is sent
                user.save()
                
                # Send OTP email asynchronously to avoid blocking
                from threading import Thread
                from .utils import send_otp_email
                
                def send_email_async():
                    try:
                        print(f"📧 Attempting to send email to {user.email}...")
                        email_sent = send_otp_email(user.email, otp, user.name)
                        if email_sent:
                            print(f"✅ EMAIL SENT SUCCESSFULLY to {user.email}")
                            user.otp_email_sent = True
                            user.save()
                        else:
                            print(f"❌ EMAIL FAILED - OTP for {user.email}: (hidden)")
                            print(f"⚠️  User ID: {user.id}")
                            user.otp_email_sent = False
                            user.save()
                    except Exception as e:
                        print(f"❌ EMAIL ERROR - OTP for {user.email}: (hidden)")
                        print(f"⚠️  User ID: {user.id}")
                        print(f"⚠️  Error: {e}")
                        user.otp_email_sent = False
                        user.save()
                        import traceback
                        traceback.print_exc()
                
                # Start email sending in background thread
                Thread(target=send_email_async, daemon=True).start()
                
                # Print OTP to console for development
                print(f"✅ OTP for {user.email}: (hidden)")
                print(f"✅ User ID: {user.id}")
                
                return Response({
                    'message': 'User registered. Please verify with OTP sent to your email',
                    'userId': str(user.id)
                }, status=status.HTTP_201_CREATED)
            else:
                print(f"DEBUG: Serializer validation failed: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        except IntegrityError as e:
            print(f"DEBUG: IntegrityError in registration: {str(e)}")
            if 'email' in str(e):
                return Response({'message': 'User with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)
            elif 'roll_no' in str(e):
                return Response({'message': 'User with this roll number already exists'}, status=status.HTTP_400_BAD_REQUEST)
            elif 'staff_code' in str(e):
                return Response({'message': 'User with this staff code already exists'}, status=status.HTTP_400_BAD_REQUEST)
            return Response({'error': 'Registration failed due to duplicate data'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            print(f"DEBUG: Exception in registration: {str(e)}")
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]
    
    def post(self, request):
        try:
            from .models import User
            from rest_framework_simplejwt.tokens import RefreshToken
            
            user_id = request.data.get('userId')
            otp = request.data.get('otp')
            
            if not user_id or not otp:
                return Response({'error': 'User ID and OTP are required'}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            
            if not user.otp:
                return Response({'error': 'No OTP found for this user'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Check if OTP is expired
            otp_data = user.otp
            expires_at = timezone.datetime.fromisoformat(otp_data['expires_at'].replace('Z', '+00:00'))
            if timezone.now() > expires_at:
                return Response({'error': 'OTP has expired'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Verify OTP
            if otp_data['otp'] != otp:
                return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Mark user as verified and clear OTP
            user.is_verified = True
            user.otp = None
            try:
                from .tasks import send_account_email
                send_account_email.delay('welcome', str(user.id))
            except Exception:
                pass
            user.save()
            
            # Generate token
            refresh = RefreshToken.for_user(user)
            return Response({
                'message': 'OTP verified successfully',
                'user': {
                    'id': str(user.id),
                    'name': user.name,
                    'email': user.email,
                    'role': user.role,
                    'balance': float(user.balance),
                },
                'token': {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh)
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ResendOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]
    
    def post(self, request):
        try:
            from .models import User
            import random
            
            user_id = request.data.get('userId')
            
            if not user_id:
                return Response({'error': 'User ID is required'}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            
            # Generate new OTP
            otp = str(random.randint(100000, 999999))
            otp_data = {
                'otp': otp,
                'created_at': timezone.now().isoformat(),
                'expires_at': (timezone.now() + timedelta(minutes=6)).isoformat()
            }
            
            user.otp = otp_data
            user.save()
            
            # Send new OTP email asynchronously
            from threading import Thread
            from .utils import send_resend_otp_email
            
            def send_email_async():
                try:
                    print(f"📧 Attempting to resend email to {user.email}...")
                    email_sent = send_resend_otp_email(user.email, otp, user.name)
                    if email_sent:
                        print(f"✅ EMAIL SENT SUCCESSFULLY to {user.email}")
                    else:
                        print(f"❌ EMAIL FAILED - OTP for {user.email}: (hidden)")
                except Exception as e:
                    print(f"❌ EMAIL ERROR - OTP for {user.email}: (hidden)")
                    print(f"⚠️  Error: {e}")
                    import traceback
                    traceback.print_exc()
            
            Thread(target=send_email_async, daemon=True).start()
            
            # Print OTP to console for development
            print(f"✅ RESEND OTP for {user.email}: (hidden)")
            
            return Response({
                'message': 'New OTP sent to your email'
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ResendOTPByEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]
    
    def post(self, request):
        try:
            from .models import User
            import random
            
            email = request.data.get('email')
            if not email:
                return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                # Avoid user enumeration; pretend success
                return Response({'message': 'If the email exists, an OTP has been sent'}, status=status.HTTP_200_OK)
            
            if getattr(user, 'is_verified', False):
                return Response({'message': 'Account already verified'}, status=status.HTTP_200_OK)
            
            # Generate new OTP
            otp = str(random.randint(100000, 999999))
            otp_data = {
                'otp': otp,
                'created_at': timezone.now().isoformat(),
                'expires_at': (timezone.now() + timedelta(minutes=6)).isoformat()
            }
            user.otp = otp_data
            user.save()
            
            # Send OTP email asynchronously
            from threading import Thread
            from .utils import send_resend_otp_email
            
            def send_email_async():
                try:
                    print(f"📧 Attempting to send email to {user.email}...")
                    email_sent = send_resend_otp_email(user.email, otp, user.name)
                    if email_sent:
                        print(f"✅ EMAIL SENT SUCCESSFULLY to {user.email}")
                    else:
                        print(f"❌ EMAIL FAILED - OTP for {user.email}: (hidden)")
                except Exception as e:
                    print(f"❌ EMAIL ERROR - OTP for {user.email}: (hidden)")
                    print(f"⚠️  Error: {e}")
                    import traceback
                    traceback.print_exc()
            
            Thread(target=send_email_async, daemon=True).start()
            print(f"✅ OTP for {user.email}: (hidden)")
            
            return Response({'message': 'New OTP sent to your email', 'userId': str(user.id)}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# Forgot Password Flow
class ForgotPasswordRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]

    def post(self, request):
        try:
            from .models import User
            import random

            email = request.data.get('email')
            if not email:
                return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                # Avoid user enumeration; pretend success
                return Response({'message': 'If the email exists, an OTP has been sent', 'userId': None}, status=status.HTTP_200_OK)

            otp = str(random.randint(100000, 999999))
            otp_data = {
                'otp': otp,
                'created_at': timezone.now().isoformat(),
                'expires_at': (timezone.now() + timedelta(minutes=6)).isoformat()
            }
            user.password_reset_otp = otp_data
            user.save()

            # Send OTP email asynchronously
            from threading import Thread
            from .utils import send_password_reset_email
            
            def send_email_async():
                try:
                    print(f"📧 Attempting to send password reset email to {user.email}...")
                    email_sent = send_password_reset_email(user.email, otp, user.name)
                    if email_sent:
                        print(f"✅ EMAIL SENT SUCCESSFULLY to {user.email}")
                    else:
                        print(f"❌ EMAIL FAILED - Password Reset OTP for {user.email}: (hidden)")
                except Exception as e:
                    print(f"❌ EMAIL ERROR - Password Reset OTP for {user.email}: (hidden)")
                    print(f"⚠️  Error: {e}")
                    import traceback
                    traceback.print_exc()
            
            Thread(target=send_email_async, daemon=True).start()
            print(f"✅ Password Reset OTP for {user.email}: (hidden)")

            return Response({'message': 'OTP sent', 'userId': str(user.id)}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class VerifyResetOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]

    def post(self, request):
        try:
            from .models import User
            import uuid

            user_id = request.data.get('userId')
            otp = request.data.get('otp')
            if not user_id or not otp:
                return Response({'error': 'User ID and OTP are required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            if not user.password_reset_otp:
                return Response({'error': 'No OTP requested'}, status=status.HTTP_400_BAD_REQUEST)
            otp_data = user.password_reset_otp
            expires_at = timezone.datetime.fromisoformat(otp_data['expires_at'].replace('Z', '+00:00'))
            if timezone.now() > expires_at:
                return Response({'error': 'OTP has expired'}, status=status.HTTP_400_BAD_REQUEST)
            if otp_data['otp'] != otp:
                return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)

            token = uuid.uuid4().hex
            token_data = {
                'token': token,
                'created_at': timezone.now().isoformat(),
                'expires_at': (timezone.now() + timedelta(minutes=30)).isoformat(),
            }
            user.password_reset_token = token_data
            user.save()
            return Response({'resetToken': token}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]

    def post(self, request):
        try:
            from .models import User
            user_id = request.data.get('userId')
            token = request.data.get('resetToken')
            new_password = request.data.get('newPassword')
            if not user_id or not token or not new_password:
                return Response({'error': 'Missing fields'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            if not user.password_reset_token:
                return Response({'error': 'No reset token'}, status=status.HTTP_400_BAD_REQUEST)
            token_data = user.password_reset_token
            expires_at = timezone.datetime.fromisoformat(token_data['expires_at'].replace('Z', '+00:00'))
            if timezone.now() > expires_at:
                return Response({'error': 'Reset token expired'}, status=status.HTTP_400_BAD_REQUEST)
            if token_data['token'] != token:
                return Response({'error': 'Invalid reset token'}, status=status.HTTP_400_BAD_REQUEST)

            user.set_password(new_password)
            user.password_reset_token = None
            user.password_reset_otp = None
            user.save()
            return Response({'message': 'Password reset successful'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ResendResetOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]

    def post(self, request):
        try:
            from .models import User
            import random
            user_id = request.data.get('userId')
            if not user_id:
                return Response({'error': 'User ID is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

            otp = str(random.randint(100000, 999999))
            otp_data = {
                'otp': otp,
                'created_at': timezone.now().isoformat(),
                'expires_at': (timezone.now() + timedelta(minutes=6)).isoformat()
            }
            user.password_reset_otp = otp_data
            user.save()

            # Send OTP email asynchronously
            from threading import Thread
            from .utils import send_password_reset_email
            
            def send_email_async():
                try:
                    print(f"📧 Attempting to resend password reset email to {user.email}...")
                    email_sent = send_password_reset_email(user.email, otp, user.name)
                    if email_sent:
                        print(f"✅ EMAIL SENT SUCCESSFULLY to {user.email}")
                    else:
                        print(f"❌ EMAIL FAILED - Resend Password Reset OTP for {user.email}: (hidden)")
                except Exception as e:
                    print(f"❌ EMAIL ERROR - Resend Password Reset OTP for {user.email}: (hidden)")
                    print(f"⚠️  Error: {e}")
                    import traceback
                    traceback.print_exc()
            
            Thread(target=send_email_async, daemon=True).start()
            print(f"✅ Resend Password Reset OTP for {user.email}: (hidden)")
            
            return Response({'message': 'New OTP sent'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class TestEmailView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    
    def post(self, request):
        """Test endpoint to manually trigger an email"""
        try:
            from .utils import send_otp_email
            
            email = request.data.get('email')
            if not email:
                return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Generate test OTP
            import random
            otp = str(random.randint(100000, 999999))
            
            print(f"🧪 TEST EMAIL: Sending to {email}")
            print(f"🧪 TEST OTP: (hidden)")
            
            # Send test email
            email_sent = send_otp_email(email, otp, "Test User")
            
            if email_sent:
                return Response({
                    'message': 'Test email sent successfully',
                    'email': email,
                    'otp': otp
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'error': 'Failed to send test email',
                    'email': email,
                    'otp': otp
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIPRateThrottle, AccountRateThrottle]
    
    def post(self, request):
        try:
            from .serializers import UserLoginSerializer
            from rest_framework_simplejwt.tokens import RefreshToken
            from startup.models import SiteConfiguration
            
            # Check if login is enabled
            config = SiteConfiguration.get_config()
            if not config.login_enabled:
                return Response(
                    {"error": "Login is currently disabled. Please try again later."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            serializer = UserLoginSerializer(data=request.data)
            if serializer.is_valid():
                user = serializer.validated_data['user']
                
                # Check if user is verified
                if not user.is_verified:
                    return Response({'error': 'Please verify your email first'}, status=status.HTTP_400_BAD_REQUEST)
                
                # Check year and department restrictions for students
                if user.role == 'student':
                    if not config.is_login_allowed(year=user.year, department=user.department):
                        return Response(
                            {"error": "Login is currently restricted for your year or department. Please contact administration."},
                            status=status.HTTP_403_FORBIDDEN
                        )
                
                refresh = RefreshToken.for_user(user)
                
                # Log student/staff login
                if user.role in ['student', 'staff']:
                    from .student_logger import log_student_activity
                    log_student_activity(
                        user=user,
                        action='login',
                        description=f'{user.name} logged in',
                        request=request
                    )
                
                return Response({
                    '_id': str(user.id),
                    'name': user.name,
                    'email': user.email,
                    'role': user.role,
                    'year': user.year,
                    'department': user.department,
                    'shop': str(user.shop.id) if user.shop else None,
                    'balance': float(user.balance),
                    'is_sub_admin': bool(getattr(user, 'is_sub_admin', False)),
                    'parent_admin': str(user.parent_admin.id) if getattr(user, 'parent_admin', None) else None,
                    'token': str(refresh.access_token),
                }, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

urlpatterns = [
    path('users/register/', RegisterView.as_view(), name='register'),
    path('users/verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    path('users/resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    path('users/resend-otp-by-email/', ResendOTPByEmailView.as_view(), name='resend-otp-by-email'),
    path('users/login/', LoginView.as_view(), name='login'),
    path('test-email/', TestEmailView.as_view(), name='test-email'),
    # Forgot password endpoints
    path('users/forgot-password/', ForgotPasswordRequestView.as_view(), name='forgot-password'),
    path('users/verify-reset-otp', VerifyResetOTPView.as_view(), name='verify-reset-otp'),
    path('users/reset-password', ResetPasswordView.as_view(), name='reset-password'),
    path('users/resend-reset-otp', ResendResetOTPView.as_view(), name='resend-reset-otp'),
    path('orders/<uuid:pk>/verify/', OrderViewSet.as_view({'put': 'verify', 'post': 'verify'}), name='order-verify'),
    path('orders/search/', OrderViewSet.as_view({'get': 'search'}), name='order-search'),
    path('orders/<uuid:pk>/reject/', OrderViewSet.as_view({'post': 'reject'}), name='order-reject'),
    path('orders/<uuid:pk>/bill/', OrderViewSet.as_view({'get': 'bill'}), name='order-bill'),
    # Removed QR scan endpoint; orders are retrievable directly by id in details endpoints
    path('orders/<uuid:pk>/mark-item-bought/', OrderViewSet.as_view({'patch': 'mark_item_bought'}), name='order-mark-item-bought'),
    # Manual registration for shop orders action
    path('orders/shop/', OrderViewSet.as_view({'get': 'shop'}), name='order-shop'),
    # PayU Payment Gateway Callbacks & Webhook
    path('orders/payu/success/', OrderViewSet.as_view({'get': 'payu_success', 'post': 'payu_success'}), name='order-payu-success'),
    path('orders/payu/failure/', OrderViewSet.as_view({'get': 'payu_failure', 'post': 'payu_failure'}), name='order-payu-failure'),
    path('orders/payu/webhook/', OrderViewSet.as_view({'get': 'payu_webhook', 'post': 'payu_webhook'}), name='order-payu-webhook'),
    path('orders/<uuid:pk>/reconcile-payu/', OrderViewSet.as_view({'get': 'reconcile_payu', 'post': 'reconcile_payu'}), name='order-reconcile-payu'),
    # Manual registration for shop transactions action
    path('transactions/shop/', TransactionViewSet.as_view({'get': 'shop'}), name='transaction-shop'),
    # Real-time SSE stream (replaces WebSocket for client push)
    path('events/stream/', EventStreamView.as_view(), name='event-stream'),
    # Legacy WebSocket test endpoints
    path('test-websocket/', test_websocket, name='test-websocket'),
    path('test-wallet-update/', test_wallet_update, name='test-wallet-update'),
]

urlpatterns += [
    path('print/available/', AvailableStationsView.as_view(), name='print-available'),
    path('print/bill/', PrintBillView.as_view(), name='print-bill'),
    path('print/jobs/<uuid:job_id>/', PrintJobStatusView.as_view(), name='print-job'),
    path('print-agent/pair/', AgentPairView.as_view(), name='print-agent-pair'),
    path('print-agent/next/', AgentNextView.as_view(), name='print-agent-next'),
    path('print-agent/jobs/<uuid:job_id>/result/', AgentResultView.as_view(), name='print-agent-result'),
    path('student-analytics/overview/', StudentAnalyticsOverviewView.as_view(), name='student-analytics-overview'),
    path('', include(router.urls)),
]


