import React, { useState } from 'react';
import { ArrowDown, ArrowUp, ChefHat, Plus, RotateCcw, Trash2 } from 'lucide-react';
import { DEFAULT_ORDER_STAGES, STAGE_ICONS, stageIcon, type OrderStage } from '../lib/orderStages';
import { cn } from '../lib/utils';

interface Props {
  enabled: boolean;
  stages: OrderStage[];
  onChange: (enabled: boolean, stages: OrderStage[]) => void;
}

const MAX_STAGES = 10;

/**
 * "Made-to-order" switch + editable list of status steps for a shop.
 * Turning it on fills in the usual steps (accepted -> cooking -> ready); the admin can
 * rename, pick an icon, reorder, delete or add steps.
 */
const OrderStageEditor: React.FC<Props> = ({ enabled, stages, onChange }) => {
  const [pickerFor, setPickerFor] = useState<number | null>(null);

  const toggle = () => {
    const next = !enabled;
    onChange(next, next && stages.length === 0 ? DEFAULT_ORDER_STAGES.map((s) => ({ ...s })) : stages);
    setPickerFor(null);
  };
  const update = (i: number, patch: Partial<OrderStage>) =>
    onChange(enabled, stages.map((s, idx) => (idx === i ? { ...s, ...patch } : s)));
  const move = (i: number, dir: -1 | 1) => {
    const j = i + dir;
    if (j < 0 || j >= stages.length) return;
    const copy = [...stages];
    [copy[i], copy[j]] = [copy[j], copy[i]];
    onChange(enabled, copy);
    setPickerFor(null);
  };
  const remove = (i: number) => {
    onChange(enabled, stages.filter((_, idx) => idx !== i));
    setPickerFor(null);
  };
  const add = () => {
    if (stages.length >= MAX_STAGES) return;
    onChange(enabled, [...stages, { label: '', icon: 'check-circle' }]);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-base leading-6 font-semibold flex items-center">
            <ChefHat size={20} className="mr-2 text-primary" />
            Made-to-order shop
          </h2>
          <p className="text-sm text-muted-foreground mt-1">
            Turn on if food is prepared after the order is placed. The shop then updates each
            order step by step, and the student sees the progress live.
          </p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={enabled}
          aria-label="Made-to-order shop"
          onClick={toggle}
          className={cn(
            'relative inline-flex h-6 w-11 shrink-0 items-center rounded-full p-0 transition-colors',
            enabled ? 'bg-primary' : 'bg-muted-foreground/30',
          )}
        >
          <span
            className={cn(
              'inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform',
              enabled ? 'translate-x-5' : 'translate-x-0.5',
            )}
          />
        </button>
      </div>

      {enabled && (
        <div className="rounded-lg border border-border bg-muted/30 p-3 sm:p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-foreground">Order status steps</p>
            <button
              type="button"
              onClick={() => { onChange(enabled, DEFAULT_ORDER_STAGES.map((s) => ({ ...s }))); setPickerFor(null); }}
              className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
            >
              <RotateCcw size={12} /> Reset to default
            </button>
          </div>

          <ol className="space-y-2">
            {stages.map((stage, i) => {
              const Icon = stageIcon(stage.icon);
              return (
                <li key={i} className="rounded-lg border border-border bg-card p-2">
                  <div className="flex items-center gap-2">
                    <span className="w-5 text-center text-xs font-semibold text-muted-foreground">{i + 1}</span>
                    <button
                      type="button"
                      onClick={() => setPickerFor(pickerFor === i ? null : i)}
                      aria-label={`Choose icon for step ${i + 1}`}
                      className={cn(
                        'flex h-9 w-9 shrink-0 items-center justify-center p-0 rounded-md border border-border bg-background hover:bg-muted',
                        pickerFor === i && 'ring-2 ring-primary/30',
                      )}
                    >
                      <Icon size={18} className="text-foreground" />
                    </button>
                    <input
                      type="text"
                      value={stage.label}
                      maxLength={40}
                      onChange={(e) => update(i, { label: e.target.value })}
                      placeholder="e.g. Packing your order"
                      className="input h-9 flex-1 min-w-0"
                      aria-label={`Name of step ${i + 1}`}
                    />
                    <button type="button" onClick={() => move(i, -1)} disabled={i === 0}
                      className="h-9 w-8 shrink-0 p-0 flex items-center justify-center rounded-md text-muted-foreground hover:bg-muted disabled:opacity-30"
                      aria-label="Move up"><ArrowUp size={15} /></button>
                    <button type="button" onClick={() => move(i, 1)} disabled={i === stages.length - 1}
                      className="h-9 w-8 shrink-0 p-0 flex items-center justify-center rounded-md text-muted-foreground hover:bg-muted disabled:opacity-30"
                      aria-label="Move down"><ArrowDown size={15} /></button>
                    <button type="button" onClick={() => remove(i)}
                      className="h-9 w-8 shrink-0 p-0 flex items-center justify-center rounded-md text-red-600 hover:bg-red-50"
                      aria-label="Delete step"><Trash2 size={15} /></button>
                  </div>
                  {pickerFor === i && (
                    <div className="mt-2 grid grid-cols-6 sm:grid-cols-11 gap-1 border-t border-border pt-2">
                      {STAGE_ICONS.map(({ key, label, Icon: Opt }) => (
                        <button
                          key={key}
                          type="button"
                          title={label}
                          aria-label={label}
                          onClick={() => { update(i, { icon: key }); setPickerFor(null); }}
                          className={cn(
                            'flex h-9 items-center justify-center p-0 rounded-md hover:bg-muted',
                            stage.icon === key && 'bg-primary/10 text-primary',
                          )}
                        >
                          <Opt size={17} />
                        </button>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>

          {stages.length === 0 && (
            <p className="text-sm text-red-600">Add at least one step, or turn made-to-order off.</p>
          )}

          <button
            type="button"
            onClick={add}
            disabled={stages.length >= MAX_STAGES}
            className="inline-flex items-center gap-1.5 rounded-md border border-dashed border-border px-3 h-9 text-sm font-medium text-foreground hover:bg-muted disabled:opacity-40"
          >
            <Plus size={15} /> Add status step
          </button>
          <p className="text-xs text-muted-foreground">
            Students see: Order placed → {stages.map((s) => s.label || '…').join(' → ')} → Picked up
          </p>
        </div>
      )}
    </div>
  );
};

export default OrderStageEditor;
