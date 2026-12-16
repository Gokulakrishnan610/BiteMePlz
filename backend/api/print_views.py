"""Print stations: admin setup, the student's one-time paper bill, and the kiosk print agent."""
import ipaddress
import re
import time
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from .banner_views import IsPlatformAdmin
from .models import Order, PrintJob, PrintStation
from . import printing

_HOST = re.compile(r'^[a-z0-9][a-z0-9.\-]{0,99}$', re.I)


class StationSerializer(serializers.ModelSerializer):
    online = serializers.SerializerMethodField()
    paired = serializers.SerializerMethodField()
    pairing_code = serializers.SerializerMethodField()

    class Meta:
        model = PrintStation
        fields = ['id', 'name', 'location', 'kind', 'host', 'port', 'paper_width', 'is_active', 'sort_order',
                  'online', 'paired', 'pairing_code', 'pairing_expires_at', 'paired_at', 'last_seen_at', 'last_error', 'created_at']
        read_only_fields = ['id', 'pairing_expires_at', 'paired_at', 'last_seen_at', 'last_error', 'created_at']

    def get_online(self, obj):
        return printing.is_online(obj)

    def get_paired(self, obj):
        return bool(obj.token_hash)

    def get_pairing_code(self, obj):
        if obj.pairing_code and obj.pairing_expires_at and obj.pairing_expires_at > timezone.now():
            return obj.pairing_code
        return ''

    def validate_name(self, v):
        v = (v or '').strip()
        if len(v) < 2:
            raise serializers.ValidationError('Give the printer a name students will recognise, e.g. "Main Block Printer 1".')
        return v

    def validate_paper_width(self, v):
        if v not in (58, 80):
            raise serializers.ValidationError('Paper width must be 58 or 80 mm.')
        return v

    def validate_port(self, v):
        if not 1 <= v <= 65535:
            raise serializers.ValidationError('Port must be between 1 and 65535 (usually 9100).')
        return v

    def validate(self, attrs):
        attrs = super().validate(attrs)
        kind = attrs.get('kind', getattr(self.instance, 'kind', 'kiosk'))
        host = (attrs.get('host', getattr(self.instance, 'host', '')) or '').strip()
        if kind == 'network':
            if not host or not _HOST.match(host):
                raise serializers.ValidationError({'host': 'Enter the printer\'s IP address, e.g. 172.16.20.15'})
            try:
                ip = ipaddress.ip_address(host)
            except ValueError:
                ip = None
            # Only printers on the college network (never public addresses or this server itself)
            if ip is None or not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified:
                raise serializers.ValidationError({'host': 'Use the printer\'s college-network IP address (e.g. 172.16.x.x or 192.168.x.x).'})
            attrs['host'] = host
        else:
            attrs['host'] = ''
        return attrs


def _job_json(job):
    return {
        'id': str(job.id), 'kind': job.kind, 'status': job.status, 'error': job.error,
        'station': {'id': str(job.station_id), 'name': job.station.name},
        'order_id': job.order.order_id if job.order_id else None,
        'requested_by': job.requested_by.name if job.requested_by_id else None,
        'created_at': job.created_at.isoformat(), 'finished_at': job.finished_at.isoformat() if job.finished_at else None,
    }


def _find_order(ref):
    ref = str(ref or '').strip()
    try:
        return Order.objects.select_related('user', 'shop').get(pk=uuid.UUID(ref))
    except (ValueError, Order.DoesNotExist):
        return Order.objects.select_related('user', 'shop').filter(order_id=ref.lstrip('#')).first()


class PrintStationViewSet(viewsets.ModelViewSet):
    """Back office: add printers/kiosks, pair kiosks, test print, see print history, reprint."""
    serializer_class = StationSerializer
    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]
    queryset = PrintStation.objects.all()

    @action(detail=True, methods=['post'])
    def pair(self, request, pk=None):
        st = self.get_object()
        if st.kind != 'kiosk':
            return Response({'error': 'Only kiosks are paired. Network printers just need their IP address.'}, status=400)
        st.pairing_code = printing.new_pairing_code()
        st.pairing_expires_at = timezone.now() + timedelta(minutes=10)
        st.save(update_fields=['pairing_code', 'pairing_expires_at', 'updated_at'])
        return Response(StationSerializer(st).data)

    @action(detail=True, methods=['post'])
    def unpair(self, request, pk=None):
        st = self.get_object()
        st.token_hash, st.pairing_code, st.paired_at, st.last_seen_at = '', '', None, None
        st.save(update_fields=['token_hash', 'pairing_code', 'paired_at', 'last_seen_at', 'updated_at'])
        return Response(StationSerializer(st).data)

    @action(detail=True, methods=['post'])
    def test(self, request, pk=None):
        st = self.get_object()
        if st.kind == 'kiosk' and not printing.is_online(st):
            return Response({'error': 'The kiosk is offline. Open the print-station page on it first.'}, status=400)
        return Response(_job_json(printing.queue_test(st, request.user)), status=201)

    @action(detail=False, methods=['get'])
    def jobs(self, request):
        printing.expire_stale_jobs()
        qs = PrintJob.objects.select_related('station', 'order', 'requested_by')
        if request.query_params.get('station'):
            qs = qs.filter(station_id=request.query_params['station'])
        if request.query_params.get('order'):
            qs = qs.filter(order__order_id=request.query_params['order'].lstrip('#'))
        return Response([_job_json(j) for j in qs[:100]])

    @action(detail=False, methods=['post'])
    def reprint(self, request):
        order = _find_order(request.data.get('order'))
        st = PrintStation.objects.filter(pk=request.data.get('station'), is_active=True).first()
        if not order or not st:
            return Response({'error': 'Choose an order and a printer.'}, status=400)
        if not order.is_paid:
            return Response({'error': 'Only paid orders have a bill.'}, status=400)
        if not printing.is_online(st):
            return Response({'error': 'That printer is offline.'}, status=400)
        return Response(_job_json(printing.queue_reprint(order, st, request.user)), status=201)


