<script setup lang="ts">
import { useRouter } from 'vue-router'
import { ArrowLeft, Home, SearchX } from 'lucide-vue-next'
import { homePathFor, isLoggedIn } from '@/stores/auth'

const router = useRouter()

function goHome() {
  router.replace(isLoggedIn() ? homePathFor() : '/login')
}
function goBack() {
  if (window.history.length > 1) router.back()
  else goHome()
}
</script>

<template>
  <div class="nf-page">
    <div class="nf-card">
      <div class="nf-ico"><SearchX :size="34" /></div>
      <div class="nf-code">404</div>
      <h1>页面不存在</h1>
      <p>你访问的页面可能已被移除、名称已更改，或暂时不可用。请检查地址是否正确，或返回首页继续操作。</p>
      <div class="nf-actions">
        <button class="pill-btn" @click="goHome"><Home :size="15" /> 返回首页</button>
        <button class="pill-btn white" @click="goBack"><ArrowLeft :size="15" /> 返回上一页</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.nf-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(720px 420px at 18% 12%, rgba(125, 166, 255, 0.24), transparent 62%),
    radial-gradient(680px 420px at 86% 86%, rgba(178, 155, 255, 0.22), transparent 62%),
    linear-gradient(135deg, #f1f5ff, #f7f8ff 55%, #f2f1ff);
}
.nf-card {
  width: min(520px, 100%);
  background: #fff;
  border-radius: 22px;
  padding: 42px 38px 34px;
  text-align: center;
  box-shadow: 0 24px 70px rgba(52, 80, 150, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.8);
}
.nf-ico {
  width: 74px; height: 74px; border-radius: 22px; margin: 0 auto;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(140deg, #eaf1ff, #efecff); color: #3b74f5;
}
.nf-code { margin-top: 16px; font-size: 56px; font-weight: 800; letter-spacing: 3px; color: #24364f; line-height: 1; }
.nf-card h1 { margin-top: 12px; font-size: 20px; font-weight: 700; color: #22324a; }
.nf-card p { margin: 12px auto 0; max-width: 380px; font-size: 13.5px; line-height: 1.85; color: #7c8ca4; }
.nf-actions { margin-top: 26px; display: flex; justify-content: center; gap: 12px; flex-wrap: wrap; }
</style>
