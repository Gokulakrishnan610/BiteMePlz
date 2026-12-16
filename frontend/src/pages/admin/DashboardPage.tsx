import { Button } from '../../components/ui/button';
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api, { apiErrorMessage } from '../../api';
import { Users, Store, RefreshCw, DollarSign, ShoppingBag, ArrowLeft, TrendingUp, Activity } from 'lucide-react';
import { Line, Doughnut } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend
} from 'chart.js';
import { toast } from 'sonner';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend
);

interface DashboardStats {
  totalUsers: number;
  totalshops: number;
  totalOrders: number;
  totalRevenue: number;
  totalTransactions: number;
  successfulTransactions: number;
  failedTransactions: number;
  averageOrderValue: number;
  recentOrders: Array<{
    _id: string;
    totalPrice: number;
    createdAt: string;
    shop: { name: string };
    user: { name: string };
  }>;
  shopPerformance: Array<{
    shopName: string;
    revenue: number;
    orders: number;
    avgOrderValue: number;
  }>;
  dailyStats: Array<{
    date: string;
    orders: number;
    revenue: number;
    transactions: number;
  }>;
  transactionTypes: Array<{
    type: string;
    count: number;
    amount: number;
    percentage: number;
  }>;
}

interface DashboardPageProps {
  setMaintenanceMode?: (mode: boolean) => void;
}

