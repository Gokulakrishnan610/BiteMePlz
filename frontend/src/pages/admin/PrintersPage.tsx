import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Copy, KeyRound, Link2Off, Loader2, Monitor, Pencil, Plus, Power, Printer, RefreshCw, Trash2, Wifi, X } from 'lucide-react';
import { toast } from 'sonner';
import api from '../../api';

interface Station {
  id: string; name: string; location: string; kind: 'kiosk' | 'network'; host: string; port: number; paper_width: number;
  is_active: boolean; sort_order: number; online: boolean; paired: boolean; pairing_code: string; pairing_expires_at: string | null;
  last_seen_at: string | null; last_error: string;
}
interface Job {
  id: string; kind: string; status: string; error: string; station: { id: string; name: string }; order_id: string | null;
  requested_by: string | null; created_at: string; finished_at: string | null;
}
interface Form { name: string; location: string; kind: 'kiosk' | 'network'; host: string; port: string; paper_width: string; sort_order: string }
const EMPTY: Form = { name: '', location: '', kind: 'kiosk', host: '', port: '9100', paper_width: '58', sort_order: '0' };
const errText = (d: any) => (d && typeof d === 'object' ? (Object.values(d).flat().find(Boolean) as string) : '') || '';
const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—');
const JOB_BADGE: Record<string, string> = {
  done: 'bg-emerald-50 text-emerald-700', failed: 'bg-red-50 text-red-700', queued: 'bg-amber-50 text-amber-700', sending: 'bg-blue-50 text-blue-700',
};
const JOB_TEXT: Record<string, string> = { done: 'Printed', failed: 'Failed', queued: 'Waiting', sending: 'Printing' };
const KIND_TEXT: Record<string, string> = { bill: 'Student bill', reprint: 'Reprint', test: 'Test' };

