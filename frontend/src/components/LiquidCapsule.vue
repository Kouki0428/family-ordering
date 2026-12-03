<template>
  <div
    ref="rail"
    class="capsule-rail"
    :class="[`capsule-${tone}`, { 'capsule-block': block, 'capsule-fit': fit && !effectiveWrap, 'capsule-wrap': effectiveWrap, 'capsule-dragging': dragging }]"
  :style="effectiveWrap && effectiveColumns ? { gridTemplateColumns: `repeat(${effectiveColumns}, minmax(0, 1fr))` } : undefined"
    role="tablist"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerCancel"
  >
    <!--
      共用选中胶囊：位置/宽度/压力/速度四组弹簧由 rAF 驱动（移植 StyleKit FluidSegmentedControl）。
      transform 里的 scale 按体积守恒计算——速度越快沿运动方向拉得越长、垂直方向压得越扁。
    -->
    <span
      v-if="thumbReady"
      ref="thumbEl"
      class="capsule-thumb"
      :style="thumbStyle"
      aria-hidden="true"
    />
    <button
      v-for="opt in options"
      :key="String(opt.value)"
      ref="itemEls"
      class="capsule-item"
      :class="{ active: opt.value === modelValue }"
      :data-fluid-option="String(opt.value)"
      :aria-selected="opt.value === modelValue"
      role="tab"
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
  fit?: boolean
  wrap?: boolean  // 多选项换行模式：支持滑块跨行
  columns?: number  // wrap 模式下的列数，用于各行平均分配
  adaptive?: boolean  // 自适应：按容器宽度自动决定列数并换行（各行平均）
  minWidth?: number   // adaptive 时每个胶囊最小宽度
}>(), { tone: 'dark', block: false, fit: false, wrap: false, columns: 0, adaptive: false, minWidth: 88 })
const railWidth = ref(0)
// 自适应列数：容器能放几个就放几个，再把选项平均分成多行（避免 5+2）
const adaptiveColumns = computed(() => {
  if (!props.adaptive || !props.options.length) return 0
  const usable = railWidth.value || 600
  const maxPerRow = Math.max(1, Math.floor(usable / props.minWidth))
  const n = props.options.length
  const rows = Math.ceil(n / maxPerRow)
  return Math.max(1, Math.ceil(n / rows))
})
const effectiveWrap = computed(() => props.wrap || props.adaptive)
const effectiveColumns = computed(() => props.columns || adaptiveColumns.value)
const emit = defineEmits<{ 'update:modelValue': [value: string | number] }>()

const rail = ref<HTMLElement | null>(null)
const thumbEl = ref<HTMLElement | null>(null)
const itemEls = ref<HTMLElement[]>([])
const thumbReady = ref(false)
const dragging = ref(false)
const thumbStyle = ref<Record<string, string>>({ width: '0px' })

const activeIndex = computed(() => Math.max(0, props.options.findIndex(o => o.value === props.modelValue)))

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

// ---- StyleKit 阻尼弹簧：duration 为周期(秒)，bounce 为回弹量(0..0.99) ----
class Spring {
  value: number
  target: number
  velocity = 0
  duration: number
  bounce: number
  constructor(value = 0, duration = 0.42, bounce = 0.24) {
    this.value = this.target = value
    this.duration = duration
    this.bounce = bounce
  }
  to(target: number, duration = this.duration, bounce = this.bounce) {
    this.target = target
    this.duration = duration
    this.bounce = bounce
  }
  set(value: number) {
    this.value = this.target = value
    this.velocity = 0
  }
  get settled() {
    return this.value === this.target && this.velocity === 0
  }
  step(dt: number) {
    if (this.settled || dt <= 0) return
    const w = 2 * Math.PI / Math.max(0.001, this.duration)
    const r = 1 - clamp(this.bounce, 0, 0.99)
    const n = this.value - this.target
    const i = this.velocity
    const decay = Math.exp(-r * w * dt)
    let disp: number, vel: number
    if (r < 1) {
      const wd = w * Math.sqrt(1 - r * r)
      const c = (i + r * w * n) / wd
      const cos = Math.cos(wd * dt), sin = Math.sin(wd * dt)
      disp = decay * (n * cos + c * sin)
      vel = decay * ((c * wd - r * w * n) * cos - (n * wd + r * w * c) * sin)
    } else {
      const c = i + w * n
      disp = decay * (n + c * dt)
      vel = decay * (c - w * (n + c * dt))
    }
    if (Math.abs(disp) < 0.001 && Math.abs(vel) < 0.01) this.set(this.target)
    else { this.value = this.target + disp; this.velocity = vel }
  }
}

