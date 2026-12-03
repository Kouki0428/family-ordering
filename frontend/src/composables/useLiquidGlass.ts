/**
 * 真正的液态玻璃：按元素宽高比生成的胶囊法线位移场 + feDisplacementMap 作用于 backdrop-filter。
 * 参考实现：
 *   - shuding/liquid-glass   圆角矩形 SDF → canvas 位移贴图 → feImage
 *   - rdev/liquid-glass-react 边缘位移 + 弹性
 *   - 9und30/glassy-liquid   表面分级 + 降级策略
 *
 * 关键修正：位移贴图只编码「方向」（R/G 通道的相对偏移），位移幅度由 feDisplacementMap
 * 的 scale 以像素为单位控制。旧实现把采样点压向中心、且用正方形贴图拉伸到扁长 dock，
 * 导致网格线错位/锯齿、折射不像胶囊。新实现用胶囊 SDF 的法线，边缘沿法线折射、中心平坦。
 */

const SVG_NS = 'http://www.w3.org/2000/svg'
const XLINK_NS = 'http://www.w3.org/1999/xlink'
const MAP_SIZE = 160

function clamp01(t: number): number { return Math.max(0, Math.min(1, t)) }
function smoothStep(a: number, b: number, t: number): number {
  t = clamp01((t - a) / (b - a))
  return t * t * (3 - 2 * t)
}

/** 胶囊（圆角矩形）有符号距离场，值 <0 在内部、0 在边界 */
function roundedRectSDF(x: number, y: number, w: number, h: number, r: number): number {
  const qx = Math.abs(x) - w + r
  const qy = Math.abs(y) - h + r
  return Math.min(Math.max(qx, qy), 0) + Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) - r
}

/**
 * 生成胶囊法线位移场贴图。
 * @param aspect 元素宽高比（用于让 SDF 形状与元素一致，避免拉伸失真）
 * @param radiusRatio 圆角占高度一半的比例，1 = 全胶囊（两端半圆）
 * @param bandWidth 边缘折射带占半高的比例
 */
function generateNormalMap(aspect: number, radiusRatio = 1, bandWidth = 0.28): string {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = MAP_SIZE
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  const image = ctx.createImageData(MAP_SIZE, MAP_SIZE)

  const halfW = aspect / 2
  const halfH = 0.5
  const radius = halfH * radiusRatio

  const sdf = (px: number, py: number) => roundedRectSDF(px, py, halfW, halfH, radius)

  for (let y = 0; y < MAP_SIZE; y++) {
    for (let x = 0; x < MAP_SIZE; x++) {
      // 归一化到元素坐标系；x 按宽高比缩放，SDF 形状与元素一致
      const px = ((x + 0.5) / MAP_SIZE - 0.5) * aspect
      const py = (y + 0.5) / MAP_SIZE - 0.5
      const d = sdf(px, py)

      // 边缘带内强度 0→1（从内向外），带外为 1；中心平坦
      const intensity = smoothStep(-halfH * bandWidth, 0, d)
      // SDF 数值梯度即外法线；位移沿法线方向，让背景在边缘被「推弯」
      const eps = 0.002
      const nx = sdf(px + eps, py) - sdf(px - eps, py)
      const ny = sdf(px, py + eps) - sdf(px, py - eps)
      const len = Math.hypot(nx, ny) || 1

      const i = (y * MAP_SIZE + x) * 4
      image.data[i] = 127.5 + (nx / len) * intensity * 127.5
      image.data[i + 1] = 127.5 + (ny / len) * intensity * 127.5
      image.data[i + 2] = 128
      image.data[i + 3] = 255
    }
  }
  ctx.putImageData(image, 0, 0)
  return canvas.toDataURL('image/png')
}

function el<K extends keyof SVGElementTagNameMap>(tag: K): SVGElementTagNameMap[K] {
  return document.createElementNS(SVG_NS, tag)
}

/**
 * 构造折射滤镜。scale 为边缘最大位移像素，需与元素尺寸匹配：
 * 过大（>30px）会把网格线拉扯错位；胶囊/dock 用 12~16px 更自然。
 */
function buildFilter(id: string, mapUrl: string, scale: number): SVGFilterElement {
  const filter = el('filter')
  filter.setAttribute('id', id)
  filter.setAttribute('x', '-10%')
  filter.setAttribute('y', '-10%')
  filter.setAttribute('width', '120%')
  filter.setAttribute('height', '120%')
  filter.setAttribute('color-interpolation-filters', 'sRGB')

  const image = el('feImage')
  image.setAttribute('x', '0')
  image.setAttribute('y', '0')
  image.setAttribute('width', '100%')
  image.setAttribute('height', '100%')
  image.setAttribute('preserveAspectRatio', 'none')
  image.setAttribute('result', 'MAP')
  image.setAttributeNS(XLINK_NS, 'href', mapUrl)
  image.setAttribute('href', mapUrl)
  filter.appendChild(image)

  const disp = el('feDisplacementMap')
  disp.setAttribute('in', 'SourceGraphic')
  disp.setAttribute('in2', 'MAP')
  disp.setAttribute('scale', String(scale))
  disp.setAttribute('xChannelSelector', 'R')
  disp.setAttribute('yChannelSelector', 'G')
  filter.appendChild(disp)
  return filter
}

let installed = false

/** 在应用挂载前注入液态玻璃滤镜；重复调用安全 */
export function installLiquidGlass(): void {
  if (installed || typeof document === 'undefined') return
  installed = true

  const svg = el('svg')
  svg.setAttribute('width', '0')
  svg.setAttribute('height', '0')
  svg.setAttribute('aria-hidden', 'true')
  svg.style.cssText = 'position:absolute;pointer-events:none;overflow:hidden'
  const defs = el('defs')

  // 各自按目标形状生成法线场：dock 用扁长胶囊，卡片用宽圆角矩形，滑块用小胶囊
  const dockMap = generateNormalMap(7.4, 1, 0.34)
  const softMap = generateNormalMap(3.2, 1, 0.32)
  const cardMap = generateNormalMap(3.6, 0.34, 0.16)
  const thumbMap = generateNormalMap(2.4, 1, 0.34)

  defs.appendChild(buildFilter('lg-refract', cardMap, 24))
  defs.appendChild(buildFilter('lg-refract-soft', softMap, 20))
  defs.appendChild(buildFilter('lg-refract-dock', dockMap, 22))
  defs.appendChild(buildFilter('lg-refract-thumb', thumbMap, 14))
  svg.appendChild(defs)
  document.body.appendChild(svg)
}
