<template>
  <el-dialog
    v-model="visible"
    :title="title"
    width="min(400px, 92vw)"
    align-center
    :show-close="false"
    :close-on-click-modal="true"
    class="glass-confirm-dialog"
    @closed="onClosed"
  >
    <p class="gc-message">{{ message }}</p>
    <template #footer>
      <el-button @click="cancel">{{ cancelText }}</el-button>
      <el-button type="danger" @click="confirm">{{ confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const visible = ref(false)
const title = ref('提示')
const message = ref('')
const confirmText = ref('确定')
const cancelText = ref('取消')
let resolver: ((v: boolean) => void) | null = null

function open(opts: { title?: string; message: string; confirmText?: string; cancelText?: string }) {
  title.value = opts.title || '提示'
  message.value = opts.message
  confirmText.value = opts.confirmText || '确定'
  cancelText.value = opts.cancelText || '取消'
  visible.value = true
  return new Promise<boolean>((resolve) => { resolver = resolve })
}

function settle(v: boolean) {
  visible.value = false
  if (resolver) { resolver(v); resolver = null }
}
const confirm = () => settle(true)
const cancel = () => settle(false)
// 点遮罩关闭 = 取消
function onClosed() { if (resolver) settle(false) }

defineExpose({ open })
</script>

<style scoped>
.gc-message { margin: 0; font-size: var(--text-body); line-height: 1.7; color: var(--ink-soft); white-space: pre-wrap; }
</style>

<style>
/* 确认弹窗：统一液态玻璃卡片外观（沿用 el-dialog 全局玻璃样式补强） */
.glass-confirm-dialog.el-dialog {
  background: linear-gradient(160deg, rgb(255 255 255 / 92%), rgb(233 243 239 / 96%)) !important;
  border: 1px solid rgb(255 255 255 / 95%) !important;
  border-radius: var(--radius-menus-and-sheets) !important;
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 98%), 0 24px 64px -20px rgb(8 24 38 / 36%) !important;
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
}
.glass-confirm-dialog .el-dialog__title { color: var(--ink); font-weight: var(--font-weight-semibold); }
.glass-confirm-dialog .el-dialog__header { padding-bottom: 8px; }
</style>