class PrintBillThrottle(UserRateThrottle):
    scope = 'print_bill'   # own counter (not shared with the general per-user limit)
    rate = '12/min'


class AvailableStationsView(APIView):
    """Printers a student can print on right now."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        out = [{'id': str(s.id), 'name': s.name, 'location': s.location, 'paper_width': s.paper_width}
               for s in PrintStation.objects.filter(is_active=True) if printing.is_online(s)]
        return Response(out)


class PrintBillView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [PrintBillThrottle]

    def post(self, request):
        st = PrintStation.objects.filter(pk=request.data.get('station'), is_active=True).first() \
            if _is_uuid(request.data.get('station')) else None
        if not st or not _is_uuid(request.data.get('order')):
            return Response({'error': 'Choose a printer.'}, status=400)
        try:
            job = printing.queue_bill(request.data['order'], st, request.user)
        except printing.PrintError as exc:
            return Response({'error': str(exc)}, status=400)
        return Response(_job_json(job), status=201)


class PrintJobStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, job_id):
        job = PrintJob.objects.select_related('station', 'order', 'requested_by').filter(pk=job_id).first()
        if not job or (job.requested_by_id != request.user.pk and getattr(request.user, 'role', '') != 'admin'):
            return Response({'error': 'Not found'}, status=404)
        if job.status in printing.ACTIVE and timezone.now() - job.created_at > printing.JOB_TIMEOUT:
            printing.finish_job(job.pk, False, 'The printer did not answer in time.')
            job.refresh_from_db()
        return Response(_job_json(job))


def _is_uuid(v):
    try:
        uuid.UUID(str(v))
        return True
    except ValueError:
        return False


# ----------------------------------------------------------------------------- kiosk agent

class PairThrottle(AnonRateThrottle):
    scope = 'print_pair'
    rate = '10/min'


def _station_from(request):
    token = request.headers.get('X-Station-Token', '')
    if len(token) < 20:
        return None
    return PrintStation.objects.filter(token_hash=printing.hash_token(token), kind='kiosk').first()


def _station_info(st):
    return {'id': str(st.id), 'name': st.name, 'location': st.location, 'paper_width': st.paper_width, 'is_active': st.is_active}


class AgentPairView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PairThrottle]

    def post(self, request):
        code = str(request.data.get('code', '')).strip()
        if not re.fullmatch(r'\d{6}', code):
            return Response({'error': 'Enter the 6-digit code from the back office.'}, status=400)
        with transaction.atomic():
            st = PrintStation.objects.select_for_update().filter(
                kind='kiosk', pairing_code=code, pairing_expires_at__gt=timezone.now()).first()
            if not st:
                return Response({'error': 'Wrong or expired code. Make a new code in the back office.'}, status=400)
            token = printing.new_token()
            st.token_hash, st.pairing_code, st.pairing_expires_at = printing.hash_token(token), '', None
            st.paired_at = st.last_seen_at = timezone.now()
            st.save(update_fields=['token_hash', 'pairing_code', 'pairing_expires_at', 'paired_at', 'last_seen_at', 'updated_at'])
        return Response({'token': token, 'station': _station_info(st)})


class AgentNextView(APIView):
    """The kiosk asks for its next job; waits up to ~15 s (long poll). Also its heartbeat."""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        st = _station_from(request)
        if not st:
            return Response({'error': 'unpaired'}, status=401)
        deadline = time.monotonic() + min(max(int(request.query_params.get('wait', 15) or 0), 0), 15)
        printing.expire_stale_jobs(station=st)
        while True:
            PrintStation.objects.filter(pk=st.pk).update(last_seen_at=timezone.now())
            if st.is_active:
                job = PrintJob.objects.filter(station=st, status='queued').order_by('created_at').first()
                if job and PrintJob.objects.filter(pk=job.pk, status='queued').update(status='sending', sent_at=timezone.now()):
                    return Response({'station': _station_info(st), 'job': {'id': str(job.id), 'kind': job.kind, 'data': job.payload}})
            if time.monotonic() >= deadline:
                return Response({'station': _station_info(st), 'job': None})
            time.sleep(1)
            st.refresh_from_db(fields=['is_active', 'token_hash'])
            if not st.token_hash:
                return Response({'error': 'unpaired'}, status=401)


class AgentResultView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request, job_id):
        st = _station_from(request)
        if not st:
            return Response({'error': 'unpaired'}, status=401)
        job = PrintJob.objects.filter(pk=job_id, station=st).first()
        if not job:
            return Response({'error': 'Not found'}, status=404)
        ok = request.data.get('ok') is True
        return Response({'status': printing.finish_job(job.pk, ok, str(request.data.get('error', ''))[:200])})
