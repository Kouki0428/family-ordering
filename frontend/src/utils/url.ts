/**
 * APK 内 WebView 用 file:// 加载本地页面，后端返回的 /api/... 图片地址
 * 需要拼成绝对地址才能显示。浏览器里保持原样，走同源代理。
 */
export function resolveAssetUrl(url?: string): string {
  if (!url) return ''
  if (/^https?:\/\//i.test(url) || url.startsWith('data:') || url.startsWith('blob:')) return url
  const base = ((window as any).__APP_API_BASE__ as string | undefined) || ''
  if (!base) return url
  return `${base.replace(/\/$/, '')}${url.startsWith('/') ? '' : '/'}${url}`
}
