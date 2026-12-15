from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Shop, Product, Order, Transaction, ShopLog, StudentAnalytics, StudentLog
from django.urls import path
from django.http import FileResponse, HttpResponseForbidden
from django.conf import settings
import os
from django.utils.html import format_html
from django.contrib.admin import AdminSite
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import get_random_string


def _build_password_change_entries(recent_password_changes):
    if not recent_password_changes:
        return '<p>No recent password changes found.</p>'
    return ''.join(
        '<div class="log-entry">'
        '<strong>Date:</strong> ' + log.created_at.strftime('%Y-%m-%d %H:%M:%S') + '<br>'
        '<strong>Changed By:</strong> ' + (log.performed_by.email if log.performed_by else 'Unknown') + '<br>'
        '<strong>Details:</strong> ' + str(log.details.get('admin_user', 'N/A')) +
        '</div>'
        for log in recent_password_changes
    )


class CustomUserAdmin(UserAdmin):
    def save_model(self, request, obj, form, change):
        # Wallet top-ups/corrections from the admin page: apply only the difference,
        # atomically, and keep a record (User.save() itself never writes balance).
        from decimal import Decimal
        from django.db import transaction as db_transaction
        from .inventory import credit_wallet, debit_wallet, InsufficientBalance
        balance_changed = change and 'balance' in getattr(form, 'changed_data', [])
        if not balance_changed:
            return super().save_model(request, obj, form, change)
        old = Decimal(str(form.initial.get('balance') or 0))
        new = Decimal(str(obj.balance or 0))
        delta = new - old
        with db_transaction.atomic():
            super().save_model(request, obj, form, change)
            if delta > 0:
                credit_wallet(obj.pk, delta)
            elif delta < 0:
                try:
                    debit_wallet(obj.pk, -delta)
                except InsufficientBalance:
                    raise ValueError('Balance would go below zero')
            if delta:
                Transaction.objects.create(
                    user=obj, amount=abs(delta), type='credit' if delta > 0 else 'debit',
                    status='success', payment_method='admin',
                    description=f'Wallet {"top-up" if delta > 0 else "correction"} by admin {request.user.email}',
                    metadata={'reason': 'admin_wallet_edit', 'old_shown': str(old), 'new_shown': str(new)},
                )
        obj.refresh_from_db(fields=['balance'])

    list_display = ('name', 'email', 'role', 'get_identifier', 'is_verified', 'otp_status', 'get_year_dept', 'balance', 'created_at')
    list_filter = ('role', 'is_verified', 'created_at', 'year', 'department')
    search_fields = ('name', 'email', 'roll_no', 'staff_code')
    ordering = ('-created_at',)
    
    def get_identifier(self, obj):
        """Display roll_no for students or staff_code for staff"""
        if obj.role == 'student':
            return obj.roll_no or '-'
        elif obj.role == 'staff':
            return obj.staff_code or '-'
        return '-'
    get_identifier.short_description = 'Roll No / Staff Code'
    
    def get_year_dept(self, obj):
        """Display year and department for students only"""
        if obj.role == 'student':
            year_display = obj.year or '-'
            dept_display = obj.department or '-'
            return f"{year_display} / {dept_display}"
        return '-'
    get_year_dept.short_description = 'Year / Dept'
    
    def otp_status(self, obj):
        """Show if OTP email was sent"""
        if obj.otp_email_sent:
            return format_html('<span style="color: green;">✅ Sent</span>')
        else:
            return format_html('<span style="color: red;">❌ Not Sent</span>')
    
    otp_status.short_description = 'Email Sent'
    
    fieldsets = UserAdmin.fieldsets + (
        ('REC Kiosk Info', {'fields': ('name', 'role', 'shop', 'is_verified', 'otp', 'password_reset_otp', 'password_reset_token', 'balance')}),
        ('Student Info', {'fields': ('roll_no', 'year', 'department'), 'classes': ('collapse',)}),
        ('Staff Info', {'fields': ('staff_code',), 'classes': ('collapse',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('REC Kiosk Info', {'fields': ('name', 'role', 'shop', 'is_verified', 'otp', 'password_reset_otp', 'password_reset_token', 'balance')}),
        ('Student Info', {'fields': ('roll_no', 'year', 'department')}),
        ('Staff Info', {'fields': ('staff_code',)}),
    )
    
    actions = ['view_password_reset_info', 'send_test_email']
    
    def send_test_email(self, request, queryset):
        """Send a test OTP email to selected users"""
        from .utils import send_otp_email
        import random
        
        results = []
        success_count = 0
        fail_count = 0
        
        for user in queryset:
            try:
                otp = str(random.randint(100000, 999999))
                email_sent = send_otp_email(user.email, otp, user.name)
                
                if email_sent:
                    success_count += 1
                    results.append(f"✅ {user.name} ({user.email}) - OTP: {otp}")
                else:
                    fail_count += 1
                    results.append(f"❌ {user.name} ({user.email}) - Failed to send")
            except Exception as e:
                fail_count += 1
                results.append(f"❌ {user.name} ({user.email}) - Error: {str(e)}")
        
        # Show detailed results
        for result in results:
            if "✅" in result:
                self.message_user(request, result, messages.SUCCESS)
            else:
                self.message_user(request, result, messages.ERROR)
        
        # Show summary
        if success_count > 0:
            self.message_user(request, f"✅ Successfully sent {success_count} email(s)", messages.SUCCESS)
        if fail_count > 0:
            self.message_user(request, f"❌ Failed to send {fail_count} email(s)", messages.ERROR)
    
    send_test_email.short_description = "📧 Send test OTP email to selected users"

    @staticmethod
    def _password_changes_html(user, recent_password_changes):
        if not (user.role == 'shopAdmin' and user.shop):
            return ''
        return '<h2>Recent Password Changes</h2>' + _build_password_change_entries(recent_password_changes)

    def view_password_reset_info(self, request, queryset):
        """View password reset information for selected users"""
        if len(queryset) != 1:
            self.message_user(request, 'Please select exactly one user to view password reset info.', messages.ERROR)
            return
        
        user = queryset.first()
        
        # Get password reset information
        has_reset_otp = bool(user.password_reset_otp)
        has_reset_token = bool(user.password_reset_token)
        
        # Get recent password change logs if it's a shop admin
        recent_password_changes = []
        if user.role == 'shopAdmin' and user.shop:
            recent_password_changes = ShopLog.objects.filter(
                shop=user.shop,
                action='admin_password_changed'
            ).order_by('-created_at')[:5]
        
        # Return HTML with password reset information
        from django.http import HttpResponse
        html = f'''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Password Reset Info - {user.email}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                .info {{ background: #f0f0f0; padding: 15px; border-radius: 4px; margin-bottom: 20px; }}
                .status {{ padding: 8px; border-radius: 4px; margin: 5px 0; }}
                .status.active {{ background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }}
                .status.inactive {{ background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }}
                .log-entry {{ background: #fff; padding: 10px; border: 1px solid #ddd; border-radius: 4px; margin: 5px 0; }}
                .button {{ background: #007cba; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; text-decoration: none; display: inline-block; margin: 5px; }}
                .button:hover {{ background: #005a87; }}
            </style>
        </head>
        <body>
            <h1>Password Reset Information</h1>
            <div class="info">
                <strong>User:</strong> {user.name}<br>
                <strong>Email:</strong> {user.email}<br>
                <strong>Role:</strong> {user.role}<br>
                <strong>Shop:</strong> {user.shop.name if user.shop else 'None'}
            </div>
            
            <h2>Current Password Reset Status</h2>
            <div class="status {'active' if has_reset_otp else 'inactive'}">
                <strong>Reset OTP:</strong> {'Active' if has_reset_otp else 'None'}
            </div>
            <div class="status {'active' if has_reset_token else 'inactive'}">
                <strong>Reset Token:</strong> {'Active' if has_reset_token else 'None'}
            </div>
            
            {self._password_changes_html(user, recent_password_changes)}
            
            <h2>Actions</h2>
            <a href="{reverse('admin:api_user_change', args=[user.id])}" class="button">Back to User</a>
            <a href="{reverse('admin:index')}" class="button">Admin Home</a>
        </body>
        </html>
        '''
        return HttpResponse(html)
    
    view_password_reset_info.short_description = "View Password Reset Info"


class ShopAdmin(admin.ModelAdmin):
    list_display = ('name', 'location', 'shop_admin', 'shop_admin_email', 'is_active', 'is_open', 'created_at')
    list_filter = ('is_active', 'is_open', 'created_at')
    search_fields = ('name', 'location', 'shop_admin__name', 'shop_admin__email')
    ordering = ('-created_at',)
    actions = ['change_shop_admin_password', 'view_password_reset_info']

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if 'disabled_categories' in form.base_fields:
            form.base_fields['disabled_categories'].required = False
            form.base_fields['disabled_categories'].initial = '[]'
            form.base_fields['disabled_categories'].help_text = 'JSON list of disabled categories. Leave empty or enter []'
        return form

    def save_model(self, request, obj, form, change):
        # Ensure disabled_categories is always a list, never None
        if not obj.disabled_categories:
            obj.disabled_categories = []
        super().save_model(request, obj, form, change)
    
    def shop_admin_email(self, obj):
        """Display shop admin email for easy reference"""
        if obj.shop_admin:
            return obj.shop_admin.email
        return "No admin"
    shop_admin_email.short_description = "Admin Email"
    shop_admin_email.admin_order_field = 'shop_admin__email'
    
    def change_shop_admin_password(self, request, queryset):
        """Change password for selected shops' admin users"""
        if len(queryset) != 1:
            self.message_user(request, 'Please select exactly one shop to change password.', messages.ERROR)
            return
        
        shop = queryset.first()
        if not shop.shop_admin:
            self.message_user(request, f'Shop "{shop.name}" has no admin user.', messages.ERROR)
            return
        
        # Get the new password from the request
        new_password = request.POST.get('new_password')
        if not new_password:
            self.message_user(request, 'New password is required.', messages.ERROR)
            return
        
        if len(new_password) < 6:
            self.message_user(request, 'Password must be at least 6 characters long.', messages.ERROR)
            return
        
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
        
        self.message_user(
            request, 
            f'Password changed successfully for shop "{shop.name}" admin ({shop.shop_admin.email})',
            messages.SUCCESS
        )
    
    change_shop_admin_password.short_description = "Change shop admin password"
    
    def view_password_reset_info(self, request, queryset):
        """View password reset information for selected shops' admin users"""
        if len(queryset) != 1:
            self.message_user(request, 'Please select exactly one shop to view password reset info.', messages.ERROR)
            return
        
        shop = queryset.first()
        if not shop.shop_admin:
            self.message_user(request, f'Shop "{shop.name}" has no admin user.', messages.ERROR)
            return
        
        # Redirect to the password reset info view
        return redirect(reverse('admin:shop_password_reset_info', args=[shop.id]))
    
    view_password_reset_info.short_description = "View Password Reset Info"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<path:object_id>/change-password/',
                self.admin_site.admin_view(self.change_password_view),
                name='shop_change_password',
            ),
            path(
                '<path:object_id>/password-reset-info/',
                self.admin_site.admin_view(self.password_reset_info_view),
                name='shop_password_reset_info',
            ),
        ]
        return custom_urls + urls
    
    def change_password_view(self, request, object_id):
        """Custom view for changing shop admin password"""
        if request.method == 'POST':
            try:
                shop = Shop.objects.get(id=object_id)
                if not shop.shop_admin:
                    messages.error(request, f'Shop "{shop.name}" has no admin user.')
                    return redirect(reverse('admin:api_shop_change', args=[object_id]))
                
                new_password = request.POST.get('new_password')
                if not new_password:
                    messages.error(request, 'New password is required.')
                    return redirect(reverse('admin:api_shop_change', args=[object_id]))
                
                if len(new_password) < 6:
                    messages.error(request, 'Password must be at least 6 characters long.')
                    return redirect(reverse('admin:api_shop_change', args=[object_id]))
                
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
                
                messages.success(
                    request, 
                    f'Password changed successfully for shop "{shop.name}" admin ({shop.shop_admin.email})'
                )
                
            except Shop.DoesNotExist:
                messages.error(request, 'Shop not found.')
            except Exception as e:
                messages.error(request, f'Error changing password: {str(e)}')
            
            return redirect(reverse('admin:api_shop_change', args=[object_id]))
        
        # GET request - show password change form
        try:
            shop = Shop.objects.get(id=object_id)
            if not shop.shop_admin:
                messages.error(request, f'Shop "{shop.name}" has no admin user.')
                return redirect(reverse('admin:api_shop_change', args=[object_id]))
            
            # Return a simple HTML form for password input
            from django.http import HttpResponse
            html = f'''
            <!DOCTYPE html>
            <html>
            <head>
                <title>Change Password - {shop.name}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .form-group {{ margin-bottom: 20px; }}
                    label {{ display: block; margin-bottom: 5px; font-weight: bold; }}
                    input[type="password"] {{ width: 300px; padding: 8px; border: 1px solid #ddd; border-radius: 4px; }}
                    button {{ background: #007cba; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; }}
                    button:hover {{ background: #005a87; }}
                    .info {{ background: #f0f0f0; padding: 15px; border-radius: 4px; margin-bottom: 20px; }}
                </style>
            </head>
            <body>
                <h1>Change Admin Password</h1>
                <div class="info">
                    <strong>Shop:</strong> {shop.name}<br>
                    <strong>Admin:</strong> {shop.shop_admin.email}
                </div>
                <form method="POST">
                    <div class="form-group">
                        <label for="new_password">New Password:</label>
                        <input type="password" id="new_password" name="new_password" required minlength="6" placeholder="Enter new password (min 6 characters)">
                    </div>
                    <button type="submit">Change Password</button>
                    <a href="{reverse('admin:api_shop_change', args=[object_id])}" style="margin-left: 10px; color: #007cba;">Cancel</a>
                </form>
            </body>
            </html>
            '''
            return HttpResponse(html)

        except Shop.DoesNotExist:
            messages.error(request, 'Shop not found.')
            return redirect(reverse('admin:api_shop_change', args=[object_id]))

    def password_reset_info_view(self, request, object_id):
        """Custom view for viewing password reset information"""
        try:
            shop = Shop.objects.get(id=object_id)
            if not shop.shop_admin:
                messages.error(request, f'Shop "{shop.name}" has no admin user.')
                return redirect(reverse('admin:api_shop_change', args=[object_id]))

            admin_user = shop.shop_admin
            
            # Get password reset information
            has_reset_otp = bool(admin_user.password_reset_otp)
            has_reset_token = bool(admin_user.password_reset_token)
            
            # Get recent password change logs
            from django.utils import timezone
            recent_password_changes = ShopLog.objects.filter(
                shop=shop,
                action='admin_password_changed'
            ).order_by('-created_at')[:5]
            
            # Return HTML with password reset information
            from django.http import HttpResponse
            html = f'''
            <!DOCTYPE html>
            <html>
            <head>
                <title>Password Reset Info - {shop.name}</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .info {{ background: #f0f0f0; padding: 15px; border-radius: 4px; margin-bottom: 20px; }}
                    .status {{ padding: 8px; border-radius: 4px; margin: 5px 0; }}
                    .status.active {{ background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }}
                    .status.inactive {{ background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }}
                    .log-entry {{ background: #fff; padding: 10px; border: 1px solid #ddd; border-radius: 4px; margin: 5px 0; }}
                    .button {{ background: #007cba; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; text-decoration: none; display: inline-block; margin: 5px; }}
                    .button:hover {{ background: #005a87; }}
                    .button.danger {{ background: #dc3545; }}
                    .button.danger:hover {{ background: #c82333; }}
                </style>
            </head>
            <body>
                <h1>Password Reset Information</h1>
                <div class="info">
                    <strong>Shop:</strong> {shop.name}<br>
                    <strong>Admin:</strong> {admin_user.email}<br>
                    <strong>Admin Name:</strong> {admin_user.name}
                </div>
                
                <h2>Current Password Reset Status</h2>
                <div class="status {'active' if has_reset_otp else 'inactive'}">
                    <strong>Reset OTP:</strong> {'Active' if has_reset_otp else 'None'}
                </div>
                <div class="status {'active' if has_reset_token else 'inactive'}">
                    <strong>Reset Token:</strong> {'Active' if has_reset_token else 'None'}
                </div>
                
                <h2>Recent Password Changes</h2>
                {_build_password_change_entries(recent_password_changes)}
                
                <h2>Actions</h2>
                <a href="{reverse('admin:api_shop_change', args=[object_id])}" class="button">Back to Shop</a>
                <a href="{reverse('admin:shop_change_password', args=[object_id])}" class="button">Change Password</a>
                <a href="{reverse('admin:index')}" class="button">Admin Home</a>
            </body>
            </html>
            '''
            return HttpResponse(html)

        except Shop.DoesNotExist:
            messages.error(request, 'Shop not found.')
            return redirect(reverse('admin:api_shop_change', args=[object_id]))


class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'shop', 'price', 'is_available', 'created_at')
    list_filter = ('is_available', 'shop', 'created_at')
    search_fields = ('name', 'shop__name')
    ordering = ('-created_at',)


