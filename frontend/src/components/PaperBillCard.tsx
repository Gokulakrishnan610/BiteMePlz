import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, MapPin, Printer, X } from 'lucide-react';
import api from '../api';

interface Station { id: string; name: string; location: string; paper_width: number }
interface Props {
  orderId: string;              // order UUID
  orderNumber?: string;
  canPrint: boolean;            // paid, not collected, not expired
  printedAt?: string | null;
  printedAtStation?: string;
  onPrinted: () => void;        // reload the order
}

const time = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: true, timeZone: 'Asia/Kolkata' });

/** Student: print a one-time paper bill at a campus printer/kiosk instead of showing the order at the counter. */
const PaperBillCard: React.FC<Props> = ({ orderId, orderNumber, canPrint, printedAt, printedAtStation, onPrinted }) => {
  const [open, setOpen] = useState(false);
  const [stations, setStations] = useState<Station[] | null>(null);
  const [chosen, setChosen] = useState<Station | null>(null);
  const [phase, setPhase] = useState<'pick' | 'confirm' | 'printing' | 'failed'>('pick');
  const [error, setError] = useState('');
  const alive = useRef(true);
  useEffect(() => () => { alive.current = false; }, []);

  if (printedAt) {
    return (
      <div className="rounded-xl border-2 border-emerald-200 bg-emerald-50 p-4">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="mt-0.5 shrink-0 text-emerald-600" size={22} />
          <div>
            <p className="font-semibold text-emerald-900">Paper bill printed</p>
            <p className="mt-0.5 text-sm text-emerald-800">
              Printed {time(printedAt)}{printedAtStation ? ` at ${printedAtStation}` : ''}. <b>Use your paper bill</b> at the counter to collect your order.
            </p>
            <p className="mt-1 text-xs text-emerald-700">The paper is your proof. It can't be printed again, and there's no refund for a lost bill.</p>
          </div>
        </div>
      </div>
    );
  }
  if (!canPrint) return null;

  const openSheet = async () => {
    setOpen(true); setPhase('pick'); setChosen(null); setError(''); setStations(null);
    try {
      const { data } = await api.get('/api/print/available/');
      setStations(Array.isArray(data) ? data : []);
    } catch {
      setStations([]);
    }
  };

  const confirm = async () => {
    if (!chosen) return;
    setPhase('printing'); setError('');
    try {
      const { data: job } = await api.post('/api/print/bill/', { order: orderId, station: chosen.id });
      const started = Date.now();
      while (alive.current && Date.now() - started < 100000) {
        await new Promise((r) => setTimeout(r, 1500));
        const { data } = await api.get(`/api/print/jobs/${job.id}/`);
        if (data.status === 'done') { setOpen(false); onPrinted(); return; }
        if (data.status === 'failed') throw new Error(data.error || 'The printer could not print.');
      }
      throw new Error('The printer did not answer. Try again or choose another printer.');
    } catch (err: any) {
      if (!alive.current) return;
      setError(err.response?.data?.error || err.message || 'Printing failed');
      setPhase('failed');
    }
  };

  return (
    <>
      <div className="rounded-xl border border-violet-200 bg-violet-50/60 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <Printer className="mt-0.5 shrink-0 text-violet-700" size={22} />
            <div>
              <p className="font-semibold text-gray-900">Prefer a paper bill?</p>
              <p className="text-sm text-gray-600">Print it at a campus printer and hand it at the counter.</p>
            </div>
          </div>
          <button onClick={openSheet} className="inline-flex items-center gap-2 rounded-lg bg-violet-700 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-800">
            <Printer size={16} /> Print paper bill
          </button>
        </div>
      </div>

      {open && (
        <div className="fixed inset-0 z-[60] flex items-end justify-center bg-black/50 sm:items-center sm:p-4" onClick={() => phase !== 'printing' && setOpen(false)}>
          <div onClick={(e) => e.stopPropagation()} className="max-h-[90vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-2xl sm:max-w-md sm:rounded-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-gray-900">
                {phase === 'pick' ? 'Where will you print?' : phase === 'confirm' ? 'Confirm printing' : phase === 'printing' ? 'Printing…' : 'Could not print'}
              </h2>
              {phase !== 'printing' && (
                <button onClick={() => setOpen(false)} className="!p-1.5 rounded-md text-gray-500 hover:bg-gray-100" aria-label="Close"><X size={18} /></button>
              )}
            </div>

            {phase === 'pick' && (
              <div className="mt-4 space-y-2">
                {stations === null ? (
                  <div className="flex justify-center py-8 text-gray-500"><Loader2 className="animate-spin" /></div>
                ) : stations.length === 0 ? (
                  <p className="rounded-lg bg-gray-50 p-4 text-sm text-gray-600">No printer is online right now. Show your order number <b>#{orderNumber}</b> at the counter instead.</p>
                ) : (
                  stations.map((s) => (
                    <button key={s.id} onClick={() => { setChosen(s); setPhase('confirm'); }}
                      className="flex w-full items-center gap-3 rounded-xl border border-gray-200 !px-4 py-3 text-left hover:border-violet-400 hover:bg-violet-50">
                      <Printer size={20} className="shrink-0 text-violet-700" />
                      <span className="min-w-0">
                        <span className="block font-semibold text-gray-900">{s.name}</span>
                        {s.location && <span className="flex items-center gap-1 text-xs text-gray-500"><MapPin size={12} /> {s.location}</span>}
                      </span>
                      <span className="ml-auto h-2.5 w-2.5 shrink-0 rounded-full bg-emerald-500" title="Online" />
                    </button>
                  ))
                )}
              </div>
            )}

            {phase === 'confirm' && chosen && (
              <div className="mt-4 space-y-4">
                <div className="rounded-xl bg-violet-50 p-4 text-center">
                  <p className="text-sm text-gray-600">Your bill will print at</p>
                  <p className="text-xl font-bold text-gray-900">{chosen.name}</p>
                  {chosen.location && <p className="text-sm text-gray-600">{chosen.location}</p>}
                  <p className="mt-1 text-xs text-gray-500">Make sure you are at this printer.</p>
                </div>
                <div className="flex gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                  <AlertTriangle size={18} className="mt-0.5 shrink-0" />
                  <ul className="list-disc space-y-1 pl-4">
                    <li>You can print <b>only once</b>.</li>
                    <li>After printing, <b>use the paper bill</b> at the counter. Your order number won't be checked any more.</li>
                    <li>A lost bill can't be reprinted by you and isn't refunded.</li>
                  </ul>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => setPhase('pick')} className="flex-1 rounded-lg border border-gray-300 py-2.5 font-medium text-gray-700">Back</button>
                  <button onClick={confirm} className="flex-1 rounded-lg bg-violet-700 py-2.5 font-semibold text-white">Print now</button>
                </div>
              </div>
            )}

            {phase === 'printing' && (
              <div className="flex flex-col items-center py-8 text-center">
                <Loader2 size={36} className="animate-spin text-violet-700" />
                <p className="mt-3 font-medium text-gray-900">Sending to {chosen?.name}…</p>
                <p className="text-sm text-gray-500">Please wait at the printer.</p>
              </div>
            )}

            {phase === 'failed' && (
              <div className="mt-4 space-y-4">
                <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>
                <p className="text-sm text-gray-600">Nothing was charged and your order is unchanged. Try again, choose another printer, or show <b>#{orderNumber}</b> at the counter.</p>
                <div className="flex gap-2">
                  <button onClick={openSheet} className="flex-1 rounded-lg border border-gray-300 py-2.5 font-medium text-gray-700">Choose printer</button>
                  <button onClick={confirm} className="flex-1 rounded-lg bg-violet-700 py-2.5 font-semibold text-white">Try again</button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
};

export default PaperBillCard;
