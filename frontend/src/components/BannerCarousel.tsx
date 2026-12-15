import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import api from '../api';
import { getMediaUrl } from '../lib/utils';

export interface Slide {
  id: string; title: string; subtitle: string; image: string; mobile_image: string;
  link_url: string; open_in_new_tab: boolean;
}

const INTERVAL_MS = 5000;

/**
 * Home page promo slideshow. Phones: 2:1 picture, swipe. Tablets/desktop: 3:1 picture, arrows.
 * Auto-plays, pauses on hover / when the tab is hidden, honours "reduce motion".
 */
const BannerCarousel: React.FC<{ className?: string; slides?: Slide[]; preview?: boolean }> = ({ className = '', slides: given, preview }) => {
  const navigate = useNavigate();
  const [slides, setSlides] = useState<Slide[]>(given || []);
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const touch = useRef<{ x: number; y: number } | null>(null);
  const reduce = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  useEffect(() => {
    if (given) { setSlides(given); return; }
    api.get('/api/banners/live/').then(({ data }) => setSlides(Array.isArray(data) ? data : [])).catch(() => setSlides([]));
  }, [given]);

  const n = slides.length;
  const go = useCallback((to: number) => setI(((to % n) + n) % n), [n]);

  useEffect(() => {
    if (n < 2 || paused || reduce) return;
    const t = window.setInterval(() => { if (!document.hidden) setI((x) => (x + 1) % n); }, INTERVAL_MS);
    return () => window.clearInterval(t);
  }, [n, paused, reduce]);

  useEffect(() => { if (i >= n) setI(0); }, [n, i]);

  if (n === 0) return null;

  const open = (s: Slide) => {
    if (preview || !s.link_url) return;
    api.post(`/api/banners/${s.id}/click/`).catch(() => {});
    if (s.link_url.startsWith('/')) navigate(s.link_url);
    else if (s.open_in_new_tab) window.open(s.link_url, '_blank', 'noopener,noreferrer');
    else window.location.href = s.link_url;
  };

  return (
    <section
      aria-roledescription="carousel" aria-label="Campus promotions"
      className={`relative select-none ${className}`}
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onTouchStart={(e) => { touch.current = { x: e.touches[0].clientX, y: e.touches[0].clientY }; setPaused(true); }}
      onTouchEnd={(e) => {
        const t = touch.current; touch.current = null; setPaused(false);
        if (!t) return;
        const dx = e.changedTouches[0].clientX - t.x, dy = e.changedTouches[0].clientY - t.y;
        if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) go(i + (dx < 0 ? 1 : -1));
      }}
    >
      <div className="relative overflow-hidden rounded-2xl shadow-sm bg-purple-100 aspect-[2/1] sm:aspect-[3/1]">
        <div className="flex h-full transition-transform duration-500 ease-out" style={{ transform: `translateX(-${i * 100}%)` }}>
          {slides.map((s, k) => {
            const clickable = !!s.link_url && !preview;
            const Tag: any = clickable ? 'button' : 'div';
            return (
              <Tag
                key={s.id}
                {...(clickable ? { type: 'button', onClick: () => open(s) } : {})}
                aria-roledescription="slide" aria-label={`${k + 1} of ${n}: ${s.title}`} aria-hidden={k !== i}
                tabIndex={k === i && clickable ? 0 : -1}
                className={`relative h-full w-full shrink-0 p-0 border-0 bg-transparent ${clickable ? 'cursor-pointer' : 'cursor-default'}`}
              >
                <picture>
                  {s.mobile_image && <source media="(max-width: 639px)" srcSet={getMediaUrl(s.mobile_image)} />}
                  <img
                    src={getMediaUrl(s.image)} alt={s.subtitle ? `${s.title} — ${s.subtitle}` : s.title}
                    loading={k === 0 ? 'eager' : 'lazy'} decoding="async" draggable={false}
                    className="h-full w-full object-cover"
                  />
                </picture>
              </Tag>
            );
          })}
        </div>

        {n > 1 && (
          <>
            <button type="button" aria-label="Previous" onClick={() => go(i - 1)}
              className="absolute left-3 top-1/2 hidden -translate-y-1/2 sm:flex h-9 w-9 items-center justify-center rounded-full bg-white/85 p-0 text-gray-800 shadow hover:bg-white">
              <ChevronLeft size={20} />
            </button>
            <button type="button" aria-label="Next" onClick={() => go(i + 1)}
              className="absolute right-3 top-1/2 hidden -translate-y-1/2 sm:flex h-9 w-9 items-center justify-center rounded-full bg-white/85 p-0 text-gray-800 shadow hover:bg-white">
              <ChevronRight size={20} />
            </button>
          </>
        )}
      </div>

      {n > 1 && (
        <div className="mt-2.5 flex justify-center gap-1.5" role="tablist" aria-label="Choose slide">
          {slides.map((s, k) => (
            <button key={s.id} type="button" role="tab" aria-selected={k === i} aria-label={`Show slide ${k + 1}: ${s.title}`}
              onClick={() => go(k)}
              className={`h-1.5 rounded-full p-0 transition-all ${k === i ? 'w-6 bg-purple-600' : 'w-1.5 bg-gray-300 hover:bg-gray-400'}`} />
          ))}
        </div>
      )}
    </section>
  );
};

export default BannerCarousel;
