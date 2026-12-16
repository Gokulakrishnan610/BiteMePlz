import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Loader2, Maximize, Printer, Usb, WifiOff } from 'lucide-react';
import api from '../api';

/**
 * Kiosk print station. Open this page in Chrome on a kiosk with a USB thermal printer
 * (e.g. the POSiTEASY kiosks with a Gprinter GP-58). After pairing with a code from the
 * back office it waits for print jobs and prints students' one-time paper bills over WebUSB.
 * It only tells the server it is online while the printer is connected.
 */
const STORE = 'recfood.printStation.v1';
const usb: any = (navigator as any).usb;

interface Station { id: string; name: string; location: string; paper_width: number; is_active: boolean }
type Saved = { token: string; station: Station };

const base = () => (api.defaults.baseURL || '').replace(/\/$/, '');
const b64ToBytes = (b64: string) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));

function findOut(device: any): { iface: number; ep: number } | null {
  const cfg = device.configuration || device.configurations?.[0];
  for (const it of cfg?.interfaces || []) {
    for (const alt of it.alternates || []) {
      const out = (alt.endpoints || []).find((e: any) => e.direction === 'out' && e.type === 'bulk');
      if (out && (alt.interfaceClass === 7 || alt.interfaceClass === 255)) return { iface: it.interfaceNumber, ep: out.endpointNumber };
    }
  }
  return null;
}

async function printBytes(device: any, data: Uint8Array) {
  if (!device.opened) await device.open();
  if (device.configuration === null) await device.selectConfiguration(1);
  const t = findOut(device);
  if (!t) throw new Error('This USB device is not a printer.');
  try { await device.claimInterface(t.iface); } catch (e: any) { if (!/claimed/i.test(String(e?.message))) throw e; }
  for (let i = 0; i < data.length; i += 4096) {
    const res = await device.transferOut(t.ep, data.slice(i, i + 4096));
    if (res.status !== 'ok') throw new Error(`Printer answered "${res.status}"`);
  }
}