class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'user', 'shop', 'total_price', 'is_paid', 'is_verified', 'status', 'created_at')
    list_filter = ('is_paid', 'is_verified', 'status', 'created_at')
    search_fields = ('order_id', 'user__name', 'shop__name')
    ordering = ('-created_at',)
    readonly_fields = ('order_id', 'qr_code', 'qr_valid_until')


class TransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'amount', 'status', 'payment_method', 'created_at')
    list_filter = ('type', 'status', 'payment_method', 'created_at')
    search_fields = ('user__name', 'shop__name', 'order__order_id')
    ordering = ('-created_at',)


class ShopLogAdmin(admin.ModelAdmin):
    list_display = ('shop', 'action', 'performed_by', 'created_at')
    list_filter = ('action', 'created_at')
    search_fields = ('shop__name', 'performed_by__name', 'action')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)


class StudentAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_spent', 'total_orders', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__name', 'shop__name')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')


class StudentLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'shop', 'description_short', 'created_at')
    list_filter = ('action', 'created_at', 'shop')
    search_fields = ('user__name', 'user__roll_no', 'user__email', 'description', 'action')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'ip_address', 'user_agent')
    
    def description_short(self, obj):
        if obj.description:
            return obj.description[:50] + '...' if len(obj.description) > 50 else obj.description
        return '-'
    description_short.short_description = 'Description' 