/** Admin: thermal printers and kiosks where students print their one-time paper bill. */
const PrintersPage: React.FC = () => {
  const [stations, setStations] = useState<Station[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Station | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [reprint, setReprint] = useState({ order: '', station: '' });

  const load = useCallback(async () => {
    try {
      const [s, j] = await Promise.all([api.get('/api/print-stations/'), api.get('/api/print-stations/jobs/')]);
      setStations(Array.isArray(s.data) ? s.data : s.data.results || []);
      setJobs(Array.isArray(j.data) ? j.data : []);
    } catch {
      toast.error('Could not load printers');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const t = window.setInterval(load, 10000);
    return () => window.clearInterval(t);
  }, [load]);

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const openNew = () => { setEditing(null); setForm(EMPTY); setOpen(true); };
  const openEdit = (s: Station) => {
    setEditing(s);
    setForm({ name: s.name, location: s.location, kind: s.kind, host: s.host, port: String(s.port), paper_width: String(s.paper_width), sort_order: String(s.sort_order) });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    const body = { ...form, port: Number(form.port) || 9100, paper_width: Number(form.paper_width), sort_order: Number(form.sort_order) || 0 };
    try {
      if (editing) await api.patch(`/api/print-stations/${editing.id}/`, body);
      else await api.post('/api/print-stations/', body);
      toast.success(editing ? 'Printer updated' : 'Printer added');
      setOpen(false);
      load();
    } catch (err: any) {
      toast.error(errText(err.response?.data) || 'Could not save');
    } finally {
      setSaving(false);
    }
  };

  const act = async (s: Station, what: 'pair' | 'unpair' | 'test' | 'toggle' | 'delete') => {
    if (what === 'delete' && !window.confirm(`Delete "${s.name}"? Its print history is deleted too.`)) return;
    if (what === 'unpair' && !window.confirm(`Disconnect the kiosk from "${s.name}"? It must be paired again.`)) return;
    setBusy(s.id + what);
    try {
      if (what === 'delete') await api.delete(`/api/print-stations/${s.id}/`);
      else if (what === 'toggle') await api.patch(`/api/print-stations/${s.id}/`, { is_active: !s.is_active });
      else await api.post(`/api/print-stations/${s.id}/${what}/`);
      if (what === 'test') toast.success('Test page sent. Check the printer.');
      load();
    } catch (err: any) {
      toast.error(err.response?.data?.error || errText(err.response?.data) || 'Something went wrong');
    } finally {
      setBusy(null);
    }
  };

  const doReprint = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/api/print-stations/reprint/', reprint);
      toast.success('Reprint sent (marked DUPLICATE on the paper)');
      setReprint((r) => ({ ...r, order: '' }));
      load();
    } catch (err: any) {
      toast.error(err.response?.data?.error || 'Could not reprint');
    }
  };

  const stationUrl = `${window.location.origin}/print-station`;
  const copy = (t: string) => navigator.clipboard?.writeText(t).then(() => toast.success('Copied'));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">Printers</h1>
          <p className="page-subtitle">Thermal printers and kiosks where students print a one-time paper bill instead of showing their order at the counter.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={load} className="btn-secondary inline-flex items-center gap-2"><RefreshCw size={15} /> Refresh</button>
          <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> Add printer</button>
        </div>
      </div>

      <div className="card p-4 text-sm text-muted-foreground space-y-1.5">
        <p className="font-medium text-foreground">How it works</p>
        <p><b>Kiosk</b> (e.g. the POSiTEASY machines): add it here, press <b>Pair kiosk</b>, open <button onClick={() => copy(stationUrl)} className="!p-0 font-mono text-primary underline">{stationUrl}</button> in Chrome on the kiosk and type the 6-digit code. Keep that page open.</p>
        <p><b>Network printer</b> (Ethernet thermal printer): give it a fixed IP on the college network and enter it here (port is usually 9100).</p>
        <p>Students only see printers that are <b>online</b>. After a bill prints, that order counts as handed over: the paper is the proof, and there is no expiry refund.</p>
      </div>

      {loading ? (
        <div className="card p-10 text-center text-muted-foreground">Loading…</div>
      ) : stations.length === 0 ? (
        <div className="card empty-state">
          <Printer size={44} className="empty-state-icon" />
          <h3 className="empty-state-title">No printers yet</h3>
          <p className="empty-state-desc mb-5">Add a kiosk or a network printer, e.g. "Main Block Printer 1".</p>
          <button onClick={openNew} className="btn-primary inline-flex items-center gap-2"><Plus size={16} /> Add first printer</button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {stations.map((s) => (
            <div key={s.id} className="card p-4 flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex min-w-0 items-start gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-muted">
                    {s.kind === 'kiosk' ? <Monitor size={18} /> : <Wifi size={18} />}
                  </div>
                  <div className="min-w-0">
                    <p className="font-semibold text-foreground truncate">{s.name}</p>
                    <p className="text-sm text-muted-foreground truncate">{s.location || (s.kind === 'kiosk' ? 'Kiosk' : 'Network printer')}</p>
                  </div>
                </div>
                <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${!s.is_active ? 'bg-muted text-muted-foreground' : s.online ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>
                  {!s.is_active ? 'Off' : s.online ? 'Online' : 'Offline'}
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 text-xs">
                <span className="rounded-md bg-muted px-2 py-0.5">{s.kind === 'kiosk' ? 'Kiosk (USB printer)' : `IP ${s.host}:${s.port}`}</span>
                <span className="rounded-md bg-muted px-2 py-0.5">{s.paper_width} mm paper</span>
                {s.kind === 'kiosk' && <span className="rounded-md bg-muted px-2 py-0.5">{s.paired ? `Last seen ${when(s.last_seen_at)}` : 'Not paired'}</span>}
              </div>
              {s.last_error && <p className="rounded-md bg-red-50 px-2 py-1 text-xs text-red-700">Last problem: {s.last_error}</p>}
              {s.pairing_code && (
                <div className="rounded-lg border border-dashed border-primary/40 bg-primary/5 p-3 text-center">
                  <p className="text-xs text-muted-foreground">Type this on the kiosk's print-station page (valid 10 min)</p>
                  <p className="mt-1 font-mono text-3xl font-bold tracking-[0.3em] text-foreground">{s.pairing_code}</p>
                </div>
              )}
              <div className="mt-auto flex flex-wrap gap-2 border-t border-border pt-3">
                {s.kind === 'kiosk' && (
                  <button onClick={() => act(s, 'pair')} disabled={!!busy} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary/10 px-3 text-xs font-medium text-primary hover:bg-primary/15">
                    <KeyRound size={13} /> {s.paired ? 'Re-pair' : 'Pair kiosk'}
                  </button>
                )}
                <button onClick={() => act(s, 'test')} disabled={!!busy || !s.online} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80 disabled:opacity-50">
                  {busy === s.id + 'test' ? <Loader2 size={13} className="animate-spin" /> : <Printer size={13} />} Test print
                </button>
                <button onClick={() => openEdit(s)} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Pencil size={13} /> Edit</button>
                <button onClick={() => act(s, 'toggle')} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Power size={13} /> {s.is_active ? 'Turn off' : 'Turn on'}</button>
                {s.kind === 'kiosk' && s.paired && (
                  <button onClick={() => act(s, 'unpair')} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-muted px-3 text-xs font-medium hover:bg-muted/80"><Link2Off size={13} /> Unpair</button>
                )}
                <button onClick={() => act(s, 'delete')} className="ml-auto inline-flex h-8 items-center gap-1.5 rounded-md bg-red-50 px-3 text-xs font-medium text-red-600 hover:bg-red-100"><Trash2 size={13} /> Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {stations.length > 0 && (
        <form onSubmit={doReprint} className="card p-4 flex flex-wrap items-end gap-3">
          <div className="w-full">
            <p className="font-medium">Reprint a bill</p>
            <p className="text-sm text-muted-foreground">For a paper jam or a torn bill. Prints "DUPLICATE" and is recorded below.</p>
          </div>
          <label className="text-sm font-medium">Order number
            <input required value={reprint.order} onChange={(e) => setReprint((r) => ({ ...r, order: e.target.value }))} placeholder="20261216-0042" className="input mt-1 w-48 font-mono" />
          </label>
          <label className="text-sm font-medium">Printer
            <select required value={reprint.station} onChange={(e) => setReprint((r) => ({ ...r, station: e.target.value }))} className="input mt-1 w-56">
              <option value="">Choose…</option>
              {stations.filter((s) => s.is_active).map((s) => <option key={s.id} value={s.id}>{s.name}{s.online ? '' : ' (offline)'}</option>)}
            </select>
          </label>
          <button className="btn-secondary inline-flex items-center gap-2"><Copy size={15} /> Reprint</button>
        </form>
      )}

      <div className="card overflow-hidden">
        <div className="border-b border-border p-4">
          <p className="font-medium">Print history</p>
          <p className="text-sm text-muted-foreground">Last 100 print jobs on all printers.</p>
        </div>
        {jobs.length === 0 ? (
          <p className="p-6 text-center text-sm text-muted-foreground">Nothing printed yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
                <tr><th className="px-4 py-2">Time</th><th className="px-4 py-2">Printer</th><th className="px-4 py-2">Type</th><th className="px-4 py-2">Order</th><th className="px-4 py-2">By</th><th className="px-4 py-2">Result</th></tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id} className="border-t border-border">
                    <td className="px-4 py-2 whitespace-nowrap">{when(j.created_at)}</td>
                    <td className="px-4 py-2">{j.station.name}</td>
                    <td className="px-4 py-2">{KIND_TEXT[j.kind] || j.kind}</td>
                    <td className="px-4 py-2 font-mono text-xs">{j.order_id || '—'}</td>
                    <td className="px-4 py-2">{j.requested_by || '—'}</td>
                    <td className="px-4 py-2">
                      <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${JOB_BADGE[j.status] || ''}`}>
                        {j.status === 'done' && <CheckCircle2 size={12} />}{JOB_TEXT[j.status] || j.status}
                      </span>
                      {j.error && <span className="ml-2 text-xs text-red-600">{j.error}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {open && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 p-0 sm:p-4" onClick={() => !saving && setOpen(false)}>
          <form onSubmit={save} onClick={(e) => e.stopPropagation()} className="w-full sm:max-w-lg max-h-[92vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl bg-card p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">{editing ? 'Edit printer' : 'Add printer'}</h2>
              <button type="button" onClick={() => setOpen(false)} className="rounded-md p-1.5 hover:bg-muted" aria-label="Close"><X size={18} /></button>
            </div>
            <label className="block text-sm font-medium">Name students will see *
              <input required maxLength={60} value={form.name} onChange={set('name')} placeholder="e.g. Main Block Printer 1" className="input mt-1 w-full" />
            </label>
            <label className="block text-sm font-medium">Where is it?
              <input maxLength={120} value={form.location} onChange={set('location')} placeholder="e.g. Ground floor, near the canteen entrance" className="input mt-1 w-full" />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm font-medium">Type
                <select value={form.kind} onChange={set('kind')} disabled={!!editing} className="input mt-1 w-full">
                  <option value="kiosk">Kiosk (USB printer)</option>
                  <option value="network">Network printer (IP)</option>
                </select>
              </label>
              <label className="block text-sm font-medium">Paper width
                <select value={form.paper_width} onChange={set('paper_width')} className="input mt-1 w-full">
                  <option value="58">58 mm (small)</option>
                  <option value="80">80 mm (wide)</option>
                </select>
              </label>
            </div>
            {form.kind === 'network' && (
              <div className="grid grid-cols-3 gap-3">
                <label className="col-span-2 block text-sm font-medium">IP address *
                  <input required value={form.host} onChange={set('host')} placeholder="172.16.20.15" className="input mt-1 w-full font-mono" />
                </label>
                <label className="block text-sm font-medium">Port
                  <input type="number" min="1" max="65535" value={form.port} onChange={set('port')} className="input mt-1 w-full font-mono" />
                </label>
              </div>
            )}
            <label className="block text-sm font-medium">Order in the list
              <input type="number" value={form.sort_order} onChange={set('sort_order')} className="input mt-1 w-32" />
              <span className="mt-1 block text-xs font-normal text-muted-foreground">Smaller numbers appear first for students.</span>
            </label>
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
              <button disabled={saving} className="btn-primary inline-flex items-center gap-2">{saving && <Loader2 size={15} className="animate-spin" />} {editing ? 'Save' : 'Add printer'}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default PrintersPage;
