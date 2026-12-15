import React, { useCallback, useEffect, useState } from 'react';
import { BadgePercent, Pencil, Plus, Power, Trash2, X } from 'lucide-react';
import { toast } from 'sonner';
import api from '../../api';
import { useAuth } from '../../context/AuthContext';

interface Offer {
  id: string; title: string; description: string; code: string; shop_id: string | null; shop_name: string;
  discount_type: 'percent' | 'flat'; value: string; max_discount: string | null; min_order_amount: string;
  starts_at: string | null; ends_at: string | null; usage_limit_total: number | null; usage_limit_per_user: number | null;
  is_active: boolean; used: number; summary: string;
}
type Form = {
  title: string; description: string; code: string; shop_id: string; discount_type: 'percent' | 'flat'; value: string;
  max_discount: string; min_order_amount: string; starts_at: string; ends_at: string; usage_limit_total: string;
  usage_limit_per_user: string; is_active: boolean;
}
const EMPTY: Form = { title: '', description: '', code: '', shop_id: '', discount_type: 'percent', value: '', max_discount: '',
  min_order_amount: '0', starts_at: '', ends_at: '', usage_limit_total: '', usage_limit_per_user: '', is_active: true };

const toLocal = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(0, 16) : '');
const fieldErr = (d: any) => (d && typeof d === 'object' ? Object.values(d).flat().find(Boolean) : '') as string;

