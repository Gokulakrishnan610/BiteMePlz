/**
 * Make sure users run the newest app after we deploy.
 * The service worker installs a new version in the background; when it takes over
 * an already-open page we reload once, so old page code never talks to the new server.
 * We also ask for updates when the tab comes back into view and every 30 minutes.
 */
export function installAppUpdates() {
  if (!('serviceWorker' in navigator)) return;
  const hadController = !!navigator.serviceWorker.controller;
  let reloading = false;
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!hadController || reloading) return; // first install: nothing old to replace
    reloading = true;
    window.location.reload();
  });
  const check = () => {
    navigator.serviceWorker.getRegistration().then((reg) => reg?.update()).catch(() => {});
  };
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') check();
  });
  setInterval(check, 30 * 60 * 1000);
}