// 四组弹簧：位置、宽度、按压、速度拉伸（参数与 StyleKit 一致）
const pos = new Spring()          // 0.42 / 0.24 位置 X
const posY = new Spring()         // 换行时位置 Y
const widthS = new Spring()       // 0.42 / 0.24 宽度
const heightS = new Spring()      // 换行时高度
const press = new Spring(0, 0.22, 0.18)  // 按下压力
const stretch = new Spring(0, 0.16, 0)   // 速度拉伸（无回弹）

type Item = { value: string | number; center: number; width: number; top: number; height: number; midY: number }
let items: Item[] = []
let rawWidth = 1
let raf = 0
let lastTs = 0
let running = false
let observer: ResizeObserver | null = null
let releaseTimer: ReturnType<typeof setTimeout> | undefined
const reduced = typeof window !== 'undefined'
  ? window.matchMedia('(prefers-reduced-motion: reduce)') : null

function nearest(value: number, y?: number) {
  const dist = (it: Item) => y === undefined
    ? Math.abs(it.center - value)
    : Math.hypot(it.center - value, it.midY - y)
  return items.reduce<Item | undefined>((best, it) =>
    !best || dist(it) < dist(best) ? it : best, undefined)
}
function localX(clientX: number) {
  const rect = rail.value!.getBoundingClientRect()
  return (clientX - rect.left) * (rail.value!.offsetWidth / (rect.width || 1))
}
function localY(clientY: number) {
  const rect = rail.value!.getBoundingClientRect()
  return (clientY - rect.top) * (rail.value!.offsetHeight / (rect.height || 1))
}
function measure(force = false) {
  const el = rail.value
  if (!el) return
  const els = Array.from(el.querySelectorAll<HTMLElement>(':scope > button[data-fluid-option]'))
  rawWidth = Math.max(1, ...els.map(b => b.offsetWidth))
  items = els.map(b => ({
    value: b.dataset.fluidOption ?? '',
    center: b.offsetLeft + b.offsetWidth / 2,
    width: b.offsetWidth,
    top: b.offsetTop,
    height: b.offsetHeight,
    midY: b.offsetTop + b.offsetHeight / 2,
  }))
  thumbReady.value = items.length > 0
  const target = items.find(it => String(it.value) === String(props.modelValue)) ?? items[0]
  if (target) {
    if (force) {
      pos.set(target.center); widthS.set(target.width)
      posY.set(target.top); heightS.set(target.height)
    } else {
      pos.to(target.center); widthS.to(target.width)
      posY.to(target.top); heightS.to(target.height)
    }
  }
  // 同步写入当前位置，不能把 thumbStyle 重置成只剩 width——
  // 否则要等下一帧 rAF 才恢复 transform，会出现一帧跳到 0 的抽动。
  applyThumbStyle()
  kick()
}

function applyThumbStyle() {
  // StyleKit 体积守恒：沿运动方向拉长，垂直方向按 1/√ 压缩
  const sx = (widthS.value / rawWidth) * (1 + stretch.value)
  const sy = 1 / Math.sqrt(1 + stretch.value)
  thumbStyle.value = {
    width: `${rawWidth}px`,
    height: `${heightS.value.toFixed(2)}px`,
    top: `${posY.value.toFixed(2)}px`,
    transform: `translateX(${(pos.value - rawWidth / 2).toFixed(2)}px) scale(${sx.toFixed(4)}, ${sy.toFixed(4)})`,
    '--fluid-press': press.value.toFixed(3),
  }
}

function frame(ts: number) {
  if (!running) return
  const dt = lastTs ? Math.min(0.064, (ts - lastTs) / 1000) : 1 / 60
  lastTs = ts
  if (reduced?.matches) {
    pos.set(pos.target); posY.set(posY.target); widthS.set(widthS.target); heightS.set(heightS.target); stretch.set(0); press.set(0)
  } else {
    pos.step(dt); posY.step(dt); widthS.step(dt); heightS.step(dt)
    stretch.to(Math.min(0.3, 5e-4 * Math.abs(pos.velocity)))
    stretch.step(dt)
    press.step(dt)
  }
  applyThumbStyle()
  if ([pos, posY, widthS, heightS, press, stretch].some(s => !s.settled)) raf = requestAnimationFrame(frame)
  else { lastTs = 0; running = false }
}
function kick() {
  if (running) return
  running = true
  raf = requestAnimationFrame(frame)
}

