import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Download, Eye, IndianRupee, RefreshCw, Search, ShoppingBag, Users, WifiOff } from 'lucide-react';
import { Bar, Line } from 'react-chartjs-2';
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, BarElement, Tooltip, Legend, Filler,
} from 'chart.js';
import { toast } from 'sonner';
import api, { apiErrorMessage } from '../../api';
import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, Tooltip, Legend, Filler);

interface Analytics {
  range: { start: string; end: string };
  shop: { id: string; name: string } | null;
  has_data: boolean;
  summary: {
    active_students: number; activities: number; product_views: number; cart_adds: number;
    paid_orders: number; buyers: number; revenue: number; avg_order_value: number;
  };
  funnel: { step: string; label: string; students: number }[];
  activity_types: { action: string; label: string; count: number }[];
  hourly: { hour: number; activities: number; orders: number }[];
  daily: { date: string; activities: number; orders: number; revenue: number }[];
  top_products: { id: string; name: string; shop: string; views: number; cart_adds: number; ordered_qty: number }[];
  top_students: { id: string; name: string; roll_no: string; activities: number; orders: number; spent: number }[];
  segments: { segment: string; rule: string; students: number; avg_spent: number; avg_orders: number }[];
}

const ACTIVITY_OPTIONS = [
  ['', 'All activities'], ['login', 'Login'], ['view_shops', 'Browsed shops'], ['view_products', 'Viewed products'],
  ['add_to_cart', 'Added to cart'], ['remove_from_cart', 'Removed from cart'], ['view_profile', 'Viewed profile'],
];

