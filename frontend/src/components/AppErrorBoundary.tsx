import React from 'react';

const RELOAD_KEY = 'recfood.crashReloadAt';

/**
 * If a page crashes, show a friendly screen instead of a blank page.
 * The usual cause right after an update is an old cached copy of the app,
 * so we reload once automatically (at most once a minute) to pick up the new version.
 */
export default class AppErrorBoundary extends React.Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    console.error('Page crashed:', error);
    try {
      const last = Number(sessionStorage.getItem(RELOAD_KEY) || 0);
      if (Date.now() - last > 60_000) {
        sessionStorage.setItem(RELOAD_KEY, String(Date.now()));
        window.location.reload();
      }
    } catch { /* storage blocked: just show the screen */ }
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
        <div style={{ maxWidth: 380, textAlign: 'center' }}>
          <h1 style={{ fontSize: 20, fontWeight: 600, marginBottom: 8 }}>Something went wrong on this page</h1>
          <p style={{ color: '#6b7280', fontSize: 14, marginBottom: 20 }}>
            Please reload. If it keeps happening, go back to the home page and try again.
          </p>
          <div style={{ display: 'flex', gap: 8, justifyContent: 'center' }}>
            <button onClick={() => window.location.reload()}
              style={{ background: '#6a1b9a', color: '#fff', border: 0, borderRadius: 8, padding: '10px 18px', fontWeight: 600, cursor: 'pointer' }}>
              Reload
            </button>
            <button onClick={() => { window.location.href = '/'; }}
              style={{ background: 'transparent', color: '#374151', border: '1px solid #d1d5db', borderRadius: 8, padding: '10px 18px', cursor: 'pointer' }}>
              Home
            </button>
          </div>
        </div>
      </div>
    );
  }
}
