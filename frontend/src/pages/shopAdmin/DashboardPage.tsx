import { Card } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import React, { useEffect, useState } from 'react';
import api from '../../api';
import { useAuth } from '../../context/AuthContext';
import { useAdminShop } from '../../context/AdminShopContext';
import { Package, ShoppingBag, TrendingUp, AlertCircle, Power, Clock, QrCode, ArrowLeft } from 'lucide-react';
import { Line, Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend
} from 'chart.js';
import { toast } from 'sonner';
import { ResponsiveContainer, BarChart as RechartsBarChart, CartesianGrid, XAxis, YAxis, Tooltip as RechartsTooltip, Legend as RechartsLegend, Bar as RechartsBar } from 'recharts';
import { useNavigate } from 'react-router-dom';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend
);

interface Analytics {
  totalProducts: number;
  outOfStock: number;
  orderStats: {
    totalOrders: number;
    totalPaidOrders: number;
    totalVerifiedOrders: number;
    totalExpiredOrders: number;
    totalRevenue: number;
  };
  dailyStats: Array<{
    _id: { date: string };
    totalOrders: number;
    paidOrders: number;
    verifiedOrders: number;
    expiredOrders: number;
    revenue: number;
  }>;
  monthlySales: Array<{
    _id: { month: number; year: number };
    count: number;
    total: number;
  }>;
  topProducts: Array<{
    name: string;
    totalSold: number;
    totalRevenue: number;
  }>;
}

interface shop {
  id: string;
  _id?: string;
  name: string;
  location: string;
  description?: string;
  image?: string;
  shop_admin_id?: string;
  is_active: boolean;
  is_open: boolean;
  final_validity_time: string;
  next_opening_time: string;
  qr_validity_minutes: number;
}

