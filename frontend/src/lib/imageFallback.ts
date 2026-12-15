/**
 * Any <img> that fails to load (missing product/shop photo, dead link) is swapped for a
 * soft placeholder tile instead of the browser's broken-image icon and alt text.
 * One listener for the whole app (error events don't bubble, so we listen in the capture phase).
 */
const PLACEHOLDER =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
      <rect width="200" height="200" fill="#f5f3ff"/>
      <g fill="none" stroke="#c4b5fd" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" transform="translate(52 52) scale(4)">
        <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/>
        <path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"/>
      </g>
    </svg>`,
  );

export function installImageFallback() {
  window.addEventListener(
    'error',
    (e) => {
      const img = e.target as HTMLImageElement | null;
      if (!img || img.tagName !== 'IMG' || img.dataset.fallback) return;
      img.dataset.fallback = '1';
      img.removeAttribute('srcset');
      img.src = PLACEHOLDER;
      img.style.objectFit = 'cover';
    },
    true,
  );
}
