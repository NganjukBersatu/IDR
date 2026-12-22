import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { routes } from './router'
import { setupReveal } from './composables/reveal'
import '@fontsource/plus-jakarta-sans/400.css'
import '@fontsource/plus-jakarta-sans/500.css'
import '@fontsource/plus-jakarta-sans/600.css'
import '@fontsource/plus-jakarta-sans/700.css'
import '@fontsource/plus-jakarta-sans/800.css'
import './assets/main.css'

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

const BASE_TITLE = 'IDR - Integrated Digital Retail'
const titles = {
  '/fitur': 'Fitur',
  '/harga': 'Harga',
  '/faq': 'Pertanyaan umum',
  '/kontak': 'Kontak',
  '/testimoni': 'Testimoni',
  '/tentang': 'Tentang',
}
router.afterEach((to) => {
  const t = titles[to.path]
  document.title = t ? `${t} | IDR` : to.path === '/' ? BASE_TITLE : 'Halaman tidak ditemukan | IDR'
})

createApp(App).use(router).mount('#app')
setupReveal(router)