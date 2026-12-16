import uuid
import json
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from .managers import CustomUserManager


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    roll_no = models.CharField(max_length=255, unique=True, null=True, blank=True)
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=50,
        choices=[
            ('admin', 'Admin'),
            ('shopAdmin', 'Shop Admin'),
            ('student', 'Student'),
            ('staff', 'Staff'),
        ],
        default='student'
    )
    year = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        help_text='Academic year code (for students)'
    )
    department = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text='Department code (for students)'
    )
    staff_code = models.CharField(max_length=255, unique=True, null=True, blank=True)
    shop = models.ForeignKey('Shop', on_delete=models.SET_NULL, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    otp = models.JSONField(null=True, blank=True)
    otp_email_sent = models.BooleanField(default=False)  # Track if OTP email was sent
    password_reset_otp = models.JSONField(null=True, blank=True)
    password_reset_token = models.JSONField(null=True, blank=True)
    balance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_sub_admin = models.BooleanField(default=False)
    parent_admin = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='sub_admins')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'name']

    class Meta:
        db_table = 'users'

    def __str__(self):
        return f"{self.name} ({self.email})"

    def save(self, *args, **kwargs):
        # A full save() of an existing user must never write `balance`: the copy in
        # memory can be stale while an order or refund changes it in the database.
        # Wallet changes go through api.inventory.credit_wallet / debit_wallet.
        if (self.pk and not self._state.adding and kwargs.get('update_fields') is None
                and not kwargs.get('force_insert')):
            kwargs['update_fields'] = [
                f.name for f in self._meta.concrete_fields
                if not f.primary_key and f.name != 'balance'
            ]
        return super().save(*args, **kwargs)
    
    def to_dict(self):
        """Convert model instance to dictionary with string UUIDs"""
        return {
            'id': str(self.id),
            'name': self.name,
            'roll_no': self.roll_no,
            'staff_code': self.staff_code,
            'email': self.email,
            'role': self.role,
            'year': self.year,
            'department': self.department,
            'shop': str(self.shop.id) if self.shop else None,
            'is_verified': self.is_verified,
            'balance': float(self.balance),
            'is_sub_admin': self.is_sub_admin,
            'parent_admin': str(self.parent_admin.id) if self.parent_admin else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class Shop(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    location = models.CharField(max_length=255)
    image = models.CharField(max_length=500, blank=True, null=True)  # stores URL or path
    shop_admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='administered_shops')
    is_active = models.BooleanField(default=True)
    is_open = models.BooleanField(default=True)
    final_validity_time = models.DateTimeField()
    next_opening_time = models.DateTimeField()
    disabled_categories = models.JSONField(default=list)
    qr_validity_minutes = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(60)]
    )
    # Made-to-order shops: the shop moves each order through these steps
    # (e.g. accepted -> cooking -> ready). List of {key, label, icon}.
    order_flow_enabled = models.BooleanField(default=False)
    order_flow_stages = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'shops'

    def __str__(self):
        return self.name
    
    def to_dict(self):
        """Convert model instance to dictionary with string UUIDs"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'location': self.location,
            'image': self.image.url if self.image else None,
            'shop_admin': str(self.shop_admin.id),
            'is_active': self.is_active,
            'is_open': self.is_open,
            'disabled_categories': self.disabled_categories,
            'final_validity_time': self.final_validity_time.isoformat() if self.final_validity_time else None,
            'next_opening_time': self.next_opening_time.isoformat() if self.next_opening_time else None,
            'qr_validity_minutes': self.qr_validity_minutes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class Product(models.Model):
    CATEGORY_CHOICES = [
        ('breakfast', 'Breakfast'),
        ('lunch', 'Lunch'),
        ('food', 'Food'),
        ('beverages', 'Beverages'),
        ('snacks', 'Snacks'),
        ('stationery', 'Stationery'),
        ('electronics', 'Electronics'),
        ('others', 'Others'),
    ]
    
    STOCK_MODE_CHOICES = [
        ('stock', 'Stock'),
        ('live_stock', 'Live Stock'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(default=0)
    stock_mode = models.CharField(max_length=20, choices=STOCK_MODE_CHOICES, default='stock')
    # Only matters in made-to-order shops: True = cooked after ordering (order goes
    # through the shop's status steps), False = ready item (normal pickup flow).
    made_to_order = models.BooleanField(default=False)
    image = models.CharField(max_length=500, blank=True, null=True)  # Changed to CharField to store image path
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='others')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='products')
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'products'

    def __str__(self):
        return f"{self.name} - {self.shop.name}"
    
    def to_dict(self):
        """Convert model instance to dictionary with string UUIDs"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'price': float(self.price),
            'stock': self.stock,
            'stock_mode': self.stock_mode,
            'made_to_order': self.made_to_order,
            'image': self.image,
            'category': self.category,
            'shop': str(self.shop.id),
            'is_available': self.is_available,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_id = models.CharField(max_length=255, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='orders')
    order_items = models.JSONField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    payment_result = models.JSONField(null=True, blank=True)
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    qr_code = models.TextField(blank=True, null=True)
    qr_valid_until = models.DateTimeField(null=True, blank=True)
    balance_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    held_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    final_validity = models.DateTimeField(null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='pending')
    expires_at = models.DateTimeField()
    # True while this order holds stock (taken at checkout, given back on expiry/cancel/reject).
    stock_reserved = models.BooleanField(default=False)
    # Made-to-order progress. flow_stages is a copy of the shop's steps taken when the
    # order was placed (later edits to the shop don't break running orders).
    flow_stages = models.JSONField(default=list, blank=True)
    flow_stage = models.CharField(max_length=40, blank=True, default='')
    flow_history = models.JSONField(default=list, blank=True)
    # Offers: subtotal = item total, total_price = what the student pays
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    offer_title = models.CharField(max_length=80, blank=True, default='')
    offer_code = models.CharField(max_length=20, blank=True, default='')
    # One-time paper bill: once printed, the paper is the proof (no QR/number check, no expiry refund)
    bill_printed_at = models.DateTimeField(null=True, blank=True)
    bill_station = models.ForeignKey('PrintStation', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'orders'
        indexes = [
            models.Index(fields=['user', '-created_at'], name='orders_user_created_idx'),
            models.Index(fields=['shop', '-created_at'], name='orders_shop_created_idx'),
            models.Index(fields=['status', 'is_paid', 'expires_at'], name='orders_expiry_idx'),
            models.Index(fields=['-created_at'], name='orders_created_idx'),
        ]

    def __str__(self):
        return f"Order {self.order_id} - {self.user.name}"
    
    def to_dict(self):
        """Convert model instance to dictionary with string UUIDs"""
        return {
            'id': str(self.id),
            'order_id': self.order_id,
            'user': str(self.user.id),
            'shop': str(self.shop.id),
            'order_items': self.order_items,
            'total_price': float(self.total_price),
            'payment_result': self.payment_result,
            'is_paid': self.is_paid,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None,
            'qr_code': self.qr_code,
            'qr_valid_until': self.qr_valid_until.isoformat() if self.qr_valid_until else None,
            'balance_amount': float(self.balance_amount),
            'held_amount': float(self.held_amount),
            'final_validity': self.final_validity.isoformat() if self.final_validity else None,
            'is_verified': self.is_verified,
            'verified_at': self.verified_at.isoformat() if self.verified_at else None,
            'status': self.status,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class Transaction(models.Model):
    TYPE_CHOICES = [
        ('credit', 'Credit'),
        ('debit', 'Debit'),
        ('payment', 'Payment'),
        ('refund', 'Refund'),
        ('verification', 'Verification'),
        ('expiry', 'Expiry'),
        ('cancellation', 'Cancellation'),
        ('forfeiture', 'Forfeiture'),
    ]
    
    STATUS_CHOICES = [
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('pending', 'Pending'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('balance', 'Balance'),
        ('razorpay', 'Razorpay'),
        ('payu', 'PayU'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, null=True, blank=True, related_name='transactions')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, null=True, blank=True, related_name='transactions')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='success')
    payment_method = models.CharField(max_length=50, choices=PAYMENT_METHOD_CHOICES, null=True, blank=True)
    description = models.TextField(blank=True, null=True)
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transactions'

    def __str__(self):
        return f"{self.type} - {self.user.name} - {self.amount}"


class ShopLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='logs')
    action = models.CharField(max_length=100)
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    details = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'shop_logs'

    def __str__(self):
        return f"{self.action} - {self.shop.name}"


class StudentAnalytics(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='analytics')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, null=True, blank=True, related_name='student_analytics')
    total_spent = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_orders = models.IntegerField(default=0)
    favorite_products = models.JSONField(default=list)
    spending_pattern = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'student_analytics'
        verbose_name_plural = 'Student Analytics'

    def __str__(self):
        return f"Analytics - {self.user.name}"