class CustomAdminSite(admin.AdminSite):
    site_header = 'REC Kiosk Admin'
    site_title = 'REC Kiosk Admin Portal'
    index_title = 'Welcome to REC Kiosk Admin'

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('download-db/', self.admin_view(self.download_db), name='download-db'),
            path('api-tester/', self.admin_view(self.api_tester_view), name='api-tester'),
        ]
        return custom_urls + urls

    def download_db(self, request):
        if not request.user.is_superuser:
            return HttpResponseForbidden('You are not authorized to download the database.')
        db_path = settings.DATABASES['default']['NAME']
        if not os.path.exists(db_path):
            return HttpResponseForbidden('Database file not found.')
        response = FileResponse(open(db_path, 'rb'), as_attachment=True, filename='db.sqlite3')
        return response

    def api_tester_view(self, request):
        """View for the API Tester interface"""
        if not request.user.is_superuser:
            return HttpResponseForbidden('You are not authorized to access the API Tester.')
        
        from django.urls import get_resolver
        from django.template.response import TemplateResponse
        
        # Helper to extract endpoints
        endpoints = []
        resolver = get_resolver()
        
        def extract_urls(urlpatterns, prefix=''):
            for pattern in urlpatterns:
                if hasattr(pattern, 'url_patterns'):
                    # Include
                    new_prefix = prefix + str(pattern.pattern)
                    extract_urls(pattern.url_patterns, new_prefix)
                elif hasattr(pattern, 'callback'):
                    # View
                    full_path = prefix + str(pattern.pattern)
                    # Clean up path
                    full_path = '/' + full_path.replace('^', '').replace('$', '')
                    
                    # Filter for API endpoints only
                    if not full_path.startswith('/api/'):
                        continue
                        
                    # Try to determine methods
                    methods = ['GET'] # Default
                    view_class = getattr(pattern.callback, 'view_class', None)
                    if view_class:
                        if hasattr(view_class, 'http_method_names'):
                            methods = [m.upper() for m in view_class.http_method_names if m != 'options']
                    elif hasattr(pattern.callback, 'cls'):
                         if hasattr(pattern.callback.cls, 'http_method_names'):
                            methods = [m.upper() for m in pattern.callback.cls.http_method_names if m != 'options']
                    
                    # Add an entry for each method
                    import re
                    # Extract parameters like <int:pk> or <pk>
                    params = re.findall(r'<([^>]+)>', full_path)
                    clean_params = []
                    for p in params:
                        # Handle types like int:pk
                        if ':' in p:
                            clean_params.append(p.split(':')[1])
                        else:
                            clean_params.append(p)
                            
                    for method in methods:
                        endpoints.append({
                            'path': full_path,
                            'method': method,
                            'name': pattern.name or 'unnamed',
                            'params': clean_params
                        })
        
        extract_urls(resolver.url_patterns)
        
        # Group endpoints by tag (first segment after /api/)
        grouped_endpoints = {}
        for endpoint in endpoints:
            parts = endpoint['path'].strip('/').split('/')
            tag = 'General'
            if len(parts) > 1:
                tag = parts[1].title()
            
            if tag not in grouped_endpoints:
                grouped_endpoints[tag] = []
            grouped_endpoints[tag].append(endpoint)
            
        # Sort groups and endpoints
        sorted_groups = {k: sorted(v, key=lambda x: x['path']) for k, v in sorted(grouped_endpoints.items())}
        
        context = {
            **self.each_context(request),
            'title': 'API Tester',
            'grouped_endpoints': sorted_groups,
        }
        
        return TemplateResponse(request, 'admin/api_tester.html', context)