// 按下：压力弹簧到 1；点击项跳转；拖拽时位置跟随手指
let pointerId: number | null = null
let startX = 0
let offset = 0
let moved = false
let pendingItem: Item | undefined  // 本次交互的目标项（含行 Y 信息），避免换行后按 X 找错行

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 || pointerId !== null || !items.length) return
  const target = (e.target as HTMLElement).closest('button')
  if (!target || !rail.value?.contains(target)) return
  startX = e.clientX
  const x = localX(e.clientX)
  const y = localY(e.clientY)
  const current = items.find(it => String(it.value) === String(props.modelValue))
  const onThumb = current && Math.abs(x - pos.value) <= current.width / 2 && Math.abs(y - current.midY) <= current.height / 2
  offset = onThumb ? pos.value - x : 0
  pointerId = e.pointerId
  moved = false
  const chosen = onThumb ? current : nearest(x, y)
  pendingItem = chosen
  if (chosen) { pos.to(chosen.center); widthS.to(chosen.width); posY.to(chosen.top); heightS.to(chosen.height) }
  press.to(1, 0.22, 0.18)
  rail.value.setPointerCapture(e.pointerId)
  dragging.value = true
  kick()
}
function onPointerMove(e: PointerEvent) {
  if (pointerId !== e.pointerId) return
  const dx = Math.abs(e.clientX - startX)
  if (!moved && dx < 4) return
  moved = true
  e.preventDefault()
  let x = localX(e.clientX) + offset
  const first = items[0], last = items[items.length - 1]
  if (!first || !last) return
  // 边缘阻尼：超出首尾时只跟 15%
  x = x < first.center ? first.center + (x - first.center) * 0.15
    : x > last.center ? last.center + (x - last.center) * 0.15 : x
  pos.to(x, 0.16, 0)
  const hoverY = localY(e.clientY)
  const near = nearest(x, hoverY)
  widthS.to(near?.width ?? rawWidth, 0.16, 0)
  if (near) { pendingItem = near; posY.to(near.top, 0.16, 0); heightS.to(near.height, 0.16, 0) }
  kick()
}
function finishPointer(commit: boolean) {
  if (pointerId === null) return
  const pid = pointerId
  pointerId = null
  if (rail.value?.hasPointerCapture(pid)) rail.value.releasePointerCapture(pid)
  dragging.value = false
  if (commit) {
    const chosen = pendingItem ?? nearest(pos.target)
    if (chosen && String(chosen.value) !== String(props.modelValue)) {
      emit('update:modelValue', chosen.value)
    }
  }
  pendingItem = undefined
  const target = items.find(it => String(it.value) === String(props.modelValue)) ?? nearest(pos.value, posY.value)
  if (target) {
    pos.to(target.center, 0.42, 0.24); widthS.to(target.width, 0.42, 0.24)
    posY.to(target.top, 0.42, 0.24); heightS.to(target.height, 0.42, 0.24)
  }
  press.to(0, 0.5, 0.38)
  if (releaseTimer) clearTimeout(releaseTimer)
  releaseTimer = setTimeout(kick, moved ? 0 : 130)
  kick()
}
function onPointerUp(e: PointerEvent) { if (pointerId === e.pointerId) finishPointer(true) }
function onPointerCancel(e: PointerEvent) { if (pointerId === e.pointerId) finishPointer(false) }

onMounted(() => {
  nextTick(() => measure(true))
  if (rail.value) {
    // 只在几何真正变化时重测；抽屉打开/关闭会引发布局回调但尺寸不变，
    // 若无条件 measure() 会反复同步写 transform，造成选中胶囊闪烁。
    let lastGeom = ''
    const geometry = () => rail.value
      ? Array.from(rail.value.querySelectorAll<HTMLElement>(':scope > button[data-fluid-option]'))
          .map(b => `${b.offsetLeft.toFixed(1)}:${b.offsetWidth.toFixed(1)}`).join('|')
        + `@${rail.value.offsetWidth}`
      : ''
    observer = new ResizeObserver(() => {
      if (props.adaptive) railWidth.value = rail.value?.clientWidth || 0
      const fresh = geometry()
      if (fresh === lastGeom) return
      lastGeom = fresh
      measure()
    })
    if (props.adaptive) railWidth.value = rail.value.clientWidth || 0
    lastGeom = geometry()
    observer.observe(rail.value)
    // 观察每个按钮，选项数量/文案变化导致宽度重排时也能及时重算
    itemEls.value.forEach(b => observer?.observe(b))
  }
})
onBeforeUnmount(() => {
  observer?.disconnect()
  cancelAnimationFrame(raf)
  if (releaseTimer) clearTimeout(releaseTimer)
})
// 区分两种变化：选项列表本身变化（如切餐段导致分类重排）→ 瞬间定位，不抽动；
// 同一列表内点击切换选中项 → 保留弹簧动效。
let lastOptions: Option[] | null = null
watch([() => props.options, activeIndex], ([opts]) => {
  const listChanged = opts !== lastOptions
  lastOptions = opts
  nextTick(() => measure(listChanged))
})
</script>
