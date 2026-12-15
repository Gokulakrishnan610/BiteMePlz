import React, { useState } from 'react';
import { ChevronRight, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import api from '../api';
import { stageIcon, type OrderStage } from '../lib/orderStages';

interface Props {
  orderId: string;
  stages: OrderStage[];
  current: string;
  onUpdated: (stage: string) => void;
}

/** Shop staff: show an order's current step and move it to the next (or any) step. */
const OrderStageControl: React.FC<Props> = ({ orderId, stages, current, onUpdated }) => {
  const [busy, setBusy] = useState(false);
  const idx = stages.findIndex((s) => s.key === current);
  const now = idx >= 0 ? stages[idx] : null;
  const next = stages[idx + 1];
  const NowIcon = stageIcon(now?.icon);

  const setStage = async (key: string) => {
    setBusy(true);
    try {
      await api.post(`/api/orders/${orderId}/set_stage/`, { stage: key });
      onUpdated(key);
      const label = stages.find((s) => s.key === key)?.label || 'Order placed';
      toast.success(`Status: ${label}`);
    } catch (error: any) {
      toast.error(error.response?.data?.error || 'Could not update the status');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-1.5 min-w-[11rem]">
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-foreground">
        <NowIcon size={14} className="text-primary" />
        {now ? now.label : 'Order placed'}
      </span>
      <div className="flex items-center gap-1.5">
        {next && (
          <button
            type="button"
            disabled={busy}
            onClick={() => setStage(next.key || '')}
            className="inline-flex items-center gap-1 rounded-md bg-primary px-2.5 h-8 text-xs font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
          >
            {busy ? <Loader2 size={13} className="animate-spin" /> : <ChevronRight size={13} />}
            {next.label}
          </button>
        )}
        <select
          aria-label="Set status"
          value={current}
          disabled={busy}
          onChange={(e) => setStage(e.target.value)}
          className="h-8 rounded-md border border-border bg-background px-1.5 text-xs text-muted-foreground"
        >
          <option value="">Order placed</option>
          {stages.map((s) => (
            <option key={s.key} value={s.key}>{s.label}</option>
          ))}
        </select>
      </div>
    </div>
  );
};

export default OrderStageControl;
