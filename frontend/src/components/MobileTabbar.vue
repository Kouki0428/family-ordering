<template>
  <nav class="tabbar liquid-glass">
    <button class="tab" :class="{ active: active === 'order' }" @click="go('/order')"><span class="ic">🍽️</span>报餐</button>
    <button class="tab" :class="{ active: active === 'kitchen' }" @click="go('/kitchen')"><span class="ic">🍳</span>后厨</button>
    <button class="tab" v-if="isAdmin" :class="{ active: active === 'admin' }" @click="go('/admin')"><span class="ic">⚙️</span>管理</button>
    <button class="tab" :class="{ active: active === 'profile' }" @click="go('/profile')"><span class="ic">👤</span>我的</button>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

defineProps<{ active: 'order' | 'kitchen' | 'admin' | 'profile' }>()
const router = useRouter()
const isAdmin = computed(() => !!JSON.parse(localStorage.getItem('user') || '{}').is_admin)
const go = (path: string) => { if (router.currentRoute.value.path !== path) router.push(path) }
</script>