const istToday = () => new Date(Date.now() + 330 * 60000).toISOString().slice(0, 10);
const daysAgo = (n: number) => new Date(Date.now() + 330 * 60000 - n * 86400000).toISOString().slice(0, 10);
const rupees = (n: number) => `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const hourLabel = (h: number) => `${h % 12 || 12}${h < 12 ? ' AM' : ' PM'}`;

type LoadState = { kind: 'loading' } | { kind: 'ready'; data: Analytics } | { kind: 'error'; message: string; offline: boolean };

const StudentAnalyticsPage: React.FC = () => {
  const [shops, setShops] = useState<{ id: string; name: string }[]>([]);
  const [shop, setShop] = useState('');
  const [startDate, setStartDate] = useState(daysAgo(29));
  const [endDate, setEndDate] = useState(istToday());
  const [activity, setActivity] = useState('');
  const [studentInput, setStudentInput] = useState('');
  const [student, setStudent] = useState('');
  const [state, setState] = useState<LoadState>({ kind: 'loading' });
  const [tab, setTab] = useState<'overview' | 'products' | 'students'>('overview');

  useEffect(() => {
    api.get('/api/shops/?page_size=200')
      .then(({ data }) => setShops((Array.isArray(data) ? data : data.results || []).map((s: any) => ({ id: s.id, name: s.name }))))
      .catch(() => { /* shop filter is optional; the page still works for all shops */ });
  }, []);

  // Wait a moment after typing before searching.
  useEffect(() => {
    const t = setTimeout(() => setStudent(studentInput.trim()), 400);
    return () => clearTimeout(t);
  }, [studentInput]);

  const dateError = startDate && endDate && startDate > endDate ? 'Start date must be on or before the end date.' : '';

  const load = useCallback(async (silent = false) => {
    if (dateError) return;
    if (!silent) setState({ kind: 'loading' });
    const params = new URLSearchParams({ startDate, endDate });
    if (shop) params.set('shop', shop);
    if (activity) params.set('action', activity);
    if (student) params.set('student', student);
    try {
      const { data } = await api.get(`/api/student-analytics/overview/?${params}`);
      setState({ kind: 'ready', data });
      if (silent) toast.success('Analytics refreshed');
    } catch (error: any) {
      setState({ kind: 'error', message: apiErrorMessage(error, "Couldn't load student analytics."), offline: !error?.response });
    }
  }, [startDate, endDate, shop, activity, student, dateError]);

  useEffect(() => { load(); }, [load]);

  const exportCsv = () => {
    if (state.kind !== 'ready') return;
    const d = state.data;
    const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const rows: unknown[][] = [
      ['REC Food - Student analytics'], ['Period', `${d.range.start} to ${d.range.end}`], ['Shop', d.shop?.name || 'All shops'], [],
      ['Summary'], ['Active students', d.summary.active_students], ['Activities', d.summary.activities],
      ['Paid orders', d.summary.paid_orders], ['Revenue', d.summary.revenue], ['Average order', d.summary.avg_order_value.toFixed(2)], [],
      ['Funnel', 'Students'], ...d.funnel.map((f) => [f.label, f.students]), [],
      ['Product', 'Shop', 'Views', 'Added to cart', 'Quantity ordered'],
      ...d.top_products.map((p) => [p.name, p.shop, p.views, p.cart_adds, p.ordered_qty]), [],
      ['Student', 'Roll no', 'Activities', 'Orders', 'Spent'],
      ...d.top_students.map((s) => [s.name, s.roll_no, s.activities, s.orders, s.spent]),
    ];
    const blob = new Blob([rows.map((r) => r.map(esc).join(',')).join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `student-analytics-${d.range.start}-to-${d.range.end}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const data = state.kind === 'ready' ? state.data : null;

  const dailyChart = useMemo(() => data && ({
    labels: data.daily.map((d) => new Date(d.date + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })),
    datasets: [
      { label: 'Activities', data: data.daily.map((d) => d.activities), borderColor: '#7c3aed', backgroundColor: 'rgba(124,58,237,0.08)', fill: true, tension: 0.3, yAxisID: 'y' },
      { label: 'Paid orders', data: data.daily.map((d) => d.orders), borderColor: '#059669', backgroundColor: 'transparent', tension: 0.3, yAxisID: 'y' },
    ],
  }), [data]);

  const hourlyChart = useMemo(() => data && ({
    labels: data.hourly.map((h) => hourLabel(h.hour)),
    datasets: [
      { label: 'Activities', data: data.hourly.map((h) => h.activities), backgroundColor: 'rgba(124,58,237,0.75)', borderRadius: 4 },
      { label: 'Paid orders', data: data.hourly.map((h) => h.orders), backgroundColor: 'rgba(5,150,105,0.75)', borderRadius: 4 },
    ],
  }), [data]);

  const chartOptions = { maintainAspectRatio: false, plugins: { legend: { position: 'bottom' as const } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } };
  const funnelTop = data ? Math.max(1, ...data.funnel.map((f) => f.students)) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl leading-tight tracking-tight font-semibold">Student analytics</h1>
          <p className="text-sm text-muted-foreground">How students browse, add to cart and order. Times are in IST.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => load(true)} disabled={state.kind === 'loading' || !!dateError} className="gap-2">
            <RefreshCw size={16} className={state.kind === 'loading' ? 'animate-spin' : ''} /> Refresh
          </Button>
          <Button onClick={exportCsv} disabled={!data?.has_data} className="gap-2">
            <Download size={16} /> Export CSV
          </Button>
        </div>
      </div>

      <Card className="min-w-0 p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <Field label="Shop">
            <select value={shop} onChange={(e) => setShop(e.target.value)} className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="">All shops</option>
              {shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <Field label="Activity">
            <select value={activity} onChange={(e) => setActivity(e.target.value)} className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              {ACTIVITY_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="From">
            <Input type="date" value={startDate} max={endDate || undefined} onChange={(e) => setStartDate(e.target.value)} />
          </Field>
          <Field label="To">
            <Input type="date" value={endDate} min={startDate || undefined} max={istToday()} onChange={(e) => setEndDate(e.target.value)} />
          </Field>
          <Field label="Student">
            <div className="relative">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <Input value={studentInput} onChange={(e) => setStudentInput(e.target.value)} placeholder="Name, roll no or email" className="pl-9" maxLength={80} />
            </div>
          </Field>
        </div>
        {dateError && <p className="mt-3 text-sm text-red-600">{dateError}</p>}
      </Card>

      {state.kind === 'loading' && (
        <div className="flex h-64 items-center justify-center">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-muted border-t-primary" aria-label="Loading" />
        </div>
      )}

      {state.kind === 'error' && (
        <Card className="p-10 text-center">
          {state.offline ? <WifiOff className="mx-auto mb-3 text-amber-500" size={40} /> : <AlertTriangle className="mx-auto mb-3 text-red-500" size={40} />}
          <h2 className="text-base font-semibold mb-1">{state.offline ? 'No connection' : "Couldn't load analytics"}</h2>
          <p className="text-sm text-muted-foreground mb-4">{state.message}</p>
          <Button variant="outline" onClick={() => load()} className="gap-2"><RefreshCw size={16} /> Try again</Button>
        </Card>
      )}

      {data && !data.has_data && (
        <Card className="p-10 text-center">
          <Users className="mx-auto mb-3 text-muted-foreground" size={40} />
          <h2 className="text-base font-semibold mb-1">No student activity in this period</h2>
          <p className="text-sm text-muted-foreground">
            Nothing was recorded between {data.range.start} and {data.range.end}
            {data.shop ? ` at ${data.shop.name}` : ''}{student ? ` for "${student}"` : ''}. Try a longer date range or clear the filters.
          </p>
        </Card>
      )}

      {data && data.has_data && (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Stat icon={Users} label="Active students" value={data.summary.active_students.toLocaleString('en-IN')} />
            <Stat icon={Eye} label="Product views" value={data.summary.product_views.toLocaleString('en-IN')} sub={`${data.summary.cart_adds} added to cart`} />
            <Stat icon={ShoppingBag} label="Paid orders" value={data.summary.paid_orders.toLocaleString('en-IN')} sub={`${data.summary.buyers} students ordered`} />
            <Stat icon={IndianRupee} label="Revenue" value={rupees(data.summary.revenue)} sub={`Avg order ${rupees(data.summary.avg_order_value)}`} />
          </div>

          <div className="border-b border-border flex gap-6 text-sm">
            {([['overview', 'Overview'], ['products', 'Products'], ['students', 'Students']] as const).map(([id, label]) => (
              <button key={id} onClick={() => setTab(id)}
                className={`-mb-px border-b-2 pb-2 font-medium ${tab === id ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground'}`}>
                {label}
              </button>
            ))}
          </div>

          {tab === 'overview' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card className="min-w-0 p-6">
                  <h3 className="text-sm font-semibold mb-4">From browsing to ordering</h3>
                  <div className="space-y-3">
                    {data.funnel.map((f, i) => {
                      const prev = i > 0 ? data.funnel[i - 1].students : 0;
                      return (
                        <div key={f.step}>
                          <div className="flex justify-between text-sm mb-1">
                            <span>{f.label}</span>
                            <span className="tabular-nums font-medium">
                              {f.students} students{i > 0 && prev > 0 && f.students <= prev ? <span className="text-muted-foreground font-normal"> · {Math.round((f.students / prev) * 100)}%</span> : null}
                            </span>
                          </div>
                          <div className="h-2.5 rounded-full bg-muted overflow-hidden">
                            <div className="h-full rounded-full bg-primary" style={{ width: `${(f.students / funnelTop) * 100}%` }} />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <p className="mt-4 text-xs text-muted-foreground">Each step counts different students. The % is compared with the step above.</p>
                </Card>
                <Card className="min-w-0 p-6">
                  <h3 className="text-sm font-semibold mb-4">Busy hours</h3>
                  <div className="h-[260px]">{hourlyChart && <Bar data={hourlyChart} options={chartOptions} />}</div>
                </Card>
              </div>
              <Card className="min-w-0 p-6">
                <h3 className="text-sm font-semibold mb-4">Day by day</h3>
                <div className="h-[260px]">{dailyChart && <Line data={dailyChart} options={chartOptions} />}</div>
              </Card>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card className="min-w-0 p-6">
                  <h3 className="text-sm font-semibold mb-4">What students did</h3>
                  {data.activity_types.length === 0 ? <Empty text="No activity recorded." /> : (
                    <ul className="divide-y divide-border text-sm">
                      {data.activity_types.map((a) => (
                        <li key={a.action} className="flex justify-between py-2"><span>{a.label}</span><span className="tabular-nums font-medium">{a.count}</span></li>
                      ))}
                    </ul>
                  )}
                </Card>
                <Card className="min-w-0 p-6">
                  <h3 className="text-sm font-semibold mb-4">Customer groups</h3>
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-muted-foreground"><th className="pb-2 font-medium">Group</th><th className="pb-2 font-medium">Students</th><th className="pb-2 font-medium">Avg spent</th><th className="pb-2 font-medium">Avg orders</th></tr></thead>
                    <tbody className="divide-y divide-border">
                      {data.segments.map((s) => (
                        <tr key={s.segment}>
                          <td className="py-2"><div className="font-medium">{s.segment}</div><div className="text-xs text-muted-foreground">{s.rule}</div></td>
                          <td className="py-2 tabular-nums">{s.students}</td>
                          <td className="py-2 tabular-nums">{rupees(s.avg_spent)}</td>
                          <td className="py-2 tabular-nums">{s.avg_orders}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Card>
              </div>
            </div>
          )}

          {tab === 'products' && (
            <Card className="min-w-0 p-6">
              <h3 className="text-sm font-semibold mb-4">Top products</h3>
              {data.top_products.length === 0 ? <Empty text="No product activity in this period." /> : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-muted-foreground"><th className="pb-2 font-medium">Product</th><th className="pb-2 font-medium">Shop</th><th className="pb-2 font-medium text-right">Views</th><th className="pb-2 font-medium text-right">Added to cart</th><th className="pb-2 font-medium text-right">Qty ordered</th></tr></thead>
                    <tbody className="divide-y divide-border">
                      {data.top_products.map((p) => (
                        <tr key={p.id}>
                          <td className="py-2 font-medium">{p.name || 'Removed product'}</td>
                          <td className="py-2 text-muted-foreground">{p.shop}</td>
                          <td className="py-2 text-right tabular-nums">{p.views}</td>
                          <td className="py-2 text-right tabular-nums">{p.cart_adds}</td>
                          <td className="py-2 text-right tabular-nums">{p.ordered_qty}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}

          {tab === 'students' && (
            <Card className="min-w-0 p-6">
              <h3 className="text-sm font-semibold mb-4">Most active students</h3>
              {data.top_students.length === 0 ? <Empty text="No students in this period." /> : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-muted-foreground"><th className="pb-2 font-medium">Student</th><th className="pb-2 font-medium">Roll no</th><th className="pb-2 font-medium text-right">Activities</th><th className="pb-2 font-medium text-right">Orders</th><th className="pb-2 font-medium text-right">Spent</th></tr></thead>
                    <tbody className="divide-y divide-border">
                      {data.top_students.map((s) => (
                        <tr key={s.id}>
                          <td className="py-2 font-medium">{s.name}</td>
                          <td className="py-2 text-muted-foreground">{s.roll_no || '—'}</td>
                          <td className="py-2 text-right tabular-nums">{s.activities}</td>
                          <td className="py-2 text-right tabular-nums">{s.orders}</td>
                          <td className="py-2 text-right tabular-nums">{rupees(s.spent)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
};

const Field: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <label className="block">
    <span className="block text-xs font-medium text-muted-foreground mb-1">{label}</span>
    {children}
  </label>
);

const Stat: React.FC<{ icon: React.ElementType; label: string; value: string; sub?: string }> = ({ icon: Icon, label, value, sub }) => (
  <Card className="min-w-0 p-4">
    <div className="flex items-center gap-2 text-muted-foreground text-xs font-medium"><Icon size={15} /> {label}</div>
    <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
    {sub && <div className="text-xs text-muted-foreground mt-0.5">{sub}</div>}
  </Card>
);

const Empty: React.FC<{ text: string }> = ({ text }) => (
  <p className="py-6 text-center text-sm text-muted-foreground">{text}</p>
);

export default StudentAnalyticsPage;
