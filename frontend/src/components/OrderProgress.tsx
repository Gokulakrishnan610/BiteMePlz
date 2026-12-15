import React from 'react';
import { CheckCircle2, Receipt, ShoppingBag } from 'lucide-react';
import { stageIcon, type OrderStage } from '../lib/orderStages';

interface Props {
  stages: OrderStage[];
  current: string;
  pickedUp: boolean;
  expired: boolean;
  history?: { key: string; at: string }[];
}

const timeOf = (iso?: string) =>
  iso ? new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true, timeZone: 'Asia/Kolkata' }) : '';

/** Student view of a made-to-order order: placed -> shop's steps -> picked up. Updates live. */
const OrderProgress: React.FC<Props> = ({ stages, current, pickedUp, expired, history = [] }) => {
  const steps = [
    { key: '__placed', label: 'Order placed', Icon: Receipt },
    ...stages.map((s) => ({ key: s.key || s.label, label: s.label, Icon: stageIcon(s.icon) })),
    { key: '__picked', label: 'Picked up', Icon: ShoppingBag },
  ];
  const currentIdx = pickedUp ? steps.length - 1 : Math.max(0, stages.findIndex((s) => s.key === current) + 1);
  const lastAt = (key: string) => [...history].reverse().find((h) => h.key === key)?.at;

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
      <h3 className="text-lg font-semibold text-gray-900 mb-4">Order Progress</h3>
      {expired && !pickedUp ? (
        <p className="text-sm text-red-600">This order has expired.</p>
      ) : (
        <ol className="relative">
          {steps.map((step, i) => {
            const done = i < currentIdx || (pickedUp && i === currentIdx);
            const active = i === currentIdx && !pickedUp;
            const Icon = done ? CheckCircle2 : step.Icon;
            const at = i > 0 && i < steps.length - 1 ? lastAt(step.key) : undefined;
            return (
              <li key={step.key} className="flex gap-3 pb-5 last:pb-0 relative">
                {i < steps.length - 1 && (
                  <span
                    aria-hidden
                    className={`absolute left-[17px] top-9 bottom-0 w-0.5 ${i < currentIdx ? 'bg-purple-500' : 'bg-gray-200'}`}
                  />
                )}
                <span
                  className={`relative z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 ${
                    done
                      ? 'bg-purple-600 border-purple-600 text-white'
                      : active
                        ? 'bg-purple-50 border-purple-600 text-purple-700 animate-pulse'
                        : 'bg-white border-gray-200 text-gray-400'
                  }`}
                >
                  <Icon size={17} />
                </span>
                <div className="pt-1.5 min-w-0">
                  <p className={`text-sm font-medium ${done || active ? 'text-gray-900' : 'text-gray-400'}`}>{step.label}</p>
                  {active && <p className="text-xs text-purple-700">Current status</p>}
                  {at && done && <p className="text-xs text-gray-500">{timeOf(at)}</p>}
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
};

export default OrderProgress;
