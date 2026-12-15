import React, { useEffect, useState } from 'react';
import { ChefHat, ShoppingBag } from 'lucide-react';
import api from '../api';
import { cn } from '../lib/utils';

interface Props {
  shopId?: string | null;
  value: boolean;
  onChange: (madeToOrder: boolean) => void;
}

/**
 * Item type for products of made-to-order shops:
 *  - Ready item: normal flow (order, then collect)
 *  - Made to order: cooked after ordering; the order goes through the shop's status steps.
 * Renders nothing when the shop has made-to-order switched off.
 */
const ItemTypeChoice: React.FC<Props> = ({ shopId, value, onChange }) => {
  const [stages, setStages] = useState<{ label: string }[] | null>(null);

  useEffect(() => {
    if (!shopId) return;
    let alive = true;
    api.get(`/api/shops/${shopId}/`)
      .then(({ data }) => { if (alive) setStages(data.order_flow_enabled ? (data.order_flow_stages || []) : null); })
      .catch(() => { if (alive) setStages(null); });
    return () => { alive = false; };
  }, [shopId]);

  if (!stages) return null;

  const options = [
    { madeToOrder: false, Icon: ShoppingBag, title: 'Ready item', desc: 'Already prepared. Normal flow: order, then collect.' },
    { madeToOrder: true, Icon: ChefHat, title: 'Made to order', desc: 'Cooked after the order. Student sees the status steps live.' },
  ];

  return (
    <div>
      <label className="block text-sm font-medium text-[var(--secondary-text)] mb-1">Item type *</label>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="radiogroup" aria-label="Item type">
        {options.map(({ madeToOrder, Icon, title, desc }) => {
          const selected = value === madeToOrder;
          return (
            <button
              key={title}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => onChange(madeToOrder)}
              className={cn(
                'flex items-start gap-3 rounded-lg border p-3 text-left transition-colors',
                selected ? 'border-primary bg-primary/5 ring-1 ring-primary' : 'border-border bg-background hover:bg-muted',
              )}
            >
              <span className={cn('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md',
                selected ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground')}>
                <Icon size={16} />
              </span>
              <span>
                <span className="block text-sm font-semibold text-foreground">{title}</span>
                <span className="block text-xs text-muted-foreground">{desc}</span>
              </span>
            </button>
          );
        })}
      </div>
      {value && stages.length > 0 && (
        <p className="text-xs text-muted-foreground mt-1.5">
          Steps: Order placed → {stages.map((s) => s.label).join(' → ')} → Picked up
        </p>
      )}
    </div>
  );
};

export default ItemTypeChoice;
