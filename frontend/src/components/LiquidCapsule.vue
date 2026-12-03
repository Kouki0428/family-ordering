<template>
  <div
    ref="rail"
    class="capsule-rail"
    :class="[`capsule-${tone}`, { 'capsule-block': block }]"
    role="tablist"
  >
    <!-- 共用的一块移动选中胶囊：实测按钮位置，沿运动方向伸展后阻尼回弹 -->
    <span
      v-if="thumbReady"
      class="capsule-thumb"
      :class="{ 'thumb-stretch': stretching, [`stretch-${stretchDir}`]: stretching }"
      :style="thumbStyle"
      aria-hidden="true"
    />
    <button
      v-for="opt in options"
      :key="String(opt.value)"
      ref="itemEls"
      class="capsule-item"
      :class="{ active: opt.value === modelValue }"
      :aria-selected="opt.value === modelValue"
      role="tab"
      @click="select(opt.value)"
    >{{ opt.label }}</button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'

type Option = { value: string | number; label: string }
const props = withDefaults(defineProps<{
  options: Option[]
  modelValue: string | number
  tone?: 'dark' | 'light'
  block?: boolean
}>(), { tone: 'dark', block: false })
const emit = defineEmits<{ 'update:modelValue': [value: string | number] }>()

const rail = ref<HTMLElement | null>(null)
const itemEls = ref<HTMLElement[]>([])
const thumbReady = ref(false)
const thumbX = ref(0)
const thumbW = ref(0)
const stretching = ref(false)
const stretchDir = ref<'next' | 'prev'>('next')
let observer: ResizeObserver | null = null
let stretchTimer: ReturnType<typeof setTimeout> | undefined

const activeIndex = computed(() => Math.max(0, props.options.findIndex(o => o.value === props.modelValue)))
// --tx 同时供静态定位与伸展 keyframes 使用，保证动画过程中胶囊不跳位
const thumbStyle = computed(() => {
  const tx = `translateX(${thumbX.value}px)`
  return {
    width: `${thumbW.value}px`,
    '--tx': tx,
    transform: tx,
  } as Record<string, string>
})

// 实测当前选中按钮相对轨道的位置与宽度，避免百分比在不等宽选项下错位
function measure() {
  const el = itemEls.value[activeIndex.value]
  if (!el) return
  thumbX.value = el.offsetLeft
  thumbW.value = el.offsetWidth
  thumbReady.value = true
}

function select(value: string | number) {
  const nextIndex = props.options.findIndex(o => o.value === value)
  stretchDir.value = nextIndex >= activeIndex.value ? 'next' : 'prev'
  stretching.value = false
  // 强制重排以便重复点击同一项也能重新触发伸展动画
  requestAnimationFrame(() => {
    stretching.value = true
    if (stretchTimer) clearTimeout(stretchTimer)
    stretchTimer = setTimeout(() => { stretching.value = false }, 460)
  })
  emit('update:modelValue', value)
}

onMounted(() => {
  nextTick(measure)
  if (rail.value) {
    observer = new ResizeObserver(() => measure())
    observer.observe(rail.value)
  }
})
onBeforeUnmount(() => {
  observer?.disconnect()
  if (stretchTimer) clearTimeout(stretchTimer)
})
watch([() => props.options, activeIndex], () => nextTick(measure))
</script>
