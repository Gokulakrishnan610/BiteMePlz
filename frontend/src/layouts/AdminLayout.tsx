import { useNavigate } from 'react-router-dom';
import { BarChart3, Store, Users, Receipt, TrendingUp, FileText, Package, ShoppingBag, UserPlus, ArrowLeft, BadgePercent, GalleryHorizontal, Printer } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useAdminShop } from '../context/AdminShopContext';
import BackOfficeShell from '../components/BackOfficeShell';
import { Button } from '../components/ui/button';

export default function AdminLayout() {
  const { logout, user } = useAuth();
  const { selectedShop, setSelectedShop, shops, loading } = useAdminShop();
  const navigate = useNavigate();
  const base = '/backoffice';
  const changeShop = (id: string) => {
    const shop = shops.find(shop => String(shop.id) === id) || null;
    setSelectedShop(shop);
    navigate(shop ? `${base}/shop-admin` : base);
  };
  const shopBase = `${base}/shop-admin`;
  const groups = selectedShop ? [{ label: selectedShop.name, items: [
    { label: 'Overview', to: shopBase, icon: BarChart3, exact: true },
    { label: 'Products', to: `${shopBase}/products`, icon: Package },
    { label: 'Orders', to: `${shopBase}/orders`, icon: ShoppingBag },
    { label: 'Order verification', to: `${shopBase}/order-verification`, icon: Receipt },
    { label: 'Transactions', to: `${shopBase}/transactions`, icon: Receipt },
    { label: 'Offers', to: `${shopBase}/offers`, icon: BadgePercent },
    { label: 'Sub-admins', to: `${shopBase}/sub-admins`, icon: UserPlus },
  ] }] : [
    { label: 'Manage', items: [
      { label: 'Overview', to: base, icon: BarChart3, exact: true },
      { label: 'Shops', to: `${base}/shops`, icon: Store },
      { label: 'Users', to: `${base}/users`, icon: Users },
      { label: 'Banners', to: `${base}/banners`, icon: GalleryHorizontal },
      { label: 'Printers', to: `${base}/printers`, icon: Printer },
    ] },
    { label: 'Finance', items: [
      { label: 'Transactions', to: `${base}/transactions`, icon: Receipt },
      { label: 'Offers', to: `${base}/offers`, icon: BadgePercent },
      { label: 'Analytics', to: `${base}/analytics`, icon: TrendingUp },
      { label: 'Financial reports', to: `${base}/financial-reports`, icon: FileText },
    ] },
    { label: 'Activity', items: [
      { label: 'Shop logs', to: `${base}/shop-logs`, icon: FileText },
      { label: 'Student logs', to: `${base}/student-logs`, icon: Users },
      { label: 'Student analytics', to: `${base}/student-analytics`, icon: TrendingUp },
    ] },
  ];
  return <BackOfficeShell title={selectedShop ? 'Shop administration' : 'Administration'} name={user?.name} groups={groups}
    onLogout={() => { logout(); navigate(`${base}/login`); }}
    selector={user?.role === 'admin' && (
      <div className="space-y-1.5">
        <label htmlFor="workspace-shop" className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
          Workspace
        </label>
        <select
          id="workspace-shop"
          value={selectedShop?.id || ''}
          onChange={event => changeShop(event.target.value)}
          disabled={loading}
          className="h-9 w-full rounded-lg border border-input bg-background px-3 text-sm text-foreground"
        >
          <option value="">{loading ? 'Loading shops…' : 'All shops'}</option>
          {shops.map(shop => <option key={shop.id} value={shop.id}>{shop.name}</option>)}
        </select>
      </div>
    )}
    action={selectedShop && (
      <Button variant="outline" size="sm" className="gap-2 text-xs" onClick={() => changeShop('')}>
        <ArrowLeft size={14} />
        All shops
      </Button>
    )}
  />;
}