const DashboardPage: React.FC<DashboardPageProps> = ({ setMaintenanceMode }) => {
  const navigate = useNavigate();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    fetchDashboardData();
    
    // Set up real-time updates (every 10 seconds)
    const interval = setInterval(fetchDashboardData, 10000);
    
    return () => clearInterval(interval);
  }, []);

  const fetchDashboardData = async (showRefreshing = false) => {
    try {
      if (showRefreshing) setRefreshing(true);
      
      // Fetch all required data in parallel
      const [usersRes, shopsRes, ordersRes, transactionsRes] = await Promise.all([
        api.get('/api/users'),
        api.get('/api/shops'),
        fetchAllOrders(),
        fetchAllTransactions()
      ]);

      // Handle paginated responses
      const users = usersRes.data.results || usersRes.data;
      const shops = shopsRes.data.results || shopsRes.data;
      const allOrders = ordersRes;
      const allTransactions = transactionsRes;

      // Calculate dashboard statistics
      const totalUsers = users.length;
      const totalshops = shops.length;
      const totalOrders = allOrders.length;
      const totalRevenue = allOrders
        .filter((order: any) => Boolean(order.is_paid))
        .reduce((sum: number, order: any) => sum + (order.totalPrice || 0), 0);
      const totalTransactions = allTransactions.length;
      const successfulTransactions = allTransactions.filter((t: any) => t.status === 'successful').length;
      const failedTransactions = allTransactions.filter((t: any) => t.status === 'failed').length;
      const averageOrderValue = totalOrders > 0 ? totalRevenue / totalOrders : 0;

      // Get recent orders (last 10)
      const recentOrders = allOrders
        .sort((a: any, b: any) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())
        .slice(0, 10);

      // Calculate shop performance
      const shopPerformance = shops.map((shop: any) => {
        const shopOrders = allOrders.filter((order: any) => {
          const oid = order.shop?.id || order.shop?._id || order.shop_id;
          return oid === shop.id || oid === shop._id;
        });
        const shopRevenue = shopOrders
          .filter((o: any) => Boolean(o.is_paid))
          .reduce((sum: number, order: any) => sum + (Number(order.totalPrice ?? 0)), 0);
        const shopOrderCount = shopOrders.length;
        const avgOrderValue = shopOrderCount > 0 ? shopRevenue / shopOrderCount : 0;

        return {
          shopName: shop.name,
          revenue: shopRevenue,
          orders: shopOrderCount,
          avgOrderValue
        };
      });

      // Calculate daily stats for the last 30 days
      const dailyStats = [];
      const today = new Date();
      for (let i = 29; i >= 0; i--) {
        const date = new Date(today);
        date.setDate(date.getDate() - i);
        const dateStr = date.toISOString().split('T')[0];
        
        const dayOrders = allOrders.filter((order: any) => order.createdAt?.startsWith(dateStr));
        const dayRevenue = dayOrders
          .filter((o: any) => Boolean(o.is_paid))
          .reduce((sum: number, order: any) => sum + (order.totalPrice || 0), 0);
        const dayTransactions = allTransactions.filter((t: any) => 
          t.createdAt?.startsWith(dateStr)
        );

        dailyStats.push({
          date: dateStr,
          orders: dayOrders.length,
          revenue: dayRevenue,
          transactions: dayTransactions.length
        });
      }

      // Calculate transaction types
      const transactionTypes: Array<{
        type: string;
        count: number;
        amount: number;
        percentage: number;
      }> = [];
      const typeMap = new Map<string, { count: number; amount: number }>();
      
      allTransactions.forEach((transaction: any) => {
        const type = transaction.type || 'unknown';
        if (!typeMap.has(type)) {
          typeMap.set(type, { count: 0, amount: 0 });
        }
        const typeData = typeMap.get(type)!;
        typeData.count++;
        typeData.amount += transaction.amount || 0;
      });

      typeMap.forEach((value, key) => {
        transactionTypes.push({
          type: key,
          count: value.count,
          amount: value.amount,
          percentage: (value.count / totalTransactions) * 100
        });
      });

      setStats({
        totalUsers,
        totalshops,
        totalOrders,
        totalRevenue,
        totalTransactions,
        successfulTransactions,
        failedTransactions,
        averageOrderValue,
        recentOrders,
        shopPerformance,
        dailyStats,
        transactionTypes
      });

      if (showRefreshing) {
        toast.success('Dashboard data refreshed');
      }
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
      toast.error(apiErrorMessage(error, "Couldn't load dashboard data."));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const fetchAllOrders = async () => {
    try {
      const shops = await api.get('/api/shops/');
      const allOrders = [];
      
      // Handle paginated response
      const shopsData = shops.data.results || shops.data;
      
      for (const shop of shopsData) {
        try {
          const shopId = shop.id || shop._id;
          if (!shopId) {
            console.warn(`Shop ${shop.name} has no valid ID, skipping`);
            continue;
          }
          const { data } = await api.get(`/api/orders/shop/?shop_id=${shopId}`);
          // Handle paginated response for orders too
          const ordersData = data.results || data;
          const normalized = (Array.isArray(ordersData) ? ordersData : []).map((o: any) => ({
            ...o,
            createdAt: o.createdAt ?? o.created_at,
            totalPrice: Number(o.totalPrice ?? o.total_price ?? 0),
            shop_id: o.shop_id ?? o.shop?.id ?? o.shop?._id ?? shopId,
            shop: o.shop ?? { id: shopId, name: shop.name },
          }));
          allOrders.push(...normalized);
        } catch (error) {
          console.error(`Failed to fetch orders for shop ${shop.name}:`, error);
        }
      }
      
      return allOrders;
    } catch (error) {
      console.error('Failed to fetch orders:', error);
      return [];
    }
  };

  const fetchAllTransactions = async () => {
    try {
      const shops = await api.get('/api/shops/');
      const allTransactions = [];
      
      // Handle paginated response
      const shopsData = shops.data.results || shops.data;
      
      for (const shop of shopsData) {
        try {
          const shopId = shop.id || shop._id;
          if (!shopId) {
            console.warn(`Shop ${shop.name} has no valid ID, skipping`);
            continue;
          }
          const { data } = await api.get(`/api/transactions/shop/?shop_id=${shopId}`);
          // Handle paginated response for transactions too
          const transactionsData = data.results || data;
          const normalized = (Array.isArray(transactionsData) ? transactionsData : []).map((t: any) => ({
            ...t,
            createdAt: t.createdAt ?? t.created_at,
            amount: Number(t.amount ?? 0),
            type: t.type ?? t.transaction_type ?? 'unknown',
          }));
          allTransactions.push(...normalized);
        } catch (error) {
          console.error(`Failed to fetch transactions for shop ${shop.name}:`, error);
        }
      }
      
      return allTransactions;
    } catch (error) {
      console.error('Failed to fetch transactions:', error);
      return [];
    }
  };

  const handleRefresh = () => {
    fetchDashboardData(true);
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

  if (!stats) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <p className="text-destructive font-medium mb-2">Failed to load dashboard data</p>
          <Button variant="outline" size="sm" onClick={handleRefresh}>Try again</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 mb-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => navigate('/')}
              className="h-8 w-8 shrink-0"
              title="Go back"
            >
              <ArrowLeft size={16} />
            </Button>
            <h1 className="page-title">Overview</h1>
          </div>
          <p className="page-subtitle ml-10">
            Monitor system performance and user activity
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={handleRefresh}
          disabled={refreshing}
          className="shrink-0 gap-2"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </Button>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="stat-card">
          <div className="flex items-center gap-4">
            <div className="stat-card-icon stat-card-icon--blue">
              <Users size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Total Users</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{stats.totalUsers}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-4">
            <div className="stat-card-icon stat-card-icon--violet">
              <Store size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Total Shops</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{stats.totalshops}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-4">
            <div className="stat-card-icon stat-card-icon--amber">
              <ShoppingBag size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Total Orders</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{stats.totalOrders}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-4">
            <div className="stat-card-icon stat-card-icon--emerald">
              <TrendingUp size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Total Revenue</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">₹{stats.totalRevenue.toFixed(2)}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Daily Stats Chart */}
        <div className="bg-card border border-border p-5 rounded-xl">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-foreground">Daily Activity</h3>
            <Activity size={16} className="text-muted-foreground" />
          </div>
          <div className="relative h-60 sm:h-72 min-w-0">
            <Line
              data={{
                labels: stats.dailyStats.map(stat => {
                  const d = new Date(stat.date);
                  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
                }),
                datasets: [
                  {
                    label: 'Orders',
                    data: stats.dailyStats.map(stat => stat.orders),
                    borderColor: '#3b82f6',
                    backgroundColor: 'rgba(59, 130, 246, 0.08)',
                    borderWidth: 2,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    tension: 0.4,
                    fill: true
                  },
                  {
                    label: 'Revenue',
                    data: stats.dailyStats.map(stat => stat.revenue),
                    borderColor: '#059669',
                    backgroundColor: 'rgba(5, 150, 105, 0.08)',
                    borderWidth: 2,
                    pointRadius: 0,
                    pointHoverRadius: 4,
                    tension: 0.4,
                    fill: true
                  }
                ]
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                  legend: {
                    position: 'top',
                    labels: { usePointStyle: true, pointStyle: 'circle', padding: 16, font: { size: 12 } }
                  },
                },
                scales: {
                  x: {
                    grid: { display: false },
                    ticks: { font: { size: 10 }, maxTicksLimit: 8 }
                  },
                  y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(0,0,0,0.04)' },
                    ticks: { font: { size: 10 } }
                  },
                },
              }}
            />
          </div>
        </div>

        {/* Transaction Types Chart */}
        <div className="bg-card border border-border p-5 rounded-xl">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-foreground">Transaction Types</h3>
            <DollarSign size={16} className="text-muted-foreground" />
          </div>
          <div className="relative h-60 sm:h-72 min-w-0">
            <Doughnut
              data={{
                labels: stats.transactionTypes.map(t => t.type.charAt(0).toUpperCase() + t.type.slice(1)),
                datasets: [
                  {
                    data: stats.transactionTypes.map(t => t.count),
                    backgroundColor: [
                      '#3b82f6',
                      '#059669',
                      '#d97706',
                      '#dc2626',
                      '#7c3aed',
                      '#0891b2'
                    ],
                    borderWidth: 0,
                    hoverOffset: 4
                  },
                ],
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                cutout: '65%',
                plugins: {
                  legend: {
                    position: 'bottom',
                    labels: { usePointStyle: true, pointStyle: 'circle', padding: 16, font: { size: 12 } }
                  },
                },
              }}
            />
          </div>
        </div>
      </div>

      {/* Shop Performance */}
      <div className="bg-card border border-border rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-border">
          <h3 className="text-sm font-semibold text-foreground">Shop Performance</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Shop</th>
                <th className="text-right py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Orders</th>
                <th className="text-right py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Revenue</th>
                <th className="text-right py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Avg Order</th>
              </tr>
            </thead>
            <tbody>
              {stats.shopPerformance.map((shop, index) => (
                <tr key={index} className="border-b border-border last:border-b-0 hover:bg-muted/30 transition-colors">
                  <td className="py-3 px-5 text-sm font-medium text-foreground">{shop.shopName}</td>
                  <td className="text-right py-3 px-5 text-sm tabular-nums text-muted-foreground">{shop.orders}</td>
                  <td className="text-right py-3 px-5 text-sm tabular-nums font-medium text-foreground">₹{shop.revenue.toFixed(2)}</td>
                  <td className="text-right py-3 px-5 text-sm tabular-nums text-muted-foreground">₹{shop.avgOrderValue.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Recent Orders */}
      <div className="bg-card border border-border rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-border">
          <h3 className="text-sm font-semibold text-foreground">Recent Orders</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Order ID</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Shop</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Customer</th>
                <th className="text-right py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Amount</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Date</th>
              </tr>
            </thead>
            <tbody>
              {stats.recentOrders.map((order) => (
                <tr key={order._id} className="border-b border-border last:border-b-0 hover:bg-muted/30 transition-colors">
                  <td className="py-3 px-5 text-sm font-mono text-muted-foreground">{order._id.slice(-8)}</td>
                  <td className="py-3 px-5 text-sm text-foreground">{order.shop?.name || 'Unknown'}</td>
                  <td className="py-3 px-5 text-sm text-foreground">{order.user?.name || 'Unknown'}</td>
                  <td className="text-right py-3 px-5 text-sm font-medium tabular-nums text-foreground">₹{order.totalPrice?.toFixed(2) || '0.00'}</td>
                  <td className="py-3 px-5 text-sm text-muted-foreground">{new Date(order.createdAt).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default DashboardPage;