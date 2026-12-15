import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['logo.png'],
      manifest: {
        name: 'REC Food',
        short_name: 'REC Food',
        description: 'REC Food — order from Rajalakshmi Engineering College canteens and campus shops, pay by wallet or UPI, and pick up without the queue.',
        theme_color: '#6a1b9a',
        background_color: '#ffffff',
        display: 'standalone',
        orientation: 'portrait',
        scope: '/',
        start_url: '/',
        categories: ['food', 'shopping', 'education'],
        lang: 'en',
        dir: 'ltr',
        icons: [
          {
            src: 'images/logo.png',
            sizes: '72x72',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '96x96',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '128x128',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '144x144',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '152x152',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '192x192',
            type: 'image/png',
            purpose: 'any maskable',
          },
          {
            src: 'images/logo.png',
            sizes: '384x384',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: 'images/logo.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any maskable',
          },
        ],
        screenshots: [
          {
            src: '/images/logo.png',
            sizes: '1280x720',
            type: 'image/png',
            form_factor: 'wide',
            label: 'REC Food on desktop',
          },
          {
            src: '/images/logo.png',
            sizes: '750x1334',
            type: 'image/png',
            form_factor: 'narrow',
            label: 'REC Food on mobile',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff,woff2}'],
        navigateFallback: '/index.html',
        // A new release takes over at once (no old cached copy, e.g. the old name, lingering in open tabs)
        skipWaiting: true,
        clientsClaim: true,
        cleanupOutdatedCaches: true,
        // API, admin panel, payment callbacks and files must always reach the server.
        navigateFallbackDenylist: [/^\/api\//, /^\/admin/, /^\/static\//, /^\/media\//, /^\/robots\.txt$/, /^\/sitemap\.xml$/],
        runtimeCaching: [
          {
            urlPattern: /\.(?:png|jpg|jpeg|svg|gif)$/i,
            handler: 'CacheFirst',
            options: {
              cacheName: 'images-cache',
              expiration: {
                maxEntries: 100,
                maxAgeSeconds: 60 * 60 * 24 * 30, // 30 days
              },
            },
          },
        ],
      },
      devOptions: {
        enabled: true,
        type: 'module',
      },
    }),
  ],
  optimizeDeps: {
    exclude: [],
  },
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',  // dev only; production serves /api from the same domain
        changeOrigin: true,
      },
      '/media': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
  define: {
    'process.env': {},
  },
  preview: {
    port: 4173,
    strictPort: true,
  },
});