# Replace the default admin site with the custom one
admin.site = CustomAdminSite()

# Register all models with the custom admin site
admin.site.register(User, CustomUserAdmin)
admin.site.register(Shop, ShopAdmin)
admin.site.register(Product, ProductAdmin)
admin.site.register(Order, OrderAdmin)
admin.site.register(Transaction, TransactionAdmin)
admin.site.register(ShopLog, ShopLogAdmin)
admin.site.register(StudentAnalytics, StudentAnalyticsAdmin)
admin.site.register(StudentLog, StudentLogAdmin)

# Add a link to the download page on the admin index
def custom_index(self, request, extra_context=None):
    if extra_context is None:
        extra_context = {}
    download_button_html = ''
    if request.user.is_superuser:
        download_button_html = format_html(
            '''<div style="margin-bottom:24px;">
                <a href="/admin/download-db/" style="
                    display:inline-block;
                    padding:12px 32px;
                    background:#2563eb;
                    color:#fff;
                    font-size:1.1em;
                    font-weight:600;
                    border-radius:8px;
                    text-decoration:none;
                    box-shadow:0 2px 8px rgba(37,99,235,0.08);
                    margin-top:12px;">
                    4BE Download DB (.sqlite3)
                </a>
                <a href="/admin/api-tester/" style="
                    display:inline-block;
                    padding:12px 32px;
                    background:#447e9b;
                    color:#fff;
                    font-size:1.1em;
                    font-weight:600;
                    border-radius:8px;
                    text-decoration:none;
                    box-shadow:0 2px 8px rgba(68,126,155,0.08);
                    margin-top:12px;
                    margin-left: 12px;">
                    API Tester
                </a>
            </div>'''
        )
    extra_context['download_db_button'] = download_button_html
    response = AdminSite.index(self, request, extra_context=extra_context)
    if hasattr(response, 'render'):
        response.render()
        if 'download_db_button' in extra_context:
            # Insert the button just before the app_list block
            content = response.content.decode('utf-8')
            content = content.replace(
                '<div id="content-main">',
                '<div id="content-main">' + extra_context['download_db_button'],
                1
            )
            response.content = content.encode('utf-8')
    return response

CustomAdminSite.index = custom_index 