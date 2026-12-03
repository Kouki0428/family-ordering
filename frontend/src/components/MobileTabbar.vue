<template>
  <nav class="tabbar liquid-glass" aria-label="主导航">
    <!-- 共用的选中滑块：随选项移动，玻璃材质而非实心 -->
    <span
      v-if="tabCount > 0"
      class="tab-thumb"
      :style="{ width: thumbWidth + '%', transform: `translateX(${thumbX}%)` }"
      aria-hidden="true"
    />
    <button
      v-for="tab in tabs"
      :key="tab.path"
      ref="el"
      class="tab"
      :class="{ active: active === tab.key }"
      :aria-current="active === tab.key ? 'page' : undefined"
      @click="go(tab.path)"
    >
      <span class="ic">{{ tab.icon }}</span>{{ tab.label }}
    </button>
  </nav>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps<{ active: 'order' | 'kitchen' | 'admin' | 'profile' }>()
const router = useRouter()
const isAdmin = computed(() => !!JSON.parse(localStorage.getItem('user') || '{}').is_admin)

const tabs = computed(() => [
  { key: 'order', path: '/order', icon: '🍽️', label: '报餐' },
  { key: 'kitchen', path: '/kitchen', icon: '🍳', label: '后厨' },
  ...(isAdmin.value ? [{ key: 'admin', path: '/admin', icon: '⚙️', label: '管理' }] : []),
  { key: 'profile', path: '/profile', icon: '👤', label: '我的' },
] as const)
const tabCount = computed(() => tabs.value.length)
const thumbWidth = computed(() => 100 / Math.max(tabCount.value, 1))
const activeIndex = computed(() => Math.max(0, tabs.value.findIndex(t => t.key === props.active)))
const thumbX = computed(() => activeIndex.value * 100)

const el = ref<HTMLElement[]>([])
let observer: ResizeObserver | null = null
onMounted(() => {
  observer = new ResizeObserver(() => { /* 尺寸变化时滑块用百分比自动适配 */ })
  if (el.value[0]) observer.observe(el.value[0])
})
onBeforeUnmount(() => observer?.disconnect())
watch([tabCount, activeIndex], () => nextTick())

const go = (path: string) => { if (router.currentRoute.value.path !== path) router.push(path) }
</script>
