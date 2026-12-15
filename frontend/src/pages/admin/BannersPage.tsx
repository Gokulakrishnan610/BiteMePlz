import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowDown, ArrowUp, ChevronDown, Eye, EyeOff, GripVertical, ImagePlus, Info, Link2, Loader2, MousePointerClick,
  Pencil, Plus, Trash2, Upload, X,
} from 'lucide-react';
import { toast } from 'sonner';
import api from '../../api';
import { getMediaUrl } from '../../lib/utils';
import BannerCarousel, { type Slide } from '../../components/BannerCarousel';

interface Banner extends Slide {
  sort_order: number; is_active: boolean; starts_at: string | null; ends_at: string | null; clicks: number;
}
type LinkKind = 'none' | 'shop' | 'page' | 'web';
interface Form {
  title: string; subtitle: string; image: string; mobile_image: string; linkKind: LinkKind; shopId: string; page: string;
  web: string; open_in_new_tab: boolean; is_active: boolean; starts_at: string; ends_at: string; sort_order: string;
}
const EMPTY: Form = { title: '', subtitle: '', image: '', mobile_image: '', linkKind: 'none', shopId: '', page: '/', web: '',
  open_in_new_tab: true, is_active: true, starts_at: '', ends_at: '', sort_order: '' };
const PAGES = [
  { v: '/', l: 'Home (all shops)' }, { v: '/orders', l: 'My orders' }, { v: '/cart', l: 'Cart' },
  { v: '/profile', l: 'Account / wallet' }, { v: '/register', l: 'Sign up' },
];
const toLocal = (iso: string | null) => (iso ? new Date(new Date(iso).getTime() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16) : '');
const errText = (d: any) => (d && typeof d === 'object' ? (Object.values(d).flat().find(Boolean) as string) : '') || '';

