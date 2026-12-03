<template>
  <div class="login-hero">
    <div class="glass glass-lip login-card">
      <div class="login-mark">🍽️</div>
      <h1 class="glass-title">家庭点餐</h1>
      <p class="glass-subtitle">登录后在手机上给家人点菜</p>

      <el-tabs v-model="activeTab" class="login-tabs">
        <el-tab-pane label="登录" name="login">
          <el-form class="form-row">
            <el-input v-model="loginForm.username" placeholder="用户名" prefix-icon="User" size="large" />
          </el-form>
          <el-form class="form-row">
            <el-input v-model="loginForm.password" placeholder="密码" type="password" prefix-icon="Lock" size="large" show-password @keyup.enter="handleLogin" />
          </el-form>
          <div class="remember-row">
            <el-checkbox v-model="loginForm.remember">记住登录，下次自动进入</el-checkbox>
          </div>
          <el-button type="primary" size="large" class="login-submit" :loading="loading" @click="handleLogin">登录</el-button>
        </el-tab-pane>

        <el-tab-pane label="注册" name="register">
          <el-form class="form-row">
            <el-input v-model="registerForm.username" placeholder="用户名" prefix-icon="User" size="large" />
          </el-form>
          <el-form class="form-row">
            <el-input v-model="registerForm.password" placeholder="密码（至少 4 位）" type="password" prefix-icon="Lock" size="large" show-password />
          </el-form>
          <div class="reg-tip">第一位注册的人自动成为管理员，之后可在后台给家人开通管理员权限。</div>
          <el-button type="primary" size="large" class="login-submit" :loading="loading" @click="handleRegister">注册</el-button>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '../api'

const router = useRouter()
const activeTab = ref('login')
const loading = ref(false)

const loginForm = ref({ username: '', password: '', remember: true })
const registerForm = ref({ username: '', password: '' })

const handleLogin = async () => {
  if (!loginForm.value.username || !loginForm.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const token = await authApi.login(
      loginForm.value.username,
      loginForm.value.password,
      loginForm.value.remember,
    )
    localStorage.setItem('token', token.access_token)
    const user = await authApi.me()
    localStorage.setItem('user', JSON.stringify(user))
    ElMessage.success('欢迎回来')
    router.replace(user.is_admin ? '/admin' : '/order')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}

const handleRegister = async () => {
  if (!registerForm.value.username || !registerForm.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  if (registerForm.value.password.length < 4) {
    ElMessage.warning('密码至少 4 位')
    return
  }
  loading.value = true
  try {
    await authApi.register(registerForm.value)
    ElMessage.success('注册成功，已自动登录')
    const token = await authApi.login(registerForm.value.username, registerForm.value.password, true)
    localStorage.setItem('token', token.access_token)
    const user = await authApi.me()
    localStorage.setItem('user', JSON.stringify(user))
    router.replace(user.is_admin ? '/admin' : '/order')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '注册失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-tabs :deep(.el-tabs__header) { margin-bottom: var(--spacing-16); }
.remember-row { margin: -2px 0 var(--spacing-16); font-size: var(--text-body); }
.reg-tip { margin: -2px 0 var(--spacing-16); padding: 10px var(--spacing-12); font-size: var(--text-label); line-height: 1.6; color: var(--ink-soft); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.08); border-radius: var(--r-sm); }
</style>
