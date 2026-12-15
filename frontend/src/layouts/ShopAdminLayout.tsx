import { useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { BarChart3, Package, ShoppingBag, Receipt, Users, BadgePercent } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import BackOfficeShell from '../components/BackOfficeShell';

export default function ShopAdminLayout() {
  const { logout, user } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const base = '/shopadmin';
  useEffect(() => {
    if (user?.is_sub_admin && pathname.replace(/\/$/, '') === base) navigate(`${base}/products`, { replace: true });
  }, [user?.is_sub_admin, pathname, navigate]);
  const items = [
    ...(!user?.is_sub_admin ? [{ label: 'Overview', to: base, icon: BarChart3, exact: true }] : []),
    { label: 'Products', to: `${base}/products`, icon: Package },
    { label: 'Orders', to: `${base}/orders`, icon: ShoppingBag },
    { label: 'Transactions', to: `${base}/transactions`, icon: Receipt },
    { label: 'Offers', to: `${base}/offers`, icon: BadgePercent },
    ...(!user?.is_sub_admin ? [
      { label: 'Order verification', to: `${base}/order-verification`, icon: Receipt },
      { label: 'Sub-admins', to: `${base}/sub-admins`, icon: Users },
    ] : []),
  ];
  return <BackOfficeShell title={user?.is_sub_admin ? 'Sub-admin workspace' : 'Shop administration'} name={user?.name} groups={[{ label: 'Shop management', items }]} onLogout={() => { logout(); navigate(`${base}/login`); }} />;
}
