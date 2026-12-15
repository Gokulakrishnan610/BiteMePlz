import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Search, X } from 'lucide-react';

export interface SelectOption {
  value: string;
  label: string;
  group?: string;
  hint?: string;
}

interface Props {
  id?: string;
  name?: string;
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  disabled?: boolean;
  error?: boolean;
  /** Show the search box (default: when there are more than 6 options). */
  searchable?: boolean;
}

/**
 * Dropdown with search, in the app's purple style.
 * Desktop: opens under the field. Phones: opens as a bottom sheet (like food-app pickers).
 * Keyboard: arrows to move, Enter to pick, Esc to close.
 */
const SearchableSelect: React.FC<Props> = ({
  id, name, value, options, onChange, placeholder = 'Select', searchPlaceholder = 'Search…',
  disabled, error, searchable,
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const listId = useId();
  const showSearch = searchable ?? options.length > 6;
  const selected = options.find((o) => o.value === value);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    const words = q.split(/\s+/);
    return options.filter((o) => {
      const hay = `${o.label} ${o.value} ${o.group || ''} ${o.hint || ''}`.toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  }, [options, query]);

  useEffect(() => {
    if (!open) return;
    setQuery('');
    const i = Math.max(0, options.findIndex((o) => o.value === value));
    setActive(i);
    const t = window.setTimeout(() => {
      if (showSearch && window.matchMedia('(min-width: 640px)').matches) searchRef.current?.focus();
      listRef.current?.querySelector<HTMLElement>(`[data-index="${i}"]`)?.scrollIntoView({ block: 'nearest' });
    }, 30);
    const onDoc = (e: MouseEvent | TouchEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('touchstart', onDoc);
    return () => {
      window.clearTimeout(t);
      document.removeEventListener('mousedown', onDoc);
      document.removeEventListener('touchstart', onDoc);
    };
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  // Lock page scroll while the phone bottom sheet is open
  useEffect(() => {
    if (!open || window.matchMedia('(min-width: 640px)').matches) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = prev; };
  }, [open]);

  useEffect(() => { setActive(0); }, [query]);

  const pick = (o: SelectOption) => {
    onChange(o.value);
    setOpen(false);
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (!open) {
      if (['ArrowDown', 'Enter', ' '].includes(e.key)) { e.preventDefault(); setOpen(true); }
      return;
    }
    if (e.key === 'Escape') { e.preventDefault(); setOpen(false); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, filtered.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); if (filtered[active]) pick(filtered[active]); }
  };

  useEffect(() => {
    listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [active]);

  let lastGroup: string | undefined;

  return (
    <div ref={rootRef} className="relative" onKeyDown={onKey}>
      {name && <input type="hidden" name={name} value={value} />}
      <button
        id={id}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
        className={`w-full flex items-center justify-between gap-2 px-4 py-3 bg-white border rounded-lg text-left transition-colors focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-purple-500 disabled:opacity-60 ${
          error ? 'border-red-400' : open ? 'border-purple-500 ring-2 ring-purple-500/20' : 'border-gray-300 hover:border-gray-400'
        }`}
      >
        <span className={`truncate ${selected ? 'text-gray-900' : 'text-gray-400'}`}>
          {selected ? selected.label : placeholder}
        </span>
        <ChevronDown size={18} className={`shrink-0 text-gray-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <>
          {/* phone: dim background behind the bottom sheet */}
          <div className="fixed inset-0 z-40 bg-black/40 sm:hidden" onClick={() => setOpen(false)} />
          <div
            className="fixed inset-x-0 bottom-0 z-50 flex max-h-[75vh] flex-col rounded-t-2xl bg-white shadow-2xl
                       sm:absolute sm:inset-x-auto sm:bottom-auto sm:left-0 sm:top-full sm:mt-2 sm:max-h-80 sm:w-max sm:min-w-full sm:max-w-[24rem] sm:rounded-xl sm:border sm:border-gray-200"
          >
            <div className="flex items-center justify-between px-4 pt-3 pb-1 sm:hidden">
              <span className="mx-auto h-1.5 w-10 rounded-full bg-gray-300" />
            </div>
            <div className="flex items-center justify-between px-4 pb-2 sm:hidden">
              <p className="text-base font-semibold text-gray-900">{placeholder}</p>
              <button type="button" onClick={() => setOpen(false)} aria-label="Close" className="rounded-full p-1.5 text-gray-500 hover:bg-gray-100">
                <X size={18} />
              </button>
            </div>
            {showSearch && (
              <div className="px-3 pb-2 sm:pt-3">
                <div className="flex items-center gap-2 rounded-lg border border-gray-200 bg-gray-50 px-3 focus-within:border-purple-400 focus-within:bg-white">
                  <Search size={16} className="text-gray-400" />
                  <input
                    ref={searchRef}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={searchPlaceholder}
                    aria-label={searchPlaceholder}
                    className="h-10 min-w-0 flex-1 w-full !border-0 !bg-transparent !p-0 !shadow-none !ring-0 text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none"
                  />
                  {query && (
                    <button type="button" onClick={() => setQuery('')} aria-label="Clear search" className="text-gray-400 hover:text-gray-600">
                      <X size={14} />
                    </button>
                  )}
                </div>
              </div>
            )}
            <ul ref={listRef} id={listId} role="listbox" className="flex-1 overflow-y-auto overscroll-contain px-2 pb-3 sm:pb-2">
              {filtered.length === 0 && <li className="px-3 py-6 text-center text-sm text-gray-500">No matches for "{query}"</li>}
              {filtered.map((o, i) => {
                const header = o.group && o.group !== lastGroup ? o.group : null;
                lastGroup = o.group;
                const isSel = o.value === value;
                return (
                  <React.Fragment key={o.value}>
                    {header && (
                      <li role="presentation" className="sticky top-0 z-10 bg-white px-3 pb-1 pt-3 text-[11px] font-semibold uppercase tracking-wider text-purple-600">
                        {header}
                      </li>
                    )}
                    <li
                      role="option"
                      aria-selected={isSel}
                      data-index={i}
                      onMouseEnter={() => setActive(i)}
                      onClick={() => pick(o)}
                      className={`flex cursor-pointer items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-sm ${
                        i === active ? 'bg-purple-50' : ''
                      } ${isSel ? 'font-semibold text-purple-700' : 'text-gray-800'}`}
                    >
                      <span className="min-w-0">
                        <span className="block">{o.label}</span>
                        {o.hint && <span className="block text-xs font-normal text-gray-500">{o.hint}</span>}
                      </span>
                      {isSel && <Check size={16} className="shrink-0 text-purple-600" />}
                    </li>
                  </React.Fragment>
                );
              })}
            </ul>
          </div>
        </>
      )}
    </div>
  );
};

export default SearchableSelect;