const PrintStationPage: React.FC = () => {
  const [saved, setSaved] = useState<Saved | null>(() => {
    try { return JSON.parse(localStorage.getItem(STORE) || 'null'); } catch { return null; }
  });
  const [code, setCode] = useState('');
  const [pairing, setPairing] = useState(false);
  const [error, setError] = useState('');
  const [device, setDevice] = useState<any>(null);
  const [net, setNet] = useState<'ok' | 'down'>('ok');
  const [printing, setPrinting] = useState(false);
  const [count, setCount] = useState(0);
  const [lastMsg, setLastMsg] = useState('');
  const deviceRef = useRef<any>(null);
  deviceRef.current = device;

  // ---- pairing
  const pair = async (e: React.FormEvent) => {
    e.preventDefault();
    setPairing(true); setError('');
    try {
      const r = await fetch(`${base()}/api/print-agent/pair/`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: code.trim() }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.error || 'Pairing failed');
      localStorage.setItem(STORE, JSON.stringify(d));
      setSaved(d); setCode('');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setPairing(false);
    }
  };

  // ---- USB printer: reuse a printer Chrome already allowed for this site
  useEffect(() => {
    if (!usb || !saved) return;
    const pick = async () => {
      const list = await usb.getDevices();
      const p = list.find((d: any) => findOut(d));
      if (p) setDevice(p);
    };
    pick();
    const onConnect = (ev: any) => { if (findOut(ev.device)) setDevice(ev.device); };
    const onDisconnect = (ev: any) => { if (ev.device === deviceRef.current) setDevice(null); };
    usb.addEventListener('connect', onConnect);
    usb.addEventListener('disconnect', onDisconnect);
    return () => { usb.removeEventListener('connect', onConnect); usb.removeEventListener('disconnect', onDisconnect); };
  }, [saved]);

  const choosePrinter = async () => {
    setError('');
    try {
      const d = await usb.requestDevice({ filters: [{ classCode: 7 }] }).catch(() => usb.requestDevice({ filters: [] }));
      if (!findOut(d)) throw new Error('That device is not a printer. Choose the printer (e.g. GP-58).');
      setDevice(d);
    } catch (err: any) {
      if (err?.name !== 'NotFoundError') setError(err.message || 'Could not connect the printer');
    }
  };

  // ---- keep the screen on
  useEffect(() => {
    let lock: any;
    const get = async () => { try { lock = await (navigator as any).wakeLock?.request('screen'); } catch { /* ignore */ } };
    get();
    const vis = () => document.visibilityState === 'visible' && get();
    document.addEventListener('visibilitychange', vis);
    return () => { document.removeEventListener('visibilitychange', vis); lock?.release?.(); };
  }, []);

  // ---- job loop (runs only while paired AND the printer is connected)
  const report = useCallback(async (jobId: string, ok: boolean, err = '') => {
    if (!saved) return;
    await fetch(`${base()}/api/print-agent/jobs/${jobId}/result/`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Station-Token': saved.token },
      body: JSON.stringify({ ok, error: err }),
    }).catch(() => {});
  }, [saved]);

  useEffect(() => {
    if (!saved || !device) return;
    let stop = false;
    const loop = async () => {
      while (!stop) {
        try {
          const r = await fetch(`${base()}/api/print-agent/next/?wait=15`, { headers: { 'X-Station-Token': saved.token }, cache: 'no-store' });
          if (r.status === 401) { localStorage.removeItem(STORE); setSaved(null); return; }
          if (!r.ok) throw new Error(String(r.status));
          setNet('ok');
          const d = await r.json();
          if (d.station) setSaved((s) => (s ? { ...s, station: d.station } : s));
          if (d.job) {
            setPrinting(true);
            try {
              await printBytes(deviceRef.current, b64ToBytes(d.job.data));
              await report(d.job.id, true);
              setCount((c) => c + 1);
              setLastMsg(`Printed at ${new Date().toLocaleTimeString('en-IN', { timeStyle: 'short' })}`);
            } catch (err: any) {
              await report(d.job.id, false, `Kiosk printer: ${err?.message || 'failed'}`);
              setLastMsg(`Last print failed: ${err?.message || 'error'}`);
            } finally {
              setPrinting(false);
            }
          }
        } catch {
          setNet('down');
          await new Promise((res) => setTimeout(res, 3000));
        }
      }
    };
    loop();
    return () => { stop = true; };
  }, [saved?.token, device, report]); // eslint-disable-line react-hooks/exhaustive-deps

  const fullscreen = () => document.documentElement.requestFullscreen?.().catch(() => {});

  // ---- screens
  if (!usb) {
    return (
      <Shell>
        <WifiOff size={48} className="mx-auto text-red-500" />
        <h1 className="mt-4 text-2xl font-bold">This browser can't use USB printers</h1>
        <p className="mt-2 text-gray-600">Open this page in Google Chrome on the kiosk (https address).</p>
      </Shell>
    );
  }

  if (!saved) {
    return (
      <Shell>
        <Printer size={48} className="mx-auto text-violet-700" />
        <h1 className="mt-4 text-2xl font-bold">Set up this print station</h1>
        <p className="mt-2 text-gray-600">In the REC Food back office go to <b>Printers</b>, add this kiosk and press <b>Pair kiosk</b>. Type the 6-digit code here.</p>
        <form onSubmit={pair} className="mx-auto mt-6 flex max-w-sm flex-col gap-3">
          <input inputMode="numeric" autoFocus maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            placeholder="000000" className="rounded-xl border-2 border-gray-300 px-4 py-3 text-center font-mono text-3xl tracking-[0.4em] focus:border-violet-600 focus:outline-none" />
          <button disabled={pairing || code.length !== 6} className="rounded-xl bg-violet-700 py-3 text-lg font-semibold text-white disabled:opacity-50">
            {pairing ? 'Pairing…' : 'Pair'}
          </button>
          {error && <p className="text-red-600">{error}</p>}
        </form>
      </Shell>
    );
  }

  return (
    <Shell>
      <div className="flex items-center justify-center gap-2 text-sm">
        <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-medium ${device && net === 'ok' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-700'}`}>
          <span className={`h-2 w-2 rounded-full ${device && net === 'ok' ? 'bg-emerald-500' : 'bg-red-500'}`} />
          {!device ? 'Printer not connected' : net === 'ok' ? 'Ready' : 'No internet - retrying'}
        </span>
        <button onClick={fullscreen} className="!p-1.5 rounded-full text-gray-500 hover:bg-gray-100" aria-label="Full screen"><Maximize size={16} /></button>
      </div>
      <p className="mt-8 text-sm uppercase tracking-[0.25em] text-violet-700">REC Food · Print station</p>
      <h1 className="mt-2 text-4xl font-extrabold text-gray-900">{saved.station.name}</h1>
      {saved.station.location && <p className="mt-1 text-lg text-gray-600">{saved.station.location}</p>}

      {!device ? (
        <div className="mt-8">
          <p className="text-gray-700">Connect the kiosk's printer once. Chrome remembers it.</p>
          <button onClick={choosePrinter} className="mt-4 inline-flex items-center gap-2 rounded-xl bg-violet-700 px-6 py-3 text-lg font-semibold text-white">
            <Usb size={20} /> Connect printer
          </button>
          {error && <p className="mt-3 text-red-600">{error}</p>}
        </div>
      ) : (
        <div className="mx-auto mt-8 max-w-md rounded-2xl bg-violet-50 p-6 text-left">
          <p className="text-lg font-semibold text-gray-900">Print your paper bill here</p>
          <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-gray-700">
            <li>Open your order in the REC Food app.</li>
            <li>Tap <b>Print paper bill</b>.</li>
            <li>Choose <b>{saved.station.name}</b> and confirm.</li>
            <li>Take the bill to the counter to collect your food.</li>
          </ol>
          <p className="mt-3 text-sm text-gray-500">Each order can be printed only once.</p>
        </div>
      )}

      <div className="mt-8 h-10 text-gray-600">
        {printing ? (
          <span className="inline-flex items-center gap-2 text-lg font-medium text-violet-700"><Loader2 className="animate-spin" /> Printing…</span>
        ) : lastMsg ? (
          <span className="inline-flex items-center gap-2"><CheckCircle2 size={18} className="text-emerald-600" /> {lastMsg} · {count} today</span>
        ) : null}
      </div>
      {!saved.station.is_active && <p className="text-amber-700">This printer is turned off in the back office.</p>}
    </Shell>
  );
};

const Shell: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="flex min-h-screen items-center justify-center bg-white p-6">
    <div className="w-full max-w-2xl text-center">{children}</div>
  </div>
);

export default PrintStationPage;
