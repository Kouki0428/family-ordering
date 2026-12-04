<template>
  <el-dialog v-model="visible" :title="editing ? '编辑菜品' : '新增菜品'" width="min(440px, 100%)" class="glass-edit-dialog" align-center>
    <el-form :model="form" label-width="76px">
      <el-form-item label="菜品名称">
        <el-input v-model="form.name" placeholder="给这道菜起个名字" />
      </el-form-item>
      <el-form-item label="分类">
        <el-select v-model="form.category" style="width: 100%">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
      </el-form-item>
      <el-form-item label="餐段">
        <el-select v-model="form.meal_type" style="width: 100%">
          <el-option v-for="m in meals" :key="m.value" :label="m.icon + ' ' + m.label" :value="m.value" />
        </el-select>
      </el-form-item>
      <el-form-item label="描述">
        <el-input v-model="form.description" type="textarea" :rows="2" placeholder="可填口味、食材等" />
      </el-form-item>
      <el-form-item label="图片">
        <ImageUpload v-model="form.image_url" />
      </el-form-item>
      <el-form-item label="是否可售">
        <el-switch v-model="form.is_available" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button v-if="editing" type="danger" @click="remove">删除</el-button>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" @click="save">保存</el-button>
    </template>
  </el-dialog>
  <GlassConfirm ref="confirmRef" />
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { menuApi, reportError } from '../api'
import ImageUpload from './ImageUpload.vue'
import GlassConfirm from './GlassConfirm.vue'

const confirmRef = ref<InstanceType<typeof GlassConfirm> | null>(null)

const props = defineProps<{ modelValue: boolean; initialMeal?: string; editMenu?: any }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'saved'): void
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})
const editing = computed(() => !!props.editMenu)
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
  { label: '其它', value: '其它', icon: '🍽️' },
]
const categories = ['热菜', '凉菜', '汤品', '主食', '面点', '饮品', '其它']

const emptyForm = () => ({
  name: '',
  category: '热菜',
  meal_type: props.initialMeal || '早餐',
  description: '',
  image_url: '',
  is_available: true,
})
const form = ref<any>(emptyForm())

// 每次打开时同步表单
import { watch } from 'vue'
watch(() => props.modelValue, (open) => {
  if (!open) return
  form.value = props.editMenu
    ? {
        ...props.editMenu,
        // 兼容旧数据里写作「其他」的分类，编辑保存后自动统一为「其它」
        category: props.editMenu.category === '其他' ? '其它' : props.editMenu.category,
        is_available: !!props.editMenu.is_available,
      }
    : emptyForm()
})

const save = async () => {
  if (!form.value.name?.trim()) {
    ElMessage.warning('请输入菜品名称')
    return
  }
  try {
    if (editing.value) await menuApi.update(props.editMenu.id, form.value)
    else await menuApi.create(form.value)
    ElMessage.success(editing.value ? '已保存' : '已添加菜品')
    visible.value = false
    emit('saved')
  } catch (e: any) {
    reportError(e, '保存失败')
  }
}

const remove = async () => {
  const ok = await confirmRef.value?.open({
    title: '删除菜品',
    message: '确定删除这道菜？删除后无法恢复。',
    confirmText: '确定删除',
    cancelText: '取消',
  })
  if (!ok) return
  try {
    await menuApi.delete(props.editMenu.id)
    ElMessage.success('已删除')
    visible.value = false
    emit('saved')
  } catch (e: any) {
    reportError(e, '删除失败')
  }
}
</script>

<style>
/* 编辑菜品弹窗：液态玻璃卡片 */
.glass-edit-dialog.el-dialog {
  background: linear-gradient(160deg, rgb(255 255 255 / 92%), rgb(233 243 239 / 96%)) !important;
  border: 1px solid rgb(255 255 255 / 95%) !important;
  border-radius: var(--radius-menus-and-sheets) !important;
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 98%), 0 24px 64px -20px rgb(8 24 38 / 36%) !important;
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
}
.glass-edit-dialog .el-dialog__title { color: var(--ink); font-weight: var(--font-weight-semibold); }
.glass-edit-dialog .el-dialog__header { padding-bottom: 8px; }
.glass-edit-dialog .el-dialog__body { padding-top: 6px; }
.glass-edit-dialog .el-form-item__label { color: var(--ink-soft); }
.glass-edit-dialog .el-input__wrapper,
.glass-edit-dialog .el-select__wrapper,
.glass-edit-dialog .el-textarea__inner {
  background: rgb(255 255 255 / 55%) !important;
  border: 1px solid rgb(255 255 255 / 85%) !important;
  box-shadow: none !important;
}
.glass-edit-dialog .el-dialog__footer { padding-top: 6px; }
/* 取消按钮：把通用 el-button 的纯白顶缘高光压柔，避免突兀 */
.glass-edit-dialog .el-dialog__footer .el-button:not(.el-button--primary):not(.el-button--danger),
.glass-confirm-dialog .el-button:not(.el-button--danger) {
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.52), 0 2px 8px rgba(19,37,41,0.06);
}
</style>
