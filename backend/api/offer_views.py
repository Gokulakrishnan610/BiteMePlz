"""Offers API: staff manage offers; students see a shop's offers and preview their bill."""
import re
from decimal import Decimal

from django.db.models import Count, Q
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .inventory import validate_cart
from .models import Offer, Shop
from .offers import OfferError, describe, discount_for, live_offers, pick_offer, usage_problem


class OfferSerializer(serializers.ModelSerializer):
    shop_id = serializers.UUIDField(required=False, allow_null=True)
    shop_name = serializers.CharField(source='shop.name', read_only=True, default='All shops')
    used = serializers.IntegerField(read_only=True, default=0)
    summary = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = ['id', 'title', 'description', 'code', 'shop_id', 'shop_name', 'discount_type', 'value',
                  'max_discount', 'min_order_amount', 'starts_at', 'ends_at', 'usage_limit_total',
                  'usage_limit_per_user', 'is_active', 'used', 'summary', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_summary(self, obj):
        return describe(obj)

    def validate_code(self, v):
        v = (v or '').strip().upper()
        if v and not re.fullmatch(r'[A-Z0-9]{3,20}', v):
            raise serializers.ValidationError('Use 3-20 letters or digits (e.g. LUNCH20).')
        return v

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = self.context['request'].user
        inst = self.instance
        get = lambda k, d=None: attrs.get(k, getattr(inst, k, d) if inst else d)
        # shop admins only ever create/edit offers for their own shop
        if user.role == 'shopAdmin':
            attrs['shop_id'] = user.shop_id
        elif 'shop_id' in attrs and attrs['shop_id'] and not Shop.objects.filter(id=attrs['shop_id']).exists():
            raise serializers.ValidationError({'shop_id': 'Shop not found.'})
        dtype, value = get('discount_type', 'percent'), get('value')
        if value is None or Decimal(str(value)) <= 0:
            raise serializers.ValidationError({'value': 'Discount must be more than 0.'})
        if dtype == 'percent' and Decimal(str(value)) > 90:
            raise serializers.ValidationError({'value': 'Percent discount can be at most 90%.'})
        if get('min_order_amount') is not None and Decimal(str(get('min_order_amount'))) < 0:
            raise serializers.ValidationError({'min_order_amount': 'Cannot be negative.'})
        s, e = get('starts_at'), get('ends_at')
        if s and e and e <= s:
            raise serializers.ValidationError({'ends_at': 'End must be after start.'})
        code = get('code', '')
        if code:
            shop_id = attrs.get('shop_id', getattr(inst, 'shop_id', None) if inst else None)
            # a code must be unique wherever it could apply (same shop, or campus-wide)
            clash = Offer.objects.filter(code__iexact=code, is_active=True)
            if shop_id:
                clash = clash.filter(Q(shop_id=shop_id) | Q(shop__isnull=True))
            if inst:
                clash = clash.exclude(pk=inst.pk)
            if clash.exists():
                raise serializers.ValidationError({'code': 'Another active offer already uses this code.'})
        return attrs


class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, 'role', None) in ('admin', 'shopAdmin')


class OfferViewSet(viewsets.ModelViewSet):
    serializer_class = OfferSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaff]

    def get_permissions(self):
        if self.action in ('available', 'preview'):
            return [permissions.IsAuthenticated()]
        return super().get_permissions()

    def get_queryset(self):
        qs = Offer.objects.select_related('shop').annotate(used=Count('redemptions'))
        user = self.request.user
        if user.role == 'shopAdmin':
            return qs.filter(shop_id=user.shop_id)  # campus-wide offers are managed by admins
        if user.role == 'admin':
            return qs
        return qs.none()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=['get'])
    def available(self, request):
        """Offers a student can use in a shop right now (for the cart and shop page)."""
        shop = Shop.objects.filter(id=request.query_params.get('shop_id')).first()
        if not shop:
            return Response([])
        out = []
        for o in live_offers(shop).order_by('min_order_amount'):
            problem = usage_problem(o, request.user)
            out.append({'id': str(o.id), 'title': o.title, 'description': o.description, 'code': o.code,
                        'automatic': not o.code, 'summary': describe(o),
                        'min_order_amount': str(o.min_order_amount), 'usable': problem is None,
                        'reason': problem or '', 'ends_at': o.ends_at.isoformat() if o.ends_at else None,
                        'shop_wide': o.shop_id is not None})
        return Response(out)

    @action(detail=False, methods=['post'])
    def preview(self, request):
        """Bill for the cart: item total, discount, to pay. Nothing is saved."""
        try:
            shop, lines, subtotal = validate_cart(request.data.get('order_items'), request.data.get('shop_id'))
        except serializers.ValidationError as exc:
            detail = exc.detail[0] if isinstance(exc.detail, list) else exc.detail
            return Response({'error': str(detail)}, status=status.HTTP_400_BAD_REQUEST)
        code = request.data.get('offer_code')
        error = ''
        try:
            offer, discount, message = pick_offer(shop, request.user, subtotal, code)
        except OfferError as exc:
            error = str(exc)
            offer, discount, message = pick_offer(shop, request.user, subtotal, None)
        # what the student could unlock by adding a bit more
        hint = ''
        for o in live_offers(shop).filter(code='').order_by('min_order_amount'):
            if subtotal < o.min_order_amount and not usage_problem(o, request.user):
                hint = f'Add ₹{(o.min_order_amount - subtotal).quantize(Decimal("0.01"))} more to get {describe(o)}'
                break
        return Response({
            'subtotal': str(subtotal), 'discount': str(discount), 'total': str(subtotal - discount),
            'offer': {'title': offer.title, 'code': offer.code, 'summary': describe(offer)} if offer else None,
            'message': message, 'error': error, 'hint': hint,
        })
