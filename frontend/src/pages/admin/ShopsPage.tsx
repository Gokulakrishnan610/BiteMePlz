import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { apiErrorMessage } from '../../api';
import { Store, Plus, Edit, Trash2, Eye, Clock, MapPin, Key } from 'lucide-react';
import { toast } from 'sonner';
import ConfirmDialog from '../../components/ConfirmDialog';

interface shop {
  id: string;
  name: string;
  description: string;
  location: string;
  is_active: boolean;
  is_open: boolean;
  createdAt: string;
  final_validity_time: string;
}

const ShopsPage: React.FC = () => {
  const [shops, setshops] = useState<shop[]>([]);
  const [loading, setLoading] = useState(true);
  const [deleteDialog, setDeleteDialog] = useState<{
    is_open: boolean;
    shop_id: string;
    shopName: string;
  }>({
    is_open: false,
    shop_id: '',
    shopName: ''
  });
  const [changePasswordDialog, setChangePasswordDialog] = useState<{
    is_open: boolean;
    shop_id: string;
    shopName: string;
  }>({
    is_open: false,
    shop_id: '',
    shopName: ''
  });
  const [changingPassword, setChangingPassword] = useState(false);
  const [newPassword, setNewPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    fetchshops();
  }, []);

  const fetchshops = async () => {
    try {
      const all: shop[] = [];
      type Paginated<T> = { results: T[]; next: string | null };
      let page = 1;
      let next: string | null = `/api/shops/?page=${page}`;
      while (next) {
        const response = await api.get(next);
        const data = response.data as Paginated<shop> | shop[];
        const shopsData = Array.isArray(data) ? data : data.results;
        all.push(...shopsData);
        next = Array.isArray(data) ? null : data.next;
      }
      setshops(all);
      setLoading(false);
    } catch (error) {
      toast.error(apiErrorMessage(error, "Couldn't load shops."));
      setLoading(false);
    }
  };

  const handleDeleteClick = (shop: shop) => {
    setDeleteDialog({
      is_open: true,
      shop_id: shop.id,
      shopName: shop.name
    });
  };

  const handleDeleteConfirm = async () => {
    try {
              await api.delete(`/api/shops/${deleteDialog.shop_id}/`);
      toast.success('shop deleted successfully');
      fetchshops();
    } catch (error) {
      toast.error('Failed to delete shop');
    } finally {
      setDeleteDialog({
        is_open: false,
        shop_id: '',
        shopName: ''
      });
    }
  };

  const handleDeleteCancel = () => {
    setDeleteDialog({
      is_open: false,
      shop_id: '',
      shopName: ''
    });
  };

  const handleChangePasswordClick = (shop: shop) => {
    setChangePasswordDialog({
      is_open: true,
      shop_id: shop.id,
      shopName: shop.name
    });
    setNewPassword(''); // Reset password field
  };

  const handleChangePasswordConfirm = async () => {
    if (!newPassword.trim()) {
      toast.error('Please enter a new password');
      return;
    }
    
    if (newPassword.length < 6) {
      toast.error('Password must be at least 6 characters long');
      return;
    }

    try {
      setChangingPassword(true);
      const response = await api.post('/api/users/change_shop_admin_password/', {
        shop_id: changePasswordDialog.shop_id,
        new_password: newPassword
      });
      
      toast.success('Password changed successfully!', {
        description: `Password updated for ${response.data.admin_email}`,
        duration: 5000
      });
      
      setChangePasswordDialog({
        is_open: false,
        shop_id: '',
        shopName: ''
      });
      setNewPassword('');
    } catch (error: any) {
      toast.error('Failed to change password', {
        description: error.response?.data?.error || 'An error occurred'
      });
    } finally {
      setChangingPassword(false);
    }
  };

  const handleChangePasswordCancel = () => {
    setChangePasswordDialog({
      is_open: false,
      shop_id: '',
      shopName: ''
    });
    setNewPassword('');
  };

  const formatTime = (dateString: string) => {
    if (!dateString) return 'Not set';
    return new Date(dateString).toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6 fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-4">
        <div className="min-w-0 flex-1">
          <h1 className="page-title">Shop Management</h1>
          <p className="page-subtitle">Manage all campus shops and their settings</p>
        </div>
        <Link
          to="/backoffice/shops/create"
          className="btn-primary inline-flex items-center justify-center gap-2 shrink-0"
        >
          <Plus size={16} />
          <span>Create Shop</span>
        </Link>
      </div>

      {/* Shops Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {shops.map((shop) => (
          <Card key={shop.id} className="min-w-0 overflow-hidden transition-all duration-200 hover:shadow-md">
            {/* Shop Header */}
            <div className="p-5">
              <div className="flex items-start justify-between gap-3 mb-3">
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                    <Store className="text-primary" size={16} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h3 className="text-sm font-semibold text-foreground truncate">{shop.name}</h3>
                    <div className="flex items-center gap-1 mt-0.5">
                      <MapPin size={12} className="text-muted-foreground shrink-0" />
                      <span className="text-xs text-muted-foreground truncate">{shop.location}</span>
                    </div>
                  </div>
                </div>
                <div className="flex gap-1.5 shrink-0">
                  <span className={`badge text-[10px] ${
                    shop.is_active ? 'badge-success' : 'badge-error'
                  }`}>
                    {shop.is_active ? 'Active' : 'Inactive'}
                  </span>
                  <span className={`badge text-[10px] ${
                    shop.is_open ? 'badge-success' : 'badge-warning'
                  }`}>
                    {shop.is_open ? 'Open' : 'Closed'}
                  </span>
                </div>
              </div>

              <p className="text-sm text-muted-foreground line-clamp-2 mb-3">
                {shop.description}
              </p>

              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Clock size={12} />
                <span>Closes at {formatTime(shop.final_validity_time)}</span>
              </div>
            </div>

            {/* Shop Actions */}
            <div className="px-5 py-3 border-t border-border bg-muted/20">
              <div className="flex items-center justify-between">
                <span className="text-xs text-muted-foreground">
                  Created {new Date(shop.createdAt).toLocaleDateString()}
                </span>
                <div className="flex items-center gap-0.5">
                  <Link
                    to={`/backoffice/shops/${shop.id}`}
                    className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                    title="View Details"
                  >
                    <Eye size={15} />
                  </Link>
                  <Link
                    to={`/backoffice/shops/${shop.id}/edit`}
                    className="p-2 text-foreground hover:bg-muted rounded-lg transition-colors"
                    title="Edit Shop"
                  >
                    <Edit size={15} />
                  </Link>
                  <Button variant="ghost"
                    onClick={() => handleChangePasswordClick(shop)}
                    className="p-2 text-amber-600 hover:bg-amber-50 rounded-lg transition-colors size-9 shrink-0"
                    title="Change Admin Password"
                  >
                    <Key size={15} />
                  </Button>
                  <Button variant="ghost"
                    onClick={() => handleDeleteClick(shop)}
                    className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors size-9 shrink-0"
                    title="Delete Shop"
                  >
                    <Trash2 size={15} />
                  </Button>
                </div>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Empty State */}
      {shops.length === 0 && (
        <div className="empty-state">
          <Store size={48} className="empty-state-icon" />
          <h3 className="empty-state-title">No Shops Found</h3>
          <p className="empty-state-desc mb-6">
            Get started by creating your first shop.
          </p>
          <Link to="/backoffice/shops/create" className="btn-primary inline-flex items-center gap-2">
            <Plus size={16} />
            Create First Shop
          </Link>
        </div>
      )}

      <ConfirmDialog
        is_open={deleteDialog.is_open}
        title="Delete shop"
        message={`Are you sure you want to delete "${deleteDialog.shopName}"? This action cannot be undone and will also delete all associated products and orders.`}
        confirmText="Delete shop"
        cancelText="Cancel"
        onConfirm={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
        type="danger"
      />

      <ConfirmDialog
        is_open={changePasswordDialog.is_open}
        title="Change Shop Admin Password"
        message={
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">Enter a new password for the admin of <strong className="text-foreground">"{changePasswordDialog.shopName}"</strong></p>
            <div>
              <label className="form-label">
                New Password
              </label>
              <div className="relative mt-1.5">
                <input
                  type={showPassword ? "text" : "password"}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="input pr-10"
                  placeholder="Enter new password (min 6 characters)"
                  minLength={6}
                  required
                />
                <Button variant="ghost"
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-1 top-1/2 transform -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground"
                >
                  {showPassword ? "👁️" : "👁️‍🗨️"}
                </Button>
              </div>
              <p className="form-help mt-1.5">
                Minimum 6 characters required
              </p>
            </div>
          </div>
        }
        confirmText={changingPassword ? "Changing..." : "Change Password"}
        cancelText="Cancel"
        onConfirm={handleChangePasswordConfirm}
        onCancel={handleChangePasswordCancel}
        type="warning"
        disabled={changingPassword || !newPassword.trim()}
      />
    </div>
  );
};

export default ShopsPage;