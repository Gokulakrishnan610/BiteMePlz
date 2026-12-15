"""Home page banners: public list of live slides; admins manage them."""
import re

from django.core.cache import cache
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .models import Banner

CACHE_KEY = 'banners:live:v1'
_IMG = re.compile(r'^(/media/[\w\-./]+\.(jpe?g|png|gif|webp)|https://[\w\-.]+(:\d+)?/[\w\-./%]+\.(jpe?g|png|gif|webp))$', re.I)
_LINK = re.compile(r'^(/[\w\-./?=&#%]*|https?://[\w\-.]+(:\d+)?(/[\w\-./?=&#%~+:@!$,;]*)?)$', re.I)


class BannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = ['id', 'title', 'subtitle', 'image', 'mobile_image', 'link_url', 'open_in_new_tab', 'sort_order',
                  'is_active', 'starts_at', 'ends_at', 'clicks', 'created_at']
        read_only_fields = ['id', 'clicks', 'created_at']

    def _img(self, v, required):
        v = (v or '').strip()
        if not v:
            if required:
                raise serializers.ValidationError('Upload a picture.')
            return ''
        if not _IMG.match(v):
            raise serializers.ValidationError('Use an uploaded picture (JPG, PNG, GIF or WebP).')
        return v

    def validate_image(self, v):
        return self._img(v, True)

    def validate_mobile_image(self, v):
        return self._img(v, False)

    def validate_link_url(self, v):
        v = (v or '').strip()
        # only app pages (/...) or web addresses; never javascript:, data: etc.
        if v and (not _LINK.match(v) or v.startswith('//')):
            raise serializers.ValidationError('Use an app page like /shop/… or a full web address starting with https://')
        return v

    def validate(self, attrs):
        attrs = super().validate(attrs)
        s = attrs.get('starts_at', getattr(self.instance, 'starts_at', None))
        e = attrs.get('ends_at', getattr(self.instance, 'ends_at', None))
        if s and e and e <= s:
            raise serializers.ValidationError({'ends_at': 'End must be after start.'})
        return attrs


class IsPlatformAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, 'role', None) == 'admin'


class BannerClickThrottle(AnonRateThrottle):
    rate = '30/minute'


class BannerViewSet(viewsets.ModelViewSet):
    serializer_class = BannerSerializer
    queryset = Banner.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]

    def get_permissions(self):
        if self.action in ('live', 'click'):
            return [permissions.AllowAny()]
        return super().get_permissions()

    def get_throttles(self):
        if self.action == 'click':
            return [BannerClickThrottle()]
        return super().get_throttles()

    def _changed(self):
        cache.delete(CACHE_KEY)

    def perform_create(self, serializer):
        if 'sort_order' not in serializer.validated_data:
            last = Banner.objects.order_by('-sort_order').values_list('sort_order', flat=True).first() or 0
            serializer.save(created_by=self.request.user, sort_order=last + 10)
        else:
            serializer.save(created_by=self.request.user)
        self._changed()

    def perform_update(self, serializer):
        serializer.save(); self._changed()

    def perform_destroy(self, instance):
        instance.delete(); self._changed()

    @action(detail=False, methods=['get'])
    def live(self, request):
        """Slides shown on the home page now (cached 60 s)."""
        data = cache.get(CACHE_KEY)
        if data is None:
            now = timezone.now()
            qs = (Banner.objects.filter(is_active=True)
                  .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
                  .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
                  .order_by('sort_order', '-created_at')[:10])
            data = [{'id': str(b.id), 'title': b.title, 'subtitle': b.subtitle, 'image': b.image,
                     'mobile_image': b.mobile_image, 'link_url': b.link_url, 'open_in_new_tab': b.open_in_new_tab}
                    for b in qs]
            cache.set(CACHE_KEY, data, 60)
        return Response(data)

    @action(detail=True, methods=['post'])
    def click(self, request, pk=None):
        Banner.objects.filter(pk=pk).update(clicks=F('clicks') + 1)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['post'])
    def reorder(self, request):
        """Body: {"ids": [id1, id2, ...]} in the new order."""
        ids = request.data.get('ids') or []
        for i, bid in enumerate(ids):
            Banner.objects.filter(pk=bid).update(sort_order=(i + 1) * 10)
        self._changed()
        return Response({'ok': True})
