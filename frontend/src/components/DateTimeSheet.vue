<template>
  <Teleport to="body">
    <Transition name="sheet">
      <div v-if="visible" class="dt-mask" @click.self="close">
        <div class="dt-sheet" role="dialog" aria-modal="true" aria-label="选择用餐日期时间">
          <div class="dt-head">
            <div>
              <strong>用餐时间</strong>
              <span class="dt-sub">{{ preview }}</span>
            </div>
            <button class="dt-close" type="button" aria-label="关闭" @click="close">×</button>
          </div>

          <!-- 日期快捷 -->
          <div class="dt-section">
            <span class="dt-label">日期</span>
            <div class="dt-days">
              <button
                v-for="d in quickDays"
                :key="d.value"
                type="button"
                class="dt-day"
                :class="{ selected: draftDate === d.value }"
                @click="draftDate = d.value"
              >
                <span>{{ d.label }}</span>
                <small>{{ d.value.slice(5).replace('-', '/') }}</small>
              </button>
            </div>
          </div>

          <!-- 自定义日历（本周起 14 天，横向滚动） -->
          <div class="dt-calendar" ref="calendarEl">
            <button
              v-for="d in calendarDays"
              :key="d.value"
              type="button"
              class="dt-cal-day"
              :class="{ selected: draftDate === d.value }"
              @click="draftDate = d.value"
            >
              <small>{{ d.week }}</small>
              <span>{{ d.day }}</span>
            </button>
          </div>

          <!-- 时间：小时 / 分钟 -->
          <div class="dt-section">
            <span class="dt-label">时间</span>
            <div class="dt-time">
              <div class="dt-col" ref="hourEl">
                <button
                  v-for="h in hours"
                  :key="h"
                  type="button"
                  class="dt-cell"
                  :class="{ selected: draftHour === h }"
                  @click="draftHour = h"
                >{{ h }}</button>
              </div>
              <span class="dt-colon">:</span>
              <div class="dt-col" ref="minuteEl">
                <button
                  v-for="m in minutes"
                  :key="m"
                  type="button"
                  class="dt-cell"
                  :class="{ selected: draftMinute === m }"
                  @click="draftMinute = m"
                >{{ m }}</button>
              </div>
            </div>
          </div>

          <div class="dt-actions">
            <button class="dt-btn ghost" type="button" @click="close">取消</button>
            <button class="dt-btn primary" type="button" @click="confirm">确定</button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'

