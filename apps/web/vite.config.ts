import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'
import {VitePWA} from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [react(), VitePWA({
    registerType: 'autoUpdate',
    includeAssets: ['mark.svg'],
    manifest: {name: 'AITutor', short_name: 'AITutor', lang: 'fr', theme_color: '#203b37',
      background_color: '#f6f4ed', start_url: '/', display: 'standalone',
      icons: [{src: '/mark.svg', sizes: 'any', type: 'image/svg+xml'}]},
    workbox: {navigateFallback: '/index.html', navigateFallbackDenylist: [/^\/api\//]},
  })],
  server: {port: 5173, strictPort: true, proxy: {'/api': 'http://127.0.0.1:8080'}},
})