/** Admin: home page promotional slides (canteen deals, club events, notices). */
const BannersPage: React.FC = () => {
  const [banners, setBanners] = useState<Banner[]>([]);
  const [shops, setShops] = useState<{ id: string; name: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Banner | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [showGuide, setShowGuide] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [dragId, setDragId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/banners/');
      setBanners(Array.isArray(data) ? data : data.results || []);
    } catch { toast.error('Could not load banners'); } finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    api.get('/api/shops/?page_size=200').then(({ data }) => setShops((Array.isArray(data) ? data : data.results || []).map((s: any) => ({ id: s.id, name: s.name })))).catch(() => {});
  }, []);

  const status = (b: Banner) => {
    const now = Date.now();
    if (!b.is_active) return { t: 'Hidden', c: 'bg-muted text-muted-foreground' };
    if (b.starts_at && new Date(b.starts_at).getTime() > now) return { t: 'Scheduled', c: 'bg-blue-50 text-blue-700' };
    if (b.ends_at && new Date(b.ends_at).getTime() <= now) return { t: 'Ended', c: 'bg-muted text-muted-foreground' };
    return { t: 'Live', c: 'bg-emerald-50 text-emerald-700' };
  };
  const liveSlides = banners.filter((b) => status(b).t === 'Live');

  const linkOf = (f: Form) =>
    f.linkKind === 'shop' && f.shopId ? `/shop/${f.shopId}` : f.linkKind === 'page' ? f.page : f.linkKind === 'web' ? f.web.trim() : '';
  const describeLink = (url: string) => {
    if (!url) return 'No link';
    const m = url.match(/^\/shop\/([\w-]+)/);
    if (m) return `Shop: ${shops.find((s) => s.id === m[1])?.name || 'shop'}`;
    if (url.startsWith('/')) return `Page: ${PAGES.find((p) => p.v === url)?.l || url}`;
    return url.replace(/^https?:\/\//, '');
  };

  const openNew = () => { setEditing(null); setForm(EMPTY); setShowAdvanced(false); setOpen(true); };
  const openEdit = (b: Banner) => {
    const url = b.link_url || '';
    const shop = url.match(/^\/shop\/([\w-]+)$/);
    const kind: LinkKind = !url ? 'none' : shop ? 'shop' : url.startsWith('/') ? 'page' : 'web';
    setForm({ title: b.title, subtitle: b.subtitle, image: b.image, mobile_image: b.mobile_image, linkKind: kind,
      shopId: shop ? shop[1] : '', page: kind === 'page' ? url : '/', web: kind === 'web' ? url : '',
      open_in_new_tab: b.open_in_new_tab, is_active: b.is_active, starts_at: toLocal(b.starts_at), ends_at: toLocal(b.ends_at),
      sort_order: String(b.sort_order) });
    setEditing(b); setShowAdvanced(false); setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.image) { toast.error('Upload the main (wide) picture first'); return; }
    if (form.linkKind === 'shop' && !form.shopId) { toast.error('Choose the shop to open'); return; }
    setSaving(true);
    const body: any = {
      title: form.title.trim(), subtitle: form.subtitle.trim(), image: form.image, mobile_image: form.mobile_image,
      link_url: linkOf(form), open_in_new_tab: form.linkKind === 'web' ? form.open_in_new_tab : false, is_active: form.is_active,
      starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
      ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
    };
    if (form.sort_order !== '') body.sort_order = Number(form.sort_order);
    try {
      if (editing) await api.patch(`/api/banners/${editing.id}/`, body);
      else await api.post('/api/banners/', body);
      toast.success(editing ? 'Banner updated' : 'Banner added');
      setOpen(false); load();
    } catch (err: any) { toast.error(errText(err.response?.data) || 'Could not save the banner'); }
    finally { setSaving(false); }
  };

  const persistOrder = async (list: Banner[]) => {
    setBanners(list);
    try { await api.post('/api/banners/reorder/', { ids: list.map((b) => b.id) }); }
    catch { toast.error('Could not save the new order'); load(); }
  };
  const move = (idx: number, d: -1 | 1) => {
    const j = idx + d; if (j < 0 || j >= banners.length) return;
    const list = [...banners]; [list[idx], list[j]] = [list[j], list[idx]]; persistOrder(list);
  };
  const onDrop = (targetId: string) => {
    if (!dragId || dragId === targetId) return;
    const list = [...banners]; const from = list.findIndex((b) => b.id === dragId); const to = list.findIndex((b) => b.id === targetId);
    const [m] = list.splice(from, 1); list.splice(to, 0, m); setDragId(null); persistOrder(list);
  };
  const toggle = async (b: Banner) => {
    try { await api.patch(`/api/banners/${b.id}/`, { is_active: !b.is_active }); load(); } catch { toast.error('Could not change the banner'); }
  };
  const remove = async (b: Banner) => {
    if (!window.confirm(`Delete banner "${b.title}"?`)) return;
    try { await api.delete(`/api/banners/${b.id}/`); toast.success('Banner deleted'); load(); } catch { toast.error('Could not delete the banner'); }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">Banners</h1>
          <p className="page-subtitle">Promotional slides on the student home page — canteen deals, club events, notices.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowGuide((v) => !v)} className="btn-secondary inline-flex items-center gap-2"><Info size={16} /> Size guide</button>
          <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> New banner</button>
        </div>
      </div>

      {showGuide && <SizeGuide />}

      <div className="card p-4">
        <p className="mb-3 text-sm font-medium text-foreground">Live preview <span className="font-normal text-muted-foreground">· what students see now ({liveSlides.length} live)</span></p>
        {liveSlides.length ? <div className="max-w-4xl"><BannerCarousel slides={liveSlides} preview /></div>
          : <p className="text-sm text-muted-foreground">No live banners — the home page simply starts with the search bar.</p>}
      </div>

      {loading ? <div className="card p-10 text-center text-muted-foreground">Loading…</div> : banners.length === 0 ? (
        <div className="card empty-state">
          <ImagePlus size={44} className="empty-state-icon" />
          <h3 className="empty-state-title">No banners yet</h3>
          <p className="empty-state-desc mb-5">Add a wide picture (1500 × 500 px) and, if you like, a link to a shop, a page or a website.</p>
          <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> Add first banner</button>
        </div>
      ) : (
        <div className="card divide-y divide-border">
          {banners.map((b, idx) => {
            const st = status(b);
            return (
              <div key={b.id} draggable onDragStart={() => setDragId(b.id)} onDragOver={(e) => e.preventDefault()} onDrop={() => onDrop(b.id)}
                className={`flex flex-col gap-3 p-3 sm:flex-row sm:items-center ${dragId === b.id ? 'opacity-50' : ''}`}>
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <GripVertical size={18} className="hidden sm:block shrink-0 cursor-grab text-muted-foreground" aria-hidden />
                  <span className="w-6 shrink-0 text-center text-xs font-semibold text-muted-foreground">{idx + 1}</span>
                  <img src={getMediaUrl(b.image)} alt="" className="h-14 w-[8.4rem] shrink-0 rounded-md object-cover bg-muted" />
                  <div className="min-w-0">
                    <p className="font-semibold text-foreground truncate">{b.title}</p>
                    <p className="flex items-center gap-1 text-xs text-muted-foreground truncate"><Link2 size={12} /> {describeLink(b.link_url)}</p>
                    <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
                      <span className={`rounded-full px-2 py-0.5 font-medium ${st.c}`}>{st.t}</span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5"><MousePointerClick size={11} /> {b.clicks} clicks</span>
                      {!b.mobile_image && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-700">phones use the wide picture</span>}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-1 sm:shrink-0">
                  <button onClick={() => move(idx, -1)} disabled={idx === 0} aria-label="Move up" className="h-8 w-8 flex items-center justify-center p-0 rounded-md hover:bg-muted disabled:opacity-30"><ArrowUp size={15} /></button>
                  <button onClick={() => move(idx, 1)} disabled={idx === banners.length - 1} aria-label="Move down" className="h-8 w-8 flex items-center justify-center p-0 rounded-md hover:bg-muted disabled:opacity-30"><ArrowDown size={15} /></button>
                  <button onClick={() => toggle(b)} aria-label={b.is_active ? 'Hide' : 'Show'} title={b.is_active ? 'Hide' : 'Show'} className="h-8 w-8 flex items-center justify-center p-0 rounded-md hover:bg-muted">{b.is_active ? <EyeOff size={15} /> : <Eye size={15} />}</button>
                  <button onClick={() => openEdit(b)} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Pencil size={13} /> Edit</button>
                  <button onClick={() => remove(b)} aria-label="Delete" className="h-8 w-8 flex items-center justify-center p-0 rounded-md text-red-600 hover:bg-red-50"><Trash2 size={15} /></button>
                </div>
              </div>
            );
          })}
          <p className="px-4 py-2 text-xs text-muted-foreground">Tip: drag rows (or use the arrows) to change the order of the slides.</p>
        </div>
      )}

      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={() => !saving && setOpen(false)}>
          <form onSubmit={save} onClick={(e) => e.stopPropagation()} className="w-full sm:max-w-2xl max-h-[94vh] overflow-y-auto rounded-t-2xl bg-card p-5 shadow-2xl space-y-4 sm:rounded-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">{editing ? 'Edit banner' : 'New banner'}</h2>
              <button type="button" onClick={() => setOpen(false)} className="rounded-md p-1.5 hover:bg-muted" aria-label="Close"><X size={18} /></button>
            </div>

            <ImageField label="Main picture (tablets & desktops) *" ratio={3} hint="1500 × 500 px (3 : 1)" value={form.image}
              onChange={(v) => setForm((f) => ({ ...f, image: v }))} />
            <ImageField label="Phone picture (optional)" ratio={2} hint="1080 × 540 px (2 : 1) — without it, phones crop the main picture"
              value={form.mobile_image} onChange={(v) => setForm((f) => ({ ...f, mobile_image: v }))} optional />

            {form.image && (
              <div className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="mb-2 text-xs font-medium text-muted-foreground">How it will look</p>
                <div className="grid gap-3 sm:grid-cols-[2fr_1fr] sm:items-start">
                  <div><p className="mb-1 text-[11px] text-muted-foreground">Desktop</p>
                    <img src={getMediaUrl(form.image)} alt="" className="aspect-[3/1] w-full rounded-lg object-cover" /></div>
                  <div><p className="mb-1 text-[11px] text-muted-foreground">Phone</p>
                    <img src={getMediaUrl(form.mobile_image || form.image)} alt="" className="aspect-[2/1] w-full rounded-lg object-cover" /></div>
                </div>
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm font-medium">Title *
                <input required maxLength={100} value={form.title} onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))} placeholder="e.g. Tech fest food court" className="input mt-1 w-full" />
              </label>
              <label className="block text-sm font-medium">Short description
                <input maxLength={200} value={form.subtitle} onChange={(e) => setForm((f) => ({ ...f, subtitle: e.target.value }))} placeholder="Read aloud by screen readers" className="input mt-1 w-full" />
              </label>
            </div>

            <div className="space-y-2">
              <p className="text-sm font-medium">When a student taps the banner</p>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {([['none', 'Nothing'], ['shop', 'Open a shop'], ['page', 'Open an app page'], ['web', 'Open a website']] as [LinkKind, string][]).map(([k, l]) => (
                  <button key={k} type="button" onClick={() => setForm((f) => ({ ...f, linkKind: k }))}
                    className={`rounded-lg border px-3 py-2 text-sm ${form.linkKind === k ? 'border-primary bg-primary/5 font-semibold text-primary' : 'border-border hover:bg-muted'}`}>{l}</button>
                ))}
              </div>
              {form.linkKind === 'shop' && (
                <select value={form.shopId} onChange={(e) => setForm((f) => ({ ...f, shopId: e.target.value }))} className="input w-full">
                  <option value="">Choose a shop…</option>
                  {shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              )}
              {form.linkKind === 'page' && (
                <select value={PAGES.some((p) => p.v === form.page) ? form.page : '__custom'} onChange={(e) => setForm((f) => ({ ...f, page: e.target.value === '__custom' ? '/' : e.target.value }))} className="input w-full">
                  {PAGES.map((p) => <option key={p.v} value={p.v}>{p.l}</option>)}
                  {!PAGES.some((p) => p.v === form.page) && <option value="__custom">Custom: {form.page}</option>}
                </select>
              )}
              {form.linkKind === 'web' && (
                <div className="space-y-2">
                  <input type="url" value={form.web} onChange={(e) => setForm((f) => ({ ...f, web: e.target.value }))} placeholder="https://forms.gle/… or https://www.rajalakshmi.org/…" className="input w-full" />
                  <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.open_in_new_tab} onChange={(e) => setForm((f) => ({ ...f, open_in_new_tab: e.target.checked }))} className="h-4 w-4" /> Open in a new tab (students can come back to REC Food easily)</label>
                </div>
              )}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm font-medium">Show from
                <input type="datetime-local" value={form.starts_at} onChange={(e) => setForm((f) => ({ ...f, starts_at: e.target.value }))} className="input mt-1 w-full" />
              </label>
              <label className="block text-sm font-medium">Hide after
                <input type="datetime-local" value={form.ends_at} onChange={(e) => setForm((f) => ({ ...f, ends_at: e.target.value }))} className="input mt-1 w-full" />
              </label>
            </div>
            <label className="flex items-center gap-2 text-sm font-medium"><input type="checkbox" checked={form.is_active} onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))} className="h-4 w-4" /> Show this banner</label>

            <div className="rounded-lg border border-border">
              <button type="button" onClick={() => setShowAdvanced((v) => !v)} className="flex w-full items-center justify-between px-3 py-2 text-sm font-medium">
                Advanced options <ChevronDown size={16} className={showAdvanced ? 'rotate-180' : ''} />
              </button>
              {showAdvanced && (
                <div className="space-y-3 border-t border-border p-3">
                  <label className="block text-sm font-medium">Position number <span className="font-normal text-muted-foreground">(smaller shows first; dragging in the list sets this for you)</span>
                    <input type="number" step="1" value={form.sort_order} onChange={(e) => setForm((f) => ({ ...f, sort_order: e.target.value }))} placeholder="Automatic" className="input mt-1 w-full" />
                  </label>
                  <label className="block text-sm font-medium">Custom app path <span className="font-normal text-muted-foreground">(any page of REC Food, e.g. /order/… or /shop/…?x=1)</span>
                    <input value={form.linkKind === 'page' ? form.page : ''} onChange={(e) => setForm((f) => ({ ...f, linkKind: 'page', page: e.target.value.startsWith('/') ? e.target.value : '/' + e.target.value }))} placeholder="/…" className="input mt-1 w-full font-mono" />
                  </label>
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={saving} className="btn-primary">{saving ? 'Saving…' : editing ? 'Save changes' : 'Add banner'}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

/** Upload field that also checks the picture's shape against the recommended ratio. */
const ImageField: React.FC<{ label: string; hint: string; ratio: number; value: string; onChange: (v: string) => void; optional?: boolean }> = ({ label, hint, ratio, value, onChange, optional }) => {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [dims, setDims] = useState<{ w: number; h: number } | null>(null);
  useEffect(() => {
    if (!value) { setDims(null); return; }
    const img = new Image(); img.onload = () => setDims({ w: img.naturalWidth, h: img.naturalHeight }); img.src = getMediaUrl(value);
  }, [value]);
  const upload = async (file: File) => {
    if (file.size > 5 * 1024 * 1024) { toast.error('Picture is larger than 5 MB'); return; }
    setBusy(true);
    try {
      const fd = new FormData(); fd.append('image', file);
      const { data } = await api.post('/api/upload/single/', fd);
      onChange(data.filePath);
    } catch (err: any) { toast.error(err.response?.data?.error || 'Upload failed'); }
    finally { setBusy(false); }
  };
  const off = dims ? Math.abs(dims.w / dims.h - ratio) / ratio : 0;
  return (
    <div>
      <p className="text-sm font-medium">{label}</p>
      <p className="text-xs text-muted-foreground">{hint} · JPG, PNG or WebP · up to 5 MB</p>
      <div className="mt-1.5 flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => input.current?.click()} disabled={busy} className="btn-secondary inline-flex items-center gap-2">
          {busy ? <Loader2 size={15} className="animate-spin" /> : <Upload size={15} />} {value ? 'Replace picture' : 'Upload picture'}
        </button>
        {value && optional && <button type="button" onClick={() => onChange('')} className="text-xs text-red-600 hover:underline">Remove</button>}
        {dims && <span className={`text-xs ${off > 0.12 ? 'text-amber-700' : 'text-emerald-700'}`}>
          {dims.w} × {dims.h} px{off > 0.12 ? ` — not ${ratio} : 1, the edges will be cropped` : ' — good size'}{dims.w < ratio * 300 ? ' · low resolution, may look blurry' : ''}
        </span>}
      </div>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp,image/gif" className="hidden"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ''; }} />
    </div>
  );
};

const SizeGuide: React.FC = () => (
  <div className="card p-4 text-sm leading-relaxed">
    <p className="font-semibold text-foreground">How to make a good banner</p>
    <div className="mt-3 grid gap-4 sm:grid-cols-2">
      <div className="rounded-lg border border-border p-3">
        <p className="font-medium">Main picture — tablets & desktops</p>
        <div className="my-2 flex aspect-[3/1] items-center justify-center rounded-md border-2 border-dashed border-primary/40 bg-primary/5 text-xs text-muted-foreground">1500 × 500 px · 3 : 1</div>
        <p className="text-muted-foreground">Required. Shown full width above the search bar.</p>
      </div>
      <div className="rounded-lg border border-border p-3">
        <p className="font-medium">Phone picture — optional</p>
        <div className="my-2 flex aspect-[2/1] items-center justify-center rounded-md border-2 border-dashed border-primary/40 bg-primary/5 text-xs text-muted-foreground">1080 × 540 px · 2 : 1</div>
        <p className="text-muted-foreground">Taller, so text stays big on phones. Without it, phones show the middle of the main picture.</p>
      </div>
    </div>
    <ul className="mt-3 list-disc space-y-1 pl-5 text-muted-foreground">
      <li><b className="text-foreground">Keep words and faces in the middle 80%</b> — the edges may be cropped on some screens.</li>
      <li>Big, short text (5–8 words). Students glance at it for 5 seconds before the next slide.</li>
      <li>JPG for photos (aim for 150–400 KB), PNG for flat graphics. Max 5 MB.</li>
      <li>Up to 10 live banners are shown; 3–5 works best. Use “Show from / Hide after” for event dates.</li>
      <li>Links: a shop, an app page, or any website (Google Form, club page). Websites can open in a new tab.</li>
    </ul>
  </div>
);

export default BannersPage;
