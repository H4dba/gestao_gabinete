import { useEffect, useRef } from 'react';

/**
 * Re-runs `callback` on an interval, when the window regains focus and when the
 * tab becomes visible again — so a new demand shows up without the user
 * refreshing the page. Polling pauses while the tab is hidden.
 */
export function useAutoRefresh(callback: () => void, intervalMs = 30000) {
  // Kept in a ref so callers don't have to memoize the callback.
  const savedCallback = useRef(callback);
  savedCallback.current = callback;

  useEffect(() => {
    const run = () => savedCallback.current();

    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') run();
    }, intervalMs);

    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') run();
    };

    window.addEventListener('focus', run);
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', run);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [intervalMs]);
}
