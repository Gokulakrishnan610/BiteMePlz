import React, { useEffect, useMemo } from 'react';

interface Props {
  open: boolean;
  title?: string;
  subtitle?: string;
  saved?: number;
  onDone: () => void;
  durationMs?: number;
}

/** Full-screen "order placed" celebration: animated tick + confetti, then onDone(). */
const OrderSuccess: React.FC<Props> = ({ open, title = 'Order placed!', subtitle, saved, onDone, durationMs = 2200 }) => {
  useEffect(() => {
    if (!open) return;
    const t = window.setTimeout(onDone, durationMs);
    return () => window.clearTimeout(t);
  }, [open, onDone, durationMs]);

  const pieces = useMemo(
    () => Array.from({ length: 36 }, (_, i) => ({
      left: Math.random() * 100,
      delay: Math.random() * 0.4,
      dur: 1.4 + Math.random() * 1.1,
      size: 6 + Math.random() * 6,
      color: ['#7c3aed', '#a855f7', '#f59e0b', '#22c55e', '#ec4899', '#38bdf8'][i % 6],
      rot: Math.random() * 360,
    })),
    [open], // eslint-disable-line react-hooks/exhaustive-deps
  );

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-gradient-to-br from-purple-700 via-purple-600 to-indigo-700 text-white overflow-hidden" role="status" aria-live="polite" onClick={onDone}>
      <style>{`
        @keyframes rf-pop { 0% { transform: scale(.3); opacity: 0 } 60% { transform: scale(1.08); opacity: 1 } 100% { transform: scale(1) } }
        @keyframes rf-draw { to { stroke-dashoffset: 0 } }
        @keyframes rf-ring { 0% { transform: scale(.8); opacity: .6 } 100% { transform: scale(1.9); opacity: 0 } }
        @keyframes rf-fall { 0% { transform: translateY(-10vh) rotate(0) } 100% { transform: translateY(110vh) rotate(720deg) } }
        @keyframes rf-up { from { transform: translateY(12px); opacity: 0 } to { transform: none; opacity: 1 } }
        @media (prefers-reduced-motion: reduce) { .rf-anim { animation: none !important } }
      `}</style>
      {pieces.map((p, i) => (
        <span key={i} aria-hidden className="rf-anim absolute top-0 rounded-sm"
          style={{ left: `${p.left}%`, width: p.size, height: p.size * 0.45, background: p.color, transform: `rotate(${p.rot}deg)`,
            animation: `rf-fall ${p.dur}s ${p.delay}s ease-in forwards` }} />
      ))}
      <div className="relative flex flex-col items-center px-6 text-center">
        <div className="relative">
          <span aria-hidden className="rf-anim absolute inset-0 rounded-full bg-white/40" style={{ animation: 'rf-ring 1.2s .25s ease-out infinite' }} />
          <div className="rf-anim relative flex h-28 w-28 items-center justify-center rounded-full bg-white shadow-2xl" style={{ animation: 'rf-pop .5s ease-out both' }}>
            <svg viewBox="0 0 52 52" className="h-16 w-16" aria-hidden>
              <path d="M14 27 l8 8 l16 -18" fill="none" stroke="#16a34a" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"
                className="rf-anim" style={{ strokeDasharray: 48, strokeDashoffset: 48, animation: 'rf-draw .45s .4s ease-out forwards' }} />
            </svg>
          </div>
        </div>
        <h2 className="rf-anim mt-7 text-3xl font-extrabold tracking-tight !text-white" style={{ animation: 'rf-up .4s .55s both' }}>{title}</h2>
        {subtitle && <p className="rf-anim mt-2 text-purple-100" style={{ animation: 'rf-up .4s .7s both' }}>{subtitle}</p>}
        {saved && saved > 0 ? (
          <p className="rf-anim mt-4 rounded-full bg-white/15 px-4 py-1.5 text-sm font-semibold" style={{ animation: 'rf-up .4s .85s both' }}>
            🎉 You saved ₹{saved.toFixed(2)}
          </p>
        ) : null}
        <p className="rf-anim mt-8 text-xs text-purple-200" style={{ animation: 'rf-up .4s 1s both' }}>Opening your order…</p>
      </div>
    </div>
  );
};

export default OrderSuccess;