/** Back office: create and manage offers (admins: any shop or campus-wide; shop admins: own shop). */
const OffersPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [offers, setOffers] = useState<Offer[]>([]);
  const [shops, setShops] = useState<{ id: string; name: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<Offer | null>(null);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<Form>(EMPTY);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/offers/');
      setOffers(Array.isArray(data) ? data : data.results || []);
    } catch { toast.error('Could not load offers'); } finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!isAdmin) return;
    api.get('/api/shops/?page_size=200').then(({ data }) => setShops((Array.isArray(data) ? data : data.results || []).map((s: any) => ({ id: s.id, name: s.name })))).catch(() => {});
  }, [isAdmin]);

  const openNew = () => { setEditing(null); setForm(EMPTY); setOpen(true); };
  const openEdit = (o: Offer) => {
    setEditing(o);
    setForm({ title: o.title, description: o.description, code: o.code, shop_id: o.shop_id || '', discount_type: o.discount_type,
      value: String(Number(o.value)), max_discount: o.max_discount ? String(Number(o.max_discount)) : '', min_order_amount: String(Number(o.min_order_amount)),
      starts_at: toLocal(o.starts_at), ends_at: toLocal(o.ends_at), usage_limit_total: o.usage_limit_total?.toString() || '',
      usage_limit_per_user: o.usage_limit_per_user?.toString() || '', is_active: o.is_active });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    const body: any = {
      title: form.title.trim(), description: form.description.trim(), code: form.code.trim().toUpperCase(),
      discount_type: form.discount_type, value: form.value || '0', min_order_amount: form.min_order_amount || '0',
      max_discount: form.max_discount || null, starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
      ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      usage_limit_total: form.usage_limit_total ? Number(form.usage_limit_total) : null,
      usage_limit_per_user: form.usage_limit_per_user ? Number(form.usage_limit_per_user) : null, is_active: form.is_active,
    };
    if (isAdmin) body.shop_id = form.shop_id || null;
    try {
      if (editing) await api.patch(`/api/offers/${editing.id}/`, body);
      else await api.post('/api/offers/', body);
      toast.success(editing ? 'Offer updated' : 'Offer created');
      setOpen(false); load();
    } catch (err: any) {
      toast.error(fieldErr(err.response?.data) || 'Could not save the offer');
    } finally { setSaving(false); }
  };

  const toggle = async (o: Offer) => {
    try { await api.patch(`/api/offers/${o.id}/`, { is_active: !o.is_active }); load(); }
    catch (err: any) { toast.error(fieldErr(err.response?.data) || 'Could not change the offer'); }
  };
  const remove = async (o: Offer) => {
    if (!window.confirm(`Delete offer "${o.title}"? Past orders keep their discount.`)) return;
    try { await api.delete(`/api/offers/${o.id}/`); toast.success('Offer deleted'); load(); }
    catch { toast.error('Could not delete the offer'); }
  };

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.type === 'checkbox' ? (e.target as HTMLInputElement).checked : e.target.value }));

  const status = (o: Offer) => {
    const now = Date.now();
    if (!o.is_active) return { t: 'Paused', c: 'bg-muted text-muted-foreground' };
    if (o.starts_at && new Date(o.starts_at).getTime() > now) return { t: 'Scheduled', c: 'bg-blue-50 text-blue-700' };
    if (o.ends_at && new Date(o.ends_at).getTime() <= now) return { t: 'Ended', c: 'bg-muted text-muted-foreground' };
    if (o.usage_limit_total && o.used >= o.usage_limit_total) return { t: 'Used up', c: 'bg-amber-50 text-amber-700' };
    return { t: 'Live', c: 'bg-emerald-50 text-emerald-700' };
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">Offers</h1>
          <p className="page-subtitle">Discounts students see in the cart. Without a code an offer applies automatically.</p>
        </div>
        <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> New offer</button>
      </div>

      {loading ? (
        <div className="card p-10 text-center text-muted-foreground">Loading…</div>
      ) : offers.length === 0 ? (
        <div className="card empty-state">
          <BadgePercent size={44} className="empty-state-icon" />
          <h3 className="empty-state-title">No offers yet</h3>
          <p className="empty-state-desc mb-5">Create a lunch-hour discount or a coupon code like WELCOME20.</p>
          <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> Create first offer</button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {offers.map((o) => {
            const st = status(o);
            return (
              <div key={o.id} className="card p-4 flex flex-col gap-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-semibold text-foreground truncate">{o.title}</p>
                    <p className="text-sm text-muted-foreground">{o.summary}</p>
                  </div>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${st.c}`}>{st.t}</span>
                </div>
                <div className="flex flex-wrap gap-1.5 text-xs">
                  <span className="rounded-md bg-muted px-2 py-0.5 font-mono font-semibold">{o.code || 'AUTOMATIC'}</span>
                  <span className="rounded-md bg-muted px-2 py-0.5">{o.shop_name || 'All shops'}</span>
                  <span className="rounded-md bg-muted px-2 py-0.5">Used {o.used}{o.usage_limit_total ? ` / ${o.usage_limit_total}` : ''}</span>
                  {o.usage_limit_per_user ? <span className="rounded-md bg-muted px-2 py-0.5">{o.usage_limit_per_user}× per student</span> : null}
                </div>
                {(o.starts_at || o.ends_at) && (
                  <p className="text-xs text-muted-foreground">
                    {o.starts_at ? `From ${new Date(o.starts_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}` : ''}
                    {o.starts_at && o.ends_at ? ' · ' : ''}
                    {o.ends_at ? `Until ${new Date(o.ends_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}` : ''}
                  </p>
                )}
                <div className="mt-auto flex gap-2 border-t border-border pt-3">
                  <button onClick={() => openEdit(o)} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Pencil size={13} /> Edit</button>
                  <button onClick={() => toggle(o)} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Power size={13} /> {o.is_active ? 'Pause' : 'Resume'}</button>
                  <button onClick={() => remove(o)} className="ml-auto inline-flex h-8 items-center gap-1.5 rounded-md bg-red-50 px-3 text-xs font-medium text-red-600 hover:bg-red-100"><Trash2 size={13} /> Delete</button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {open && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 p-0 sm:p-4" onClick={() => !saving && setOpen(false)}>
          <form onSubmit={save} onClick={(e) => e.stopPropagation()} className="w-full sm:max-w-lg max-h-[92vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl bg-card p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">{editing ? 'Edit offer' : 'New offer'}</h2>
              <button type="button" onClick={() => setOpen(false)} className="rounded-md p-1.5 hover:bg-muted" aria-label="Close"><X size={18} /></button>
            </div>
            <label className="block text-sm font-medium">Title *
              <input required maxLength={80} value={form.title} onChange={set('title')} placeholder="e.g. Lunch hour 10% off" className="input mt-1 w-full" />
            </label>
            <label className="block text-sm font-medium">Short description
              <input maxLength={200} value={form.description} onChange={set('description')} placeholder="Shown to students under the title" className="input mt-1 w-full" />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm font-medium">Discount type
                <select value={form.discount_type} onChange={set('discount_type')} className="input mt-1 w-full">
                  <option value="percent">Percent (%)</option>
                  <option value="flat">Flat amount (₹)</option>
                </select>
              </label>
              <label className="block text-sm font-medium">{form.discount_type === 'percent' ? 'Percent off *' : 'Amount off (₹) *'}
                <input required type="number" min="0.01" step="0.01" max={form.discount_type === 'percent' ? 90 : undefined} value={form.value} onChange={set('value')} className="input mt-1 w-full" />
              </label>
              {form.discount_type === 'percent' && (
                <label className="block text-sm font-medium">Max discount (₹)
                  <input type="number" min="1" step="1" value={form.max_discount} onChange={set('max_discount')} placeholder="No cap" className="input mt-1 w-full" />
                </label>
              )}
              <label className="block text-sm font-medium">Min. order (₹)
                <input type="number" min="0" step="1" value={form.min_order_amount} onChange={set('min_order_amount')} className="input mt-1 w-full" />
              </label>
            </div>
            <label className="block text-sm font-medium">Coupon code
              <input maxLength={20} value={form.code} onChange={(e) => setForm((f) => ({ ...f, code: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '') }))} placeholder="Leave empty = applies automatically" className="input mt-1 w-full font-mono uppercase" />
            </label>
            {isAdmin && (
              <label className="block text-sm font-medium">Shop
                <select value={form.shop_id} onChange={set('shop_id')} className="input mt-1 w-full">
                  <option value="">All shops (campus-wide)</option>
                  {shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </label>
            )}
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm font-medium">Starts
                <input type="datetime-local" value={form.starts_at} onChange={set('starts_at')} className="input mt-1 w-full" />
              </label>
              <label className="block text-sm font-medium">Ends
                <input type="datetime-local" value={form.ends_at} onChange={set('ends_at')} className="input mt-1 w-full" />
              </label>
              <label className="block text-sm font-medium">Total uses
                <input type="number" min="1" step="1" value={form.usage_limit_total} onChange={set('usage_limit_total')} placeholder="Unlimited" className="input mt-1 w-full" />
              </label>
              <label className="block text-sm font-medium">Uses per student
                <input type="number" min="1" step="1" value={form.usage_limit_per_user} onChange={set('usage_limit_per_user')} placeholder="Unlimited" className="input mt-1 w-full" />
              </label>
            </div>
            <label className="flex items-center gap-2 text-sm font-medium">
              <input type="checkbox" checked={form.is_active} onChange={set('is_active')} className="h-4 w-4" /> Active
            </label>
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={saving} className="btn-primary">{saving ? 'Saving…' : editing ? 'Save changes' : 'Create offer'}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default OffersPage;
