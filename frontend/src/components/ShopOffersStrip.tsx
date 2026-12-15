import React, { useEffect, useState } from 'react';
import { BadgePercent, Copy } from 'lucide-react';
import { toast } from 'sonner';
import api from '../api';

interface O { id: string; title: string; summary: string; code: string; automatic: boolean; usable: boolean; description: string }

/** "Deals for you" strip on the shop page: swipeable offer cards (hidden when the shop has none). */
const ShopOffersStrip: React.FC<{ shopId?: string }> = ({ shopId }) => {
  const [offers, setOffers] = useState<O[]>([]);
  useEffect(() => {
    if (!shopId) return;
    api.get(`/api/offers/available/?shop_id=${shopId}`)
      .then(({ data }) => setOffers((Array.isArray(data) ? data : []).filter((o: O) => o.usable)))
      .catch(() => setOffers([]));
  }, [shopId]);
  if (offers.length === 0) return null;

  const copy = async (code: string) => {
    try { await navigator.clipboard.writeText(code); toast.success(`${code} copied — apply it in your cart`); }
    catch { toast.info(`Use code ${code} in your cart`); }
  };

  return (
    <section aria-label="Deals for you" className="px-4 md:px-6 mb-4">
      <h2 className="mb-2 text-base font-bold text-gray-900">Deals for you</h2>
      <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-1 scrollbar-hide md:mx-0 md:px-0">
        {offers.map((o) => (
          <div key={o.id} className="flex min-w-[15rem] max-w-[18rem] snap-start items-center gap-3 rounded-2xl border border-purple-100 bg-gradient-to-br from-purple-50 to-white p-3 shadow-sm">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-purple-600 text-white"><BadgePercent size={22} /></span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-bold text-gray-900 truncate">{o.summary}</p>
              <p className="text-xs text-gray-600 truncate">{o.automatic ? 'Applied automatically at checkout' : o.description || o.title}</p>
              {o.code && (
                <button onClick={() => copy(o.code)} className="mt-1 inline-flex items-center gap-1 rounded-md border border-dashed border-purple-300 bg-white px-1.5 py-0.5 font-mono text-[11px] font-bold tracking-wider text-purple-700">
                  {o.code} <Copy size={11} />
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
};

export default ShopOffersStrip;