class StudentLog(models.Model):
    ACTION_CHOICES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('view_shops', 'View Shops'),
        ('view_products', 'View Products'),
        ('add_to_cart', 'Add to Cart'),
        ('remove_from_cart', 'Remove from Cart'),
        ('place_order', 'Place Order'),
        ('view_order', 'View Order'),
        ('cancel_order', 'Cancel Order'),
        ('add_balance', 'Add Balance'),
        ('view_profile', 'View Profile'),
        ('update_profile', 'Update Profile'),
        ('view_transactions', 'View Transactions'),
        ('other', 'Other'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='student_logs')
    action = models.CharField(max_length=100, choices=ACTION_CHOICES)
    description = models.TextField(blank=True, null=True)
    shop = models.ForeignKey(Shop, on_delete=models.SET_NULL, null=True, blank=True, related_name='student_logs')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='student_logs')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name='student_logs')
    metadata = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'student_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['action', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.name} - {self.action} - {self.created_at}" 

class Offer(models.Model):
    """A discount at checkout. With a code the student types it; without a code it is
    applied automatically (the best automatic offer for the cart wins).
    shop = None means the offer works in every shop."""
    TYPE_CHOICES = [('percent', 'Percent off'), ('flat', 'Flat amount off')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=80)
    description = models.CharField(max_length=200, blank=True, default='')
    code = models.CharField(max_length=20, blank=True, default='', db_index=True,
                            help_text='Leave empty for an automatic offer')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, null=True, blank=True, related_name='offers')
    discount_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='percent')
    value = models.DecimalField(max_digits=8, decimal_places=2)
    max_discount = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    min_order_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit_total = models.PositiveIntegerField(null=True, blank=True)
    usage_limit_per_user = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='offers_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'offers'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.code or 'auto'})"


