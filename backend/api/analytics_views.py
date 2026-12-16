"""Student analytics for the back office.

Built from what the app really records: student activity logs (StudentLog) and orders.
Platform admins see every shop (or one shop with ?shop=<id>); a shop admin only ever
sees their own shop. An empty period returns zeros and empty lists, never a 404.
"""
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db.models import Count, Q, Sum
from django.db.models.functions import ExtractHour
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Order, Shop, StudentLog

IST = ZoneInfo('Asia/Kolkata')
MAX_DAYS = 366

ACTION_LABELS = dict(StudentLog.ACTION_CHOICES)
FUNNEL = [
    ('view_shops', 'Browsed shops'),
    ('view_products', 'Viewed products'),
    ('add_to_cart', 'Added to cart'),
    ('ordered', 'Placed a paid order'),
]


def _bad(message):
    return Response({'error': message}, status=status.HTTP_400_BAD_REQUEST)


def _parse_day(value, name):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        raise ValueError(f'{name} must be a date like 2026-12-16.')


class StudentAnalyticsOverviewView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        role = getattr(user, 'role', None)
        if role not in ('admin', 'shopAdmin'):
            return Response({'error': 'Only admins and shop admins can see student analytics.'},
                            status=status.HTTP_403_FORBIDDEN)

        # ---- filters -------------------------------------------------------
        today = datetime.now(IST).date()
        try:
            end_day = _parse_day(request.query_params['endDate'], 'End date') \
                if request.query_params.get('endDate') else today
            start_day = _parse_day(request.query_params['startDate'], 'Start date') \
                if request.query_params.get('startDate') else end_day - timedelta(days=29)
        except ValueError as exc:
            return _bad(str(exc))
        if start_day > end_day:
            return _bad('Start date must be on or before the end date.')
        if (end_day - start_day).days >= MAX_DAYS:
            return _bad('Please choose a period of one year or less.')
        start = datetime.combine(start_day, time.min, tzinfo=IST)
        end = datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=IST)

        shop = None
        shop_param = request.query_params.get('shop') or request.query_params.get('shop_id')
        if role == 'shopAdmin':
            shop = user.shop
            if shop is None:
                return Response({'error': 'Your account is not linked to a shop.'},
                                status=status.HTTP_403_FORBIDDEN)
        elif shop_param:
            shop = Shop.objects.filter(pk=shop_param).first() if _is_uuid(shop_param) else None
            if shop is None:
                return _bad('That shop does not exist.')

        action = (request.query_params.get('action') or '').strip()
        if action and action not in ACTION_LABELS:
            return _bad('Unknown activity type.')
        student_q = (request.query_params.get('student') or '').strip()[:80]

        # ---- base querysets -------------------------------------------------
        logs = StudentLog.objects.filter(created_at__gte=start, created_at__lt=end,
                                         user__role__in=('student', 'staff'))
        orders = Order.objects.filter(created_at__gte=start, created_at__lt=end, is_paid=True)
        if shop is not None:
            logs = logs.filter(shop=shop)
            orders = orders.filter(shop=shop)
        if student_q:
            who = Q(user__name__icontains=student_q) | Q(user__roll_no__icontains=student_q) | \
                Q(user__email__icontains=student_q)
            logs = logs.filter(who)
            orders = orders.filter(who)
        activity_logs = logs.filter(action=action) if action else logs

        # ---- summary --------------------------------------------------------
        by_action = dict(logs.values_list('action').annotate(n=Count('id')))
        order_agg = orders.aggregate(n=Count('id'), revenue=Sum('total_price'),
                                     buyers=Count('user', distinct=True))
        active_students = set(activity_logs.values_list('user', flat=True).distinct())
        if not action:
            active_students |= set(orders.values_list('user', flat=True).distinct())
        revenue = order_agg['revenue'] or Decimal('0')

        summary = {
            'active_students': len(active_students),
            'activities': activity_logs.count(),
            'product_views': by_action.get('view_products', 0),
            'cart_adds': by_action.get('add_to_cart', 0),
            'paid_orders': order_agg['n'],
            'buyers': order_agg['buyers'],
            'revenue': float(revenue),
            'avg_order_value': float(revenue / order_agg['n']) if order_agg['n'] else 0.0,
        }

        # ---- funnel (unique students reaching each step) ---------------------
        funnel = []
        for key, label in FUNNEL:
            if key == 'ordered':
                count = order_agg['buyers']
            else:
                count = logs.filter(action=key).values('user').distinct().count()
            funnel.append({'step': key, 'label': label, 'students': count})

        # ---- activity types -------------------------------------------------
        activity_types = sorted(
            ({'action': a, 'label': ACTION_LABELS.get(a, a), 'count': n} for a, n in by_action.items()),
            key=lambda r: -r['count'])

        # ---- hourly pattern (IST) -------------------------------------------
        hourly = [{'hour': h, 'activities': 0, 'orders': 0} for h in range(24)]
        for row in activity_logs.annotate(h=ExtractHour('created_at', tzinfo=IST)).values('h').annotate(n=Count('id')):
            hourly[row['h']]['activities'] = row['n']
        for row in orders.annotate(h=ExtractHour('created_at', tzinfo=IST)).values('h').annotate(n=Count('id')):
            hourly[row['h']]['orders'] = row['n']

        # ---- daily trend ----------------------------------------------------
        days = (end_day - start_day).days + 1
        daily_map = {start_day + timedelta(days=i): {'activities': 0, 'orders': 0, 'revenue': 0.0}
                     for i in range(days)}
        for created in activity_logs.values_list('created_at', flat=True).iterator():
            d = created.astimezone(IST).date()
            if d in daily_map:
                daily_map[d]['activities'] += 1
        for created, total in orders.values_list('created_at', 'total_price').iterator():
            d = created.astimezone(IST).date()
            if d in daily_map:
                daily_map[d]['orders'] += 1
                daily_map[d]['revenue'] += float(total or 0)
        daily = [{'date': d.isoformat(), **v} for d, v in sorted(daily_map.items())]

        # ---- top products ---------------------------------------------------
        products = defaultdict(lambda: {'name': '', 'shop': '', 'views': 0, 'cart_adds': 0, 'ordered_qty': 0})
        for pid, pname, sname, act, n in (logs.filter(product__isnull=False,
                                                       action__in=('view_products', 'add_to_cart'))
                                          .values_list('product', 'product__name', 'product__shop__name', 'action')
                                          .annotate(n=Count('id'))):
            p = products[str(pid)]
            p['name'], p['shop'] = pname, sname or ''
            p['views' if act == 'view_products' else 'cart_adds'] += n
        for items, sname in orders.values_list('order_items', 'shop__name').iterator():
            for item in items or []:
                if not isinstance(item, dict):
                    continue
                pid = str(item.get('product_id') or item.get('product') or '')
                if not pid:
                    continue
                p = products[pid]
                p['name'] = p['name'] or item.get('name') or 'Item'
                p['shop'] = p['shop'] or sname or ''
                try:
                    p['ordered_qty'] += int(item.get('quantity') or 0)
                except (TypeError, ValueError):
                    pass
        top_products = sorted(({'id': k, **v} for k, v in products.items()),
                              key=lambda r: (-r['ordered_qty'], -r['cart_adds'], -r['views']))[:10]

        # ---- students -------------------------------------------------------
        students = {}
        for uid, name, roll, n in (activity_logs.values_list('user', 'user__name', 'user__roll_no')
                                   .annotate(n=Count('id'))):
            students[uid] = {'id': str(uid), 'name': name, 'roll_no': roll or '', 'activities': n,
                             'orders': 0, 'spent': 0.0}
        spend = orders.values_list('user', 'user__name', 'user__roll_no').annotate(
            n=Count('id'), s=Sum('total_price'))
        for uid, name, roll, n, s in spend:
            row = students.setdefault(uid, {'id': str(uid), 'name': name, 'roll_no': roll or '',
                                            'activities': 0, 'orders': 0, 'spent': 0.0})
            row['orders'], row['spent'] = n, float(s or 0)
        top_students = sorted(students.values(), key=lambda r: (-r['spent'], -r['orders'], -r['activities']))[:20]

        # ---- customer segments (by paid orders in the period) ----------------
        segments = [
            {'segment': 'One-time', 'rule': '1 order', 'students': 0, 'spent': 0.0, 'orders': 0},
            {'segment': 'Regular', 'rule': '2–5 orders', 'students': 0, 'spent': 0.0, 'orders': 0},
            {'segment': 'Frequent', 'rule': '6+ orders', 'students': 0, 'spent': 0.0, 'orders': 0},
        ]
        for _, _, _, n, s in spend:
            seg = segments[0] if n == 1 else segments[1] if n <= 5 else segments[2]
            seg['students'] += 1
            seg['orders'] += n
            seg['spent'] += float(s or 0)
        for seg in segments:
            seg['avg_spent'] = round(seg['spent'] / seg['students'], 2) if seg['students'] else 0.0
            seg['avg_orders'] = round(seg['orders'] / seg['students'], 1) if seg['students'] else 0.0

        has_data = bool(summary['activities'] or summary['paid_orders'])
        return Response({
            'range': {'start': start_day.isoformat(), 'end': end_day.isoformat()},
            'shop': {'id': str(shop.id), 'name': shop.name} if shop else None,
            'has_data': has_data,
            'summary': summary,
            'funnel': funnel,
            'activity_types': activity_types,
            'hourly': hourly,
            'daily': daily,
            'top_products': top_products,
            'top_students': top_students,
            'segments': segments,
        })


def _is_uuid(value):
    import uuid
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False