const props = defineProps<{
  modelValue: boolean
  date: string
  time: string
}>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
  confirm: [payload: { date: string; time: string }]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: v => emit('update:modelValue', v),
})
const pad = (n: number) => String(n).padStart(2, '0')
const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
const addDays = (base: Date, n: number) => {
  const d = new Date(base)
  d.setDate(d.getDate() + n)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

const draftDate = ref(today())
const draftHour = ref('07')
const draftMinute = ref('00')

const quickDays = computed(() => {
  const base = new Date()
  return [
    { label: '今天', value: addDays(base, 0) },
    { label: '明天', value: addDays(base, 1) },
    { label: '后天', value: addDays(base, 2) },
  ]
})
const calendarDays = computed(() => {
  const base = new Date()
  const weeks = ['日', '一', '二', '三', '四', '五', '六']
  return Array.from({ length: 14 }, (_, i) => {
    const d = new Date(base)
    d.setDate(d.getDate() + i)
    return { value: addDays(base, i), week: i < 3 ? ['今天', '明天', '后天'][i] : `周${weeks[d.getDay()]}`, day: d.getDate() }
  })
})
const hours = Array.from({ length: 24 }, (_, i) => pad(i))
const minutes = Array.from({ length: 60 }, (_, i) => pad(i))
const preview = computed(() => `${draftDate.value} ${draftHour.value}:${draftMinute.value}`)

// 打开时把当前值带进来
watch(() => props.modelValue, open => {
  if (!open) return
  draftDate.value = props.date || today()
  const [h, m] = (props.time || '07:00').split(':')
  draftHour.value = h || '07'
  draftMinute.value = m || '00'
  nextTick(() => {
    for (const [el, val] of [[hourEl.value, draftHour.value], [minuteEl.value, draftMinute.value]] as const) {
      const target = el?.querySelector<HTMLElement>('.dt-cell.selected')
      if (el && target) el.scrollTop = Math.max(0, target.offsetTop - el.clientHeight / 2 + target.clientHeight / 2)
    }
  })
})

const close = () => { visible.value = false }
const confirm = () => {
  emit('confirm', { date: draftDate.value, time: `${draftHour.value}:${draftMinute.value}` })
  close()
}

const hourEl = ref<HTMLElement | null>(null)
const minuteEl = ref<HTMLElement | null>(null)
const calendarEl = ref<HTMLElement | null>(null)
</script>

<style scoped>
.dt-mask {
  position: fixed; inset: 0; z-index: 3000;
  display: flex; align-items: flex-end; justify-content: center;
  background: rgba(19, 37, 41, 0.28);
  backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(3px);
}
.dt-sheet {
  width: min(520px, 100%);
  max-height: 88vh; overflow-y: auto;
  padding: var(--spacing-24) var(--spacing-24) var(--spacing-32);
  border-radius: 28px 28px 0 0;
  background: linear-gradient(160deg, rgb(255 255 255 / 88%), rgb(228 239 235 / 92%));
  border: 1px solid rgb(255 255 255 / 88%);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 98%), 0 -18px 48px -18px rgba(8,24,38,0.28);
  backdrop-filter: blur(18px) saturate(160%); -webkit-backdrop-filter: blur(18px) saturate(160%);
}
.dt-head { display: flex; align-items: flex-start; justify-content: space-between; }
.dt-head strong { display: block; font-size: var(--text-subheading); font-weight: 600; color: var(--color-ink); }
.dt-sub { display: block; margin-top: 4px; font-size: var(--text-label); color: var(--ink-soft); }
.dt-close {
  width: 36px; height: 36px; border-radius: 50%; border: 1px solid rgba(85,123,121,0.3);
  background: rgba(255,255,255,0.7); color: var(--ink-soft); font-size: 22px; line-height: 1; cursor: pointer;
}
.dt-section { margin-top: var(--spacing-24); }
.dt-label { display: block; margin-bottom: var(--spacing-12); font-size: var(--text-label); color: var(--ink-faint); letter-spacing: var(--tracking-label); }
.dt-days { display: flex; gap: var(--spacing-12); }
.dt-day {
  flex: 1 1 0; padding: 12px 8px; border-radius: var(--radius-buttons-and-navigation);
  border: 1px solid rgba(85,123,121,0.28); background: rgba(255,255,255,0.6);
  color: var(--ink-soft); cursor: pointer; transition: transform 140ms ease, background 140ms ease;
}
.dt-day span { display: block; font-size: var(--text-body); font-weight: 500; }
.dt-day small { display: block; margin-top: 2px; font-size: 11px; color: var(--ink-faint); }
.dt-day:active { transform: scale(.96); }
.dt-day.selected { background: var(--color-focus); border-color: var(--color-focus); color: #fff; box-shadow: 0 6px 16px -6px rgba(85,123,121,0.55); }
.dt-day.selected small { color: rgba(255,255,255,0.85); }

.dt-calendar { display: flex; gap: var(--spacing-8); margin-top: var(--spacing-12); overflow-x: auto; padding-bottom: 6px; scrollbar-width: none; }
.dt-calendar::-webkit-scrollbar { display: none; }
.dt-cal-day {
  flex: 0 0 52px; padding: 10px 0; border-radius: 16px;
  border: 1px solid rgba(85,123,121,0.22); background: rgba(255,255,255,0.5);
  color: var(--ink-soft); cursor: pointer; text-align: center;
}
.dt-cal-day small { display: block; font-size: 10px; color: var(--ink-faint); }
.dt-cal-day span { display: block; margin-top: 3px; font-size: var(--text-body); font-weight: 600; }
.dt-cal-day.selected { background: rgba(85,123,121,0.18); border-color: var(--color-focus); color: var(--color-ink); }

.dt-time { display: flex; align-items: center; justify-content: center; gap: var(--spacing-8); }
.dt-col {
  width: 90px; height: 190px; overflow-y: auto; scrollbar-width: none;
  border-radius: 20px; background: rgba(255,255,255,0.45);
  border: 1px solid rgba(255,255,255,0.7); padding: var(--spacing-8);
}
.dt-col::-webkit-scrollbar { display: none; }
.dt-cell {
  display: block; width: 100%; padding: 9px 0; border: 0; border-radius: 14px;
  background: transparent; color: var(--ink-soft); font: inherit; font-size: var(--text-body); cursor: pointer;
}
.dt-cell.selected { background: var(--color-focus); color: #fff; font-weight: 600; }
.dt-colon { font-size: 24px; color: var(--ink-faint); }

.dt-actions { display: flex; gap: var(--spacing-12); margin-top: var(--spacing-24); }
.dt-btn {
  flex: 1 1 0; min-height: 46px; border-radius: var(--radius-buttons-and-navigation);
  font: inherit; font-size: var(--text-body); cursor: pointer; border: 1px solid rgba(85,123,121,0.35);
}
.dt-btn.ghost { background: rgba(255,255,255,0.6); color: var(--ink-soft); }
.dt-btn.primary { background: var(--color-focus); border-color: var(--color-focus); color: #fff; box-shadow: 0 8px 20px -8px rgba(85,123,121,0.6); }

.sheet-enter-active, .sheet-leave-active { transition: opacity 240ms ease; }
.sheet-enter-active .dt-sheet, .sheet-leave-active .dt-sheet { transition: transform 320ms cubic-bezier(.22,1,.36,1); }
.sheet-enter-from, .sheet-leave-to { opacity: 0; }
.sheet-enter-from .dt-sheet, .sheet-leave-to .dt-sheet { transform: translateY(100%); }
</style>