class OfferRedemption(models.Model):
    """One use of an offer. Deleted again if the order is refunded, so the use comes back."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name='redemptions')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='offer_redemptions')
    order = models.OneToOneField('Order', on_delete=models.CASCADE, related_name='offer_redemption')
    discount = models.DecimalField(max_digits=8, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'offer_redemptions'
        indexes = [models.Index(fields=['offer', 'user'], name='offer_user_idx')]


class Banner(models.Model):
    """Promotional slide on the home page (canteen offers, club events, notices).
    image: wide picture for tablets/desktops (3:1, e.g. 1500x500).
    mobile_image: optional picture for phones (2:1, e.g. 1080x540); falls back to image."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100, help_text='Short name; also read out by screen readers')
    subtitle = models.CharField(max_length=200, blank=True, default='')
    image = models.CharField(max_length=500)
    mobile_image = models.CharField(max_length=500, blank=True, default='')
    link_url = models.CharField(max_length=500, blank=True, default='',
                                help_text='/shop/<id>, /orders ... or https://… (empty = not clickable)')
    open_in_new_tab = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    clicks = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='banners_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'banners'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return self.title


class PrintStation(models.Model):
    """A place where students can print a one-time paper bill.

    network: a LAN thermal printer the server reaches directly (raw ESC/POS on port 9100).
    kiosk:   a kiosk/tablet running the /print-station page, which prints to its USB printer.
    """
    KIND_CHOICES = [('network', 'Network printer'), ('kiosk', 'Kiosk')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60, unique=True)
    location = models.CharField(max_length=120, blank=True, default='')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default='kiosk')
    host = models.CharField(max_length=100, blank=True, default='')
    port = models.PositiveIntegerField(default=9100)
    paper_width = models.PositiveSmallIntegerField(default=58)  # 58 or 80 mm
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)
    # kiosk pairing: admin makes a short code, the kiosk trades it for a long secret token
    pairing_code = models.CharField(max_length=12, blank=True, default='')
    pairing_expires_at = models.DateTimeField(null=True, blank=True)
    token_hash = models.CharField(max_length=64, blank=True, default='', db_index=True)
    paired_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'print_stations'
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class PrintJob(models.Model):
    STATUS_CHOICES = [('queued', 'Queued'), ('sending', 'Sending'), ('done', 'Printed'), ('failed', 'Failed')]
    KIND_CHOICES = [('bill', 'Bill'), ('reprint', 'Reprint'), ('test', 'Test')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    station = models.ForeignKey(PrintStation, on_delete=models.CASCADE, related_name='jobs')
    order = models.ForeignKey('Order', on_delete=models.CASCADE, null=True, blank=True, related_name='print_jobs')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default='bill')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='queued')
    payload = models.TextField()  # base64 ESC/POS bytes
    error = models.CharField(max_length=200, blank=True, default='')
    requested_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='print_jobs')
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'print_jobs'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['station', 'status', 'created_at'], name='print_jobs_queue_idx'),
                   models.Index(fields=['order', 'status'], name='print_jobs_order_idx')]
