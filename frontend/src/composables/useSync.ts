import { ref } from 'vue'
import {
  syncApi,
  menuApi,
  orderApi,
  usersApi,
  settingsApi,
  offlineGetVersion,
  offlineSetVersion,
  offlineSave,
  offlineSaveHistoryAll,
  offlineMergeMenus,
  offlineSetSyncAt,
  reportError,
} from '../api'
import { nasReachable } from './useConnectivity'

export const syncing = ref(false)
export const lastSyncAt = ref<string | null>(null)

const currentUser = (): any => {
  try {
    return JSON.parse(localStorage.getItem('user') || '{}')
  } catch {
    return {}
  }
}

/**
 * 与服务端比对各资源版本号，只拉取变化的资源写入缓存。
 * 铁律：先写数据缓存成功，再写本地版本号；否则数据没拉到但版本已更新，
 * 下次比对会误判为一致，缓存永远缺失。
 * 不抛错：离线或后端异常时静默跳过，页面继续用缓存。
 */
export async function syncAll(): Promise<void> {
  if (syncing.value || !nasReachable.value) return
  // 未登录时跳过，避免对受保护接口发无 token 请求触发 401 跳转
  try { if (!localStorage.getItem('token')) return } catch { return }
  syncing.value = true
  try {
    const state = await syncApi.state()
    const isAdmin = !!currentUser().is_admin
    const jobs: Array<{ key: string; run: () => Promise<void> }> = []

    if (state.menus !== offlineGetVersion('menus')) {
      jobs.push({
        key: 'menus',
        run: async () => {
          const list = await menuApi.list(undefined, true)
          offlineSave('/api/menus/', list)
          offlineMergeMenus(list, true)
          offlineSetVersion('menus', state.menus)
        },
      })
    }

    if (state.orders !== offlineGetVersion('orders')) {
      jobs.push({
        key: 'orders',
        run: async () => {
          // 四个视图全部刷新，离线时后厨/报餐/管理页都有完整数据
          const [active, mine, toClaim, all] = await Promise.all([
            orderApi.listActive(),
            orderApi.listMine(),
            orderApi.listToClaim(),
            isAdmin ? orderApi.listAll() : Promise.resolve(null),
          ])
          offlineSave('/api/orders/active', active)
          offlineSave('/api/orders/mine', mine)
          offlineSave('/api/orders/to-claim', toClaim)
          if (all) offlineSave('/api/orders/all', all)
          offlineSetVersion('orders', state.orders)
        },
      })
    }

    if (state.history !== offlineGetVersion('history')) {
      jobs.push({
        key: 'history',
        run: async () => {
          // 不传 year 时后端返回所有年份，离线切到往年也能显示格子图
          const data = await orderApi.history({})
          offlineSaveHistoryAll(data)
          offlineSetVersion('history', state.history)
        },
      })
    }

    if (state.users !== offlineGetVersion('users')) {
      jobs.push({
        key: 'users',
        run: async () => {
          const simple = await usersApi.listSimple()
          offlineSave('/api/users/simple', simple)
          if (isAdmin) {
            const all = await usersApi.list()
            offlineSave('/api/users/', all)
          }
          offlineSetVersion('users', state.users)
        },
      })
    }

    if (state.settings !== offlineGetVersion('settings')) {
      jobs.push({
        key: 'settings',
        run: async () => {
          if (isAdmin) {
            const mail = await settingsApi.getMail()
            offlineSave('/api/settings/mail', mail)
          }
          const notify = await settingsApi.getNotify()
          offlineSave('/api/settings/notify', notify)
          offlineSetVersion('settings', state.settings)
        },
      })
    }

    await Promise.all(jobs.map(j => j.run()))

    // 只有真正拉取了资源才更新时间戳，保证离线卡片显示的是数据写入时间
    if (jobs.length) {
      const now = new Date().toISOString()
      offlineSetSyncAt(now)
      lastSyncAt.value = now
      // 原生层立刻重绘桌面卡片，不等系统 30 分钟轮询
      try { (window as any).AndroidApp?.refreshWidget?.() } catch { /* 浏览器无桥，忽略 */ }
    }
  } catch (e: any) {
    // 同步失败不打扰用户：各页面仍按原逻辑读缓存 / 发请求
    reportError(e, '同步失败')
  } finally {
    syncing.value = false
  }
}
