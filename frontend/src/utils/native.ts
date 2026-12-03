export const isNativeApp = () => !!(window as any).__APP_NATIVE__

export function syncNativeUser(user?: any) {
  if (!isNativeApp()) return
  const info = user || JSON.parse(localStorage.getItem('user') || '{}')
  if (info?.id) (window as any).AndroidApp?.setUser?.(Number(info.id), info.username || '')
}

export function openNativeSettings() {
  if (isNativeApp()) (window as any).AndroidApp?.openSettings?.()
}
