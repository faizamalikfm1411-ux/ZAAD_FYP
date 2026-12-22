import basicSsl from '@vitejs/plugin-basic-ssl'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import tailwindcss from '@tailwindcss/vite'

// VITE_BASE lets the same app be built for a sub-folder, e.g. GitHub Pages: VITE_BASE=/ZAAD_FYP/ npm run build
// Run `npm run dev:https` (mode = "https") or set VITE_HTTPS=true to enable HTTPS for mobile camera/WebAR testing.
export default defineConfig(({ mode }) => {
  const useHttps = mode === 'https' || process.env.VITE_HTTPS === 'true'
  return {
    ...(mode === 'backend' ? {
      define: {
        'import.meta.env.VITE_ENABLE_MOCKS': JSON.stringify('false'),
        'import.meta.env.VITE_API_URL': JSON.stringify('/zaad-api'),
      },
      server: {
        proxy: {
          '/zaad-api': {
            target: 'http://127.0.0.1:8000',
            rewrite: (path: string) => path.replace(/^\/zaad-api/, ''),
          },
        },
      },
    } : {}),
    base: process.env.VITE_BASE ?? '/',
    plugins: [
      react(),
      tailwindcss(),
      ...(useHttps ? [basicSsl()] : []),
      VitePWA({
        registerType: 'autoUpdate',
        includeAssets: ['favicon.svg', 'icons/apple-touch-icon.png'],
        workbox: {
          // SRS §2.7.2 & Decision #1: cache app shell and static UI assets only, never .glb/.mind models.
          globIgnores: ['**/*.glb', '**/*.mind', '**/*.pdf'],
        },
        manifest: {
          name: 'ZAAD',
          short_name: 'ZAAD',
          description: 'ZAAD — allergen-aware AR restaurant menu with the ARIA food assistant',
          theme_color: '#ffb81c',
          background_color: '#ffffff',
          display: 'standalone',
          start_url: './',
          scope: './',
          icons: [
            { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
            { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
            { src: 'icons/icon-512-maskable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        devOptions: { enabled: false },
      }),
    ],
  }
})
