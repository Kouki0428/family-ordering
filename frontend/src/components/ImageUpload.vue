<template>
  <div class="image-upload">
    <div class="upload-row">
      <div class="preview" :class="{ placeholder: !modelValue }">
        <img v-if="modelValue" :src="resolveAssetUrl(modelValue)" alt="菜品图片预览" />
        <span v-else>暂无图片</span>
      </div>
      <div class="upload-actions">
        <el-upload
          :show-file-list="false"
          :before-upload="beforeUpload"
          :http-request="uploadRequest"
          accept="image/jpeg,image/png,image/gif,image/webp,image/bmp"
        >
          <el-button :loading="uploading" type="primary" plain>
            {{ uploading ? '上传中…' : (modelValue ? '更换图片' : '上传图片') }}
          </el-button>
        </el-upload>
        <el-button v-if="modelValue" text type="danger" size="small" @click="emit('update:modelValue', '')">
          移除图片
        </el-button>
        <div class="hint">支持 JPG / PNG / WebP，最大 5 MB</div>
      </div>
    </div>
    <el-input
      :model-value="modelValue"
      placeholder="也可粘贴已有图片 URL"
      size="small"
      @update:model-value="emit('update:modelValue', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { uploadApi, reportError } from '../api'
import { resolveAssetUrl } from '../utils/url'

defineProps<{ modelValue: string }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: string): void }>()

const uploading = ref(false)

const beforeUpload = (file: File) => {
  const ok = ['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/bmp'].includes(file.type)
  if (!ok) {
    ElMessage.error('仅支持 JPG / PNG / GIF / WebP / BMP 图片')
    return false
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.error('图片大小不能超过 5 MB')
    return false
  }
  return true
}

const uploadRequest = async (options: any) => {
  const file = options.file as File
  uploading.value = true
  try {
    const res = await uploadApi.image(file)
    emit('update:modelValue', res.url)
    ElMessage.success('图片已上传')
  } catch (e: any) {
    reportError(e, '上传失败')
  } finally {
    uploading.value = false
  }
}
</script>

<style scoped>
.image-upload { width: 100%; }
.upload-row { display: flex; gap: var(--spacing-12); align-items: flex-start; margin-bottom: var(--spacing-8); }
.preview {
  width: 92px; height: 68px; flex: 0 0 92px;
  border-radius: var(--r-sm); overflow: hidden;
  border: 1px solid rgba(37,65,74,0.1);
  background: var(--color-glass-mist);
  display: flex; align-items: center; justify-content: center;
  color: var(--ink-faint); font-size: 11px;
}
.preview img { width: 100%; height: 100%; object-fit: cover; }
.upload-actions { display: flex; flex-direction: column; gap: 6px; align-items: flex-start; }
.hint { color: var(--ink-faint); font-size: 11px; }
</style>
