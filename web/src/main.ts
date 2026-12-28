import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { setUnauthorizedHandler } from '@/api/client'
import { logout } from '@/stores/auth'
import './styles/base.css'

setUnauthorizedHandler(() => {
  logout()
  const current = router.currentRoute.value
  if (current.path !== '/login') {
    router.replace({ path: '/login', query: current.fullPath && current.fullPath !== '/' ? { redirect: current.fullPath } : {} })
  }
})

createApp(App).use(router).mount('#app')
