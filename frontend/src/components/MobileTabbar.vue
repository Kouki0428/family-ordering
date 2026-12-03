<template>
  <nav class="tabbar" aria-label="主导航">
    <span class="liquid-refract" aria-hidden="true" />
    <LiquidCapsule
      tone="dark"
      block
      :options="tabOptions"
      :model-value="active"
      @update:model-value="go"
    />
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import LiquidCapsule from './LiquidCapsule.vue'

const props = defineProps<{ active: 'order' | 'kitchen' | 'admin' | 'profile' }>()
const router = useRouter()
const isAdmin = computed(() => !!JSON.parse(localStorage.getItem('user') || '{}').is_admin)

const tabs = computed(() => [
  { key: 'order', path: '/order', label: '报餐' },
  { key: 'kitchen', path: '/kitchen', label: '后厨' },
  ...(isAdmin.value ? [{ key: 'admin', path: '/admin', label: '管理' }] : []),
  { key: 'profile', path: '/profile', label: '我的' },
])
const tabOptions = computed(() => tabs.value.map(t => ({ value: t.key, label: t.label })))

const go = (key: string | number) => {
  const path = tabs.value.find(t => t.key === key)?.path
  if (path && router.currentRoute.value.path !== path) router.push(path)
}
</script>
