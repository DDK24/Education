<script setup lang="ts">
withDefaults(defineProps<{ variant?: string }>(), { variant: 'cover1' })
</script>

<template>
  <svg class="cover-art" viewBox="0 0 400 225" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid slice">
    <defs>
      <linearGradient id="cvBg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f2f7ff" />
        <stop offset="0.55" stop-color="#e9f1ff" />
        <stop offset="1" stop-color="#dfe8ff" />
      </linearGradient>
      <linearGradient id="cvBlue" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#4f95ff" />
        <stop offset="1" stop-color="#2f6bff" />
      </linearGradient>
      <linearGradient id="cvSoft" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="1" stop-color="#eef4ff" />
      </linearGradient>
      <linearGradient id="cvAccent" :x1="variant === 'cover2' ? '1' : '0'" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#7bb0ff" />
        <stop offset="1" stop-color="#4b7dff" />
      </linearGradient>
      <filter id="cvShadow" x="-20%" y="-20%" width="140%" height="150%">
        <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#7c9be6" flood-opacity="0.22" />
      </filter>
    </defs>
    <rect width="400" height="225" fill="url(#cvBg)" />
    <circle cx="352" cy="38" r="46" fill="#ffffff" opacity="0.55" />
    <circle cx="30" cy="200" r="54" fill="#ffffff" opacity="0.5" />
    <!-- 主浏览器窗口 -->
    <g filter="url(#cvShadow)">
      <rect x="42" y="38" width="206" height="150" rx="12" fill="url(#cvSoft)" />
      <rect x="42" y="38" width="206" height="24" rx="12" fill="#ffffff" />
      <circle cx="56" cy="50" r="3" fill="#cfe0ff" />
      <circle cx="66" cy="50" r="3" fill="#cfe0ff" />
      <circle cx="76" cy="50" r="3" fill="#cfe0ff" />
      <rect x="60" y="76" width="82" height="12" rx="6" fill="#dbe8ff" />
      <rect x="60" y="96" width="118" height="8" rx="4" fill="#eaf1ff" />
      <rect x="60" y="110" width="96" height="8" rx="4" fill="#eef4ff" />
      <rect x="60" y="134" width="66" height="36" rx="8" fill="#eef4ff" />
    </g>
    <!-- 左侧小卡 -->
    <g filter="url(#cvShadow)">
      <rect x="26" y="84" width="88" height="72" rx="10" fill="#ffffff" />
      <circle cx="44" cy="102" r="8" fill="none" stroke="#4f8cff" stroke-width="2.4" stroke-dasharray="30 18" />
      <circle cx="63" cy="102" r="8" fill="none" stroke="#7fa9ff" stroke-width="2.4" stroke-dasharray="38 12" />
      <circle cx="82" cy="102" r="8" fill="none" stroke="#b7ccff" stroke-width="2.4" stroke-dasharray="22 28" />
      <rect x="38" y="120" width="52" height="5" rx="2.5" fill="#4f8cff" />
      <rect x="38" y="131" width="40" height="4" rx="2" fill="#c9d9f8" />
      <rect x="38" y="140" width="48" height="4" rx="2" fill="#dbe6fa" />
    </g>
    <!-- 右侧图表卡 -->
    <g filter="url(#cvShadow)">
      <rect x="236" y="62" width="130" height="52" rx="10" fill="#ffffff" />
      <path d="M252 96c8-3 12-10 18-14s12 2 18-6 10-8 14-9v30h-50z" fill="#dfeaff" opacity="0.8" />
      <path d="M252 96c8-4 14-8 20-14 5-5 12-2 18-8 4-5 9-6 14-8" fill="none" stroke="#4f8cff" stroke-width="2.6" stroke-linecap="round" />
      <circle cx="304" cy="74" r="3.2" fill="#2f6bff" />
    </g>
    <g filter="url(#cvShadow)">
      <rect x="236" y="128" width="130" height="50" rx="10" fill="#ffffff" />
      <circle cx="258" cy="153" r="8" fill="#4f8cff" />
      <rect x="274" y="146" width="58" height="7" rx="3.5" fill="#4f8cff" opacity="0.85" />
      <rect x="274" y="159" width="72" height="5" rx="2.5" fill="#d7e3fa" />
    </g>
    <!-- 右下角文档块 -->
    <g filter="url(#cvShadow)">
      <rect x="290" y="150" width="66" height="58" rx="10" fill="url(#cvBlue)" />
      <rect x="303" y="164" width="38" height="20" rx="4" fill="#ffffff" />
      <rect x="303" y="190" width="26" height="5" rx="2.5" fill="#dbe9ff" />
      <rect x="303" y="198" width="38" height="4" rx="2" fill="#c4d9ff" opacity="0.8" />
    </g>
    <rect v-if="variant === 'cover2'" x="0" y="0" width="400" height="225" fill="url(#cvAccent)" opacity="0.06" />
  </svg>
</template>

<style scoped>
.cover-art { width: 100%; height: 100%; display: block; }
</style>
