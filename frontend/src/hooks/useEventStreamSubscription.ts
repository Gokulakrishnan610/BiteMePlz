import { useEffect, useRef } from 'react';
import type { RealtimeEventHandler, RealtimeEventType } from '../lib/realtime';

type EventHandlers = Partial<Record<RealtimeEventType, RealtimeEventHandler>>;

interface UsePollingOptions {
  enabled?: boolean;
  intervalMs?: number;
  fetcher: () => void | Promise<void>;
}

interface UseEventStreamSubscriptionOptions {
  shopIds?: string[];
  events?: EventHandlers;
  polling?: UsePollingOptions;
}

/**
 * Subscribe to multiplexed SSE events (with polling fallback) for the given shops.
 * Cleans up automatically on unmount.
 */
const EVENT_TYPES: RealtimeEventType[] = [
  'stock_update', 'order_update', 'order_verification', 'product_update', 'notification', 'wallet_update',
];

export function useEventStreamSubscription(
  register: (subscription: {
    shopIds: string[];
    events: EventHandlers;
    polling?: UsePollingOptions;
  }) => () => void,
  options: UseEventStreamSubscriptionOptions,
) {
  // Handlers and the fetcher are read through a ref, so a page re-render (which
  // creates new function objects) does NOT re-subscribe. Re-subscribing used to
  // reconnect the stream and re-fetch immediately -> new render -> endless loop
  // (tens of thousands of requests per phone).
  const optionsRef = useRef(options);
  optionsRef.current = options;

  const shopKey = JSON.stringify((options.shopIds || []).filter(Boolean));
  const eventKey = EVENT_TYPES.filter((t) => Boolean(options.events?.[t])).join(',');
  const hasFetcher = Boolean(options.polling?.fetcher);
  const pollingEnabled = options.polling?.enabled;
  const pollingInterval = options.polling?.intervalMs;

  useEffect(() => {
    const events: EventHandlers = {};
    eventKey.split(',').filter(Boolean).forEach((t) => {
      const type = t as RealtimeEventType;
      events[type] = (data) => optionsRef.current.events?.[type]?.(data);
    });
    return register({
      shopIds: JSON.parse(shopKey) as string[],
      events,
      polling: hasFetcher
        ? {
            enabled: pollingEnabled,
            intervalMs: pollingInterval,
            fetcher: () => optionsRef.current.polling?.fetcher(),
          }
        : undefined,
    });
  }, [register, shopKey, eventKey, hasFetcher, pollingEnabled, pollingInterval]);
}

/**
 * Simple interval polling hook used as SSE fallback.
 */
export function usePolling(enabled: boolean, intervalMs: number, fetcher: () => void | Promise<void>) {
  useEffect(() => {
    if (!enabled) return;

    let cancelled = false;

    const run = async () => {
      if (cancelled) return;
      try {
        await fetcher();
      } catch {
        // Ignore polling errors; next tick will retry
      }
    };

    run();
    const timer = window.setInterval(run, intervalMs);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [enabled, intervalMs, fetcher]);
}