const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { selectedShop } = useAdminShop();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [shop, setshop] = useState<shop | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [final_validity, setfinal_validity] = useState('17:00');
  const [updating, setUpdating] = useState(false);
  const [qrValidityMinutes, setQrValidityMinutes] = useState('20');
  const [updatingQR, setUpdatingQR] = useState(false);
  const [closing, setClosing] = useState(false);

  // Determine the effective shop ID
  const effectiveShopId = user?.role === 'admin' && selectedShop ? selectedShop.id : user?.shop;

  useEffect(() => {
    const fetchData = async () => {
      try {
        if (!effectiveShopId) {
          setError('No shop associated with this account');
          setLoading(false);
          return;
        }

        const shopRes = await api.get(`/api/shops/${effectiveShopId}/`);

        // Fetch analytics from backend endpoint
        const analyticsRes = await api.get(`/api/shops/${effectiveShopId}/analytics/`);
        setAnalytics(analyticsRes.data);
        setshop(shopRes.data);

        // Handle final validity time
        if (shopRes.data.final_validity_time) {
          const d = new Date(shopRes.data.final_validity_time);
          setfinal_validity(
            d.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit' })
          );
        } else {
          setfinal_validity('17:00');
        }

        // Handle QR validity minutes
        if (shopRes.data.qr_validity_minutes) {
          setQrValidityMinutes(shopRes.data.qr_validity_minutes.toString());
        } else {
          setQrValidityMinutes('20');
        }

        setLoading(false);
      } catch (err) {
        console.error('Error fetching shop data:', err);
        setError('Failed to load data');
        setLoading(false);
      }
    };

    fetchData();
  }, [effectiveShopId]);

  const handleToggleshop = async () => {
    if (!effectiveShopId) return;
    try {
      setClosing(true);
              const { data } = await api.post(`/api/shops/${effectiveShopId}/toggle/`);
      setshop(data);
      toast.success(data.is_open ? 'Shop opened' : 'Shop closed');
    } catch (error: any) {
      toast.error(error.response?.data?.message || 'Failed to toggle shop status');
    } finally {
      setClosing(false);
    }
  };

  const updatefinal_validity = async () => {
    try {
      if (!effectiveShopId || !shop) return;
      setUpdating(true);
      // Get current date
      const now = new Date();
      const [hh, mm] = final_validity.split(":");
      // Create a new date for the validity time
      const validityDate = new Date();
      validityDate.setHours(Number(hh), Number(mm), 0, 0);
      // If the time is earlier than current time, set it for tomorrow
      if (validityDate <= now) {
        validityDate.setDate(validityDate.getDate() + 1);
      }
      // Send all required fields
      const { data } = await api.put(`/api/shops/${effectiveShopId}/`, {
        name: shop.name,
        location: shop.location,
        shop_admin_id: user?._id,
        final_validity_time: validityDate.toISOString(),
        next_opening_time: shop.next_opening_time,
        qr_validity_minutes: shop.qr_validity_minutes,
        // The following fields are commented out because they do not exist on the 'shop' type.
        // description: shop.description || "",
        // image: shop.image || "",
        // is_active: shop.is_active !== undefined ? shop.is_active : true,
        // is_open: shop.is_open !== undefined ? shop.is_open : true,
      });
      // Update local state with the new time
      setfinal_validity(
        data.final_validity_time
          ? new Date(data.final_validity_time).toLocaleTimeString("en-US", {
              hour12: false,
              hour: "2-digit",
              minute: "2-digit",
            })
          : "17:00"
      );
      setshop(data);
      toast.success("Final validity time updated successfully");
    } catch (error: any) {
      toast.error(error?.message || "Failed to update final validity time");
    } finally {
      setUpdating(false);
    }
  };

  const updateQRValidity = async () => {
    try {
      if (!effectiveShopId || !shop) return;
      const minutes = parseInt(qrValidityMinutes);
      if (isNaN(minutes) || minutes < 1 || minutes > 60) {
        throw new Error("QR validity must be between 1 and 60 minutes");
      }
      setUpdatingQR(true);
      // Send all required fields
      const { data } = await api.put(`/api/shops/${effectiveShopId}/`, {
        name: shop.name,
        location: shop.location,
        shop_admin_id: user?._id,
        final_validity_time: shop.final_validity_time,
        next_opening_time: shop.next_opening_time,
        qr_validity_minutes: minutes,
        description: shop.description || "",
        image: shop.image || "",
        is_active: shop.is_active !== undefined ? shop.is_active : true,
        is_open: shop.is_open !== undefined ? shop.is_open : true,
      });
      setshop(data);
      setQrValidityMinutes(data.qr_validity_minutes.toString());
      toast.success("QR validity time updated successfully");
    } catch (error: any) {
      toast.error(error?.message || "Failed to update QR validity time");
    } finally {
      setUpdatingQR(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex flex-col items-center gap-3">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
          <p className="text-sm text-muted-foreground">Loading dashboard…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertCircle className="mx-auto text-destructive mb-3" size={40} />
          <p className="text-destructive font-medium">{error}</p>
        </div>
      </div>
    );
  }

  const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  const salesData = {
    labels: analytics?.monthlySales.map(sale => `${monthNames[sale._id.month - 1]} ${sale._id.year}`) || [],
    datasets: [
      {
        label: 'Monthly Sales',
        data: analytics?.monthlySales.map(sale => sale.total) || [],
        borderColor: '#059669',
        backgroundColor: 'rgba(5, 150, 105, 0.08)',
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 4,
        tension: 0.4,
        fill: true
      }
    ]
  };

  const topProductsData = {
    labels: analytics?.topProducts.map(product => product.name) || [],
    datasets: [
      {
        label: 'Units Sold',
        data: analytics?.topProducts.map(product => product.totalSold) || [],
        backgroundColor: 'rgba(59, 130, 246, 0.15)',
        borderColor: '#3b82f6',
        borderWidth: 1,
        borderRadius: 4
      }
    ]
  };

  return (
    <div className="space-y-6 fade-in">
      {/* Header */}
      <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
        <div className="flex items-center gap-2">
          <Button variant="ghost"
            onClick={() => navigate('/')}
            className="h-8 w-8 shrink-0 p-0"
            title="Go to Home"
          >
            <ArrowLeft size={16} />
          </Button>
          <div>
            <h1 className="page-title">Shop Dashboard</h1>
            {shop && (
              <p className="page-subtitle">
                {shop.name} • {shop.location}
              </p>
            )}
          </div>
        </div>

        {/* Controls */}
        <div className="flex flex-col sm:flex-row gap-3 w-full lg:w-auto">
          {/* Final Validity Time Control */}
          <Card className="min-w-0 p-3.5 flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--amber shrink-0 w-8 h-8">
              <Clock size={14} />
            </div>
            <div className="flex-1 min-w-0">
              <label className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider block mb-1">
                Validity Time
              </label>
              <div className="flex items-center gap-2">
                <Input
                  type="time"
                  value={final_validity}
                  onChange={(e) => setfinal_validity(e.target.value)}
                  className="h-8 text-sm px-2 min-w-[90px]"
                />
                <Button variant="default"
                  onClick={updatefinal_validity}
                  disabled={updating}
                  size="sm"
                  className="h-8 text-xs px-3"
                >
                  {updating ? '…' : 'Save'}
                </Button>
              </div>
            </div>
          </Card>

          {/* QR Validity Control */}
          <Card className="min-w-0 p-3.5 flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--violet shrink-0 w-8 h-8">
              <QrCode size={14} />
            </div>
            <div className="flex-1 min-w-0">
              <label className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider block mb-1">
                QR Validity (min)
              </label>
              <div className="flex items-center gap-2">
                <Input
                  type="number"
                  value={qrValidityMinutes}
                  onChange={(e) => setQrValidityMinutes(e.target.value)}
                  min="1"
                  max="60"
                  className="h-8 text-sm px-2 w-16"
                />
                <Button variant="default"
                  onClick={updateQRValidity}
                  disabled={updatingQR}
                  size="sm"
                  className="h-8 text-xs px-3"
                >
                  {updatingQR ? '…' : 'Save'}
                </Button>
              </div>
            </div>
          </Card>

          {/* Shop Toggle */}
          <Button variant="default"
            onClick={handleToggleshop}
            disabled={closing}
            className={`flex items-center gap-2 px-5 h-auto py-3 rounded-xl font-medium transition-all duration-200 text-sm ${
              shop?.is_open
                ? 'bg-red-600 text-white hover:bg-red-700'
                : 'bg-emerald-600 text-white hover:bg-emerald-700'
            }`}
          >
            <Power size={16} />
            <span>
              {closing ? (shop?.is_open ? 'Closing…' : 'Opening…') : (shop?.is_open ? 'Close Shop' : 'Open Shop')}
            </span>
          </Button>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--blue">
              <Package size={18} />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Products</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{analytics?.totalProducts || 0}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--amber">
              <ShoppingBag size={18} />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Total Orders</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{analytics?.orderStats.totalOrders || 0}</p>
              <p className="text-[10px] text-muted-foreground mt-0.5">
                {analytics?.orderStats.totalPaidOrders || 0} Paid • {analytics?.orderStats.totalVerifiedOrders || 0} Verified
              </p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--emerald">
              <TrendingUp size={18} />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Revenue</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">₹{analytics?.orderStats.totalRevenue || 0}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--rose">
              <AlertCircle size={18} />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Expired</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{analytics?.orderStats.totalExpiredOrders || 0}</p>
              <p className="text-[10px] text-muted-foreground mt-0.5">
                {analytics?.outOfStock || 0} Out of Stock
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="min-w-0 p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">Monthly Sales</h2>
          <div className="h-[280px]">
            <Line data={salesData} options={{
              maintainAspectRatio: false,
              plugins: { legend: { labels: { usePointStyle: true, pointStyle: 'circle', font: { size: 11 } } } },
              scales: {
                x: { grid: { display: false }, ticks: { font: { size: 10 } } },
                y: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.04)' }, ticks: { font: { size: 10 } } }
              }
            }} />
          </div>
        </Card>

        <Card className="min-w-0 p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">Top Products</h2>
          <div className="h-[280px]">
            <Bar
              data={topProductsData}
              options={{
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                  x: { grid: { display: false }, ticks: { font: { size: 10 } } },
                  y: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.04)' }, ticks: { font: { size: 10 } } }
                }
              }}
            />
          </div>
        </Card>
      </div>

      {/* Daily Order Stats */}
      <Card className="min-w-0 overflow-hidden">
        <div className="px-5 py-4 border-b border-border">
          <h3 className="text-sm font-semibold text-foreground">Daily Order Statistics</h3>
        </div>
        <div className="p-5">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <RechartsBarChart data={analytics?.dailyStats || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.06)" />
                <XAxis
                  dataKey="_id.date"
                  tickFormatter={(date: string) => new Date(date).toLocaleDateString('en-IN', { weekday: 'short' })}
                  tick={{ fontSize: 10 }}
                />
                <YAxis tick={{ fontSize: 10 }} />
                <RechartsTooltip />
                <RechartsLegend wrapperStyle={{ fontSize: 11 }} />
                <RechartsBar dataKey="totalOrders" name="Total Orders" fill="#3b82f6" radius={[3, 3, 0, 0]} />
                <RechartsBar dataKey="paidOrders" name="Paid Orders" fill="#059669" radius={[3, 3, 0, 0]} />
                <RechartsBar dataKey="verifiedOrders" name="Verified Orders" fill="#7c3aed" radius={[3, 3, 0, 0]} />
                <RechartsBar dataKey="expiredOrders" name="Expired Orders" fill="#dc2626" radius={[3, 3, 0, 0]} />
              </RechartsBarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </Card>

      {/* Monthly Revenue & Top Selling */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="min-w-0 overflow-hidden">
          <div className="px-5 py-4 border-b border-border">
            <h3 className="text-sm font-semibold text-foreground">Monthly Revenue</h3>
          </div>
          <div className="p-5">
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <RechartsBarChart data={analytics?.monthlySales || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.06)" />
                  <XAxis
                    dataKey="_id.month"
                    tickFormatter={(month: number) => new Date(2024, month - 1).toLocaleString('default', { month: 'short' })}
                    tick={{ fontSize: 10 }}
                  />
                  <YAxis tick={{ fontSize: 10 }} />
                  <RechartsTooltip />
                  <RechartsLegend wrapperStyle={{ fontSize: 11 }} />
                  <RechartsBar dataKey="total" name="Revenue" fill="#7c3aed" radius={[3, 3, 0, 0]} />
                </RechartsBarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Card>

        <Card className="min-w-0 overflow-hidden">
          <div className="px-5 py-4 border-b border-border">
            <h3 className="text-sm font-semibold text-foreground">Top Selling Products</h3>
          </div>
          <div className="p-5">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border">
                    <th className="text-left py-2.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Product</th>
                    <th className="text-right py-2.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Units Sold</th>
                    <th className="text-right py-2.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics?.topProducts.map((product, index) => (
                    <tr key={index} className="border-b border-border last:border-b-0">
                      <td className="py-2.5 text-sm font-medium text-foreground">{product.name}</td>
                      <td className="text-right py-2.5 text-sm tabular-nums text-muted-foreground">{product.totalSold}</td>
                      <td className="text-right py-2.5 text-sm tabular-nums font-medium text-foreground">₹{product.totalRevenue}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
};

export default DashboardPage;
