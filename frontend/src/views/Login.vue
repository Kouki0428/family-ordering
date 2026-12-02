<template>
  <div class="glass-page glass-hero">
    <div class="glass-card glass-login-card">
      <div class="login-mark">🍽️</div>
      <h1 class="glass-title">家庭点餐系统</h1>
      <p class="glass-subtitle">今天想吃点什么？先登录吧</p>

      <el-tabs v-model="activeTab" class="login-tabs">
        <el-tab-pane label="登录" name="login">
          <el-form @submit.prevent="handleLogin">
            <el-form-item class="glass-form-row">
              <el-input
                v-model="loginForm.username"
                placeholder="用户名"
                prefix-icon="User"
                size="large"
              />
            </el-form-item>
            <el-form-item class="glass-form-row">
              <el-input
                v-model="loginForm.password"
                placeholder="密码"
                type="password"
                prefix-icon="Lock"
                size="large"
                show-password
              />
            </el-form-item>
            <el-button
              type="primary"
              size="large"
              class="login-submit"
              :loading="loading"
              @click="handleLogin"
            >
              登录
            </el-button>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="注册" name="register">
          <el-form @submit.prevent="handleRegister">
            <el-form-item class="glass-form-row">
              <el-input
                v-model="registerForm.username"
                placeholder="用户名"
                prefix-icon="User"
                size="large"
              />
            </el-form-item>
            <el-form-item class="glass-form-row">
              <el-input
                v-model="registerForm.password"
                placeholder="密码"
                type="password"
                prefix-icon="Lock"
                size="large"
                show-password
              />
            </el-form-item>
            <el-form-item class="glass-form-row">
              <el-checkbox v-model="registerForm.is_admin">
                设为管理员（首次注册建议勾选）
              </el-checkbox>
            </el-form-item>
            <el-button
              type="primary"
              size="large"
              class="login-submit"
              :loading="loading"
              @click="handleRegister"
            >
              注册
            </el-button>
          </el-form>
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

const loginForm = ref({
  username: '',
  password: '',
})

const registerForm = ref({
  username: '',
  password: '',
  is_admin: false,
})

const handleLogin = async () => {
  if (!loginForm.value.username || !loginForm.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }

  loading.value = true
  try {
    const token = await authApi.login(loginForm.value.username, loginForm.value.password)
    localStorage.setItem('token', token.access_token)
    ElMessage.success('登录成功')

    // 获取用户信息
    const user = await authApi.me()
    localStorage.setItem('user', JSON.stringify(user))

    // 根据用户角色跳转
    if (user.is_admin) {
      router.push('/admin')
    } else {
      router.push('/order')
    }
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
    ElMessage.success('注册成功，请登录')
    activeTab.value = 'login'
    loginForm.value.username = registerForm.value.username
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '注册失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-mark {
  width: 58px;
  height: 58px;
  margin: 0 auto 12px;
  border-radius: 20px;
  display: grid;
  place-items: center;
  font-size: 26px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 12px 28px rgba(232, 163, 61, 0.22);
}

.login-tabs :deep(.el-tabs__header) {
  margin-bottom: 20px;
}

.login-submit {
  width: 100%;
  margin-top: 4px;
}
</style>
