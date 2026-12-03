/**
 * 真正的液态玻璃：基于 SDF 的位移贴图 + feDisplacementMap 作用于 backdrop-filter。
 * 参考实现：
 *   - shuding/liquid-glass   圆角矩形 SDF → canvas 位移贴图 → feImage
 *   - rdev/liquid-glass-react RGB 三通道位移做色散、边缘遮罩
 *   - 9und30/glassy-liquid   表面分级 + 降级策略
 *
 * 位移贴图在启动时生成一次并内联为 dataURL，运行时零依赖、零网络请求。
 * 中心位移为 0（中性灰），只有圆角边缘弯折——这正是 Apple 液态玻璃的光学特征。
 */

const SVG_NS = 'http://www.w3.org/2000/svg'
const XLINK_NS = 'http://www.w3.org/1999/xlink'
const MAP_SIZE = 144

function smoothStep(a: number, b: number, t: number): number {
  t = Math.max(0, Math.min(1, (t - a) / (b - a)))
  return t * t * (3 - 2 * t)
}

function roundedRectSDF(x: number, y: number, w: number, h: number, r: number): number {
  const qx = Math.abs(x) - w + r
  const qy = Math.abs(y) - h + r
  return Math.min(Math.max(qx, qy), 0)
    + Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) - r
}

/** 生成圆角矩形折射位移贴图：边缘向中心弯折，中心保持平坦 */
function generateDisplacementMap(size = MAP_SIZE, radius = 0.46): string {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  const image = ctx.createImageData(size, size)

  const raw: number[] = []
  let max = 0
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const ix = x / size - 0.5
      const iy = y / size - 0.5
      // 边缘带越强，背景被拉伸得越多；中心平坦不折射
      const edge = roundedRectSDF(ix, iy, 0.34, 0.34, radius)
      const bent = smoothStep(0.42, -0.04, edge)
      const scaled = smoothStep(0, 1, bent)
      const dx = (ix * scaled + 0.5) * size - x
      const dy = (iy * scaled + 0.5) * size - y
      max = Math.max(max, Math.abs(dx), Math.abs(dy))
      raw.push(dx, dy)
    }
  }
  max = Math.max(1, max * 0.5)

  let k = 0
  for (let i = 0; i < image.data.length; i += 4) {
    const dx = raw[k++] / max
    const dy = raw[k++] / max
    // 128 为中性（不位移）；RGB 都用同一张图，feDisplacementMap 取 R/G
    image.data[i] = 127.5 + dx * 127.5
    image.data[i + 1] = 127.5 + dy * 127.5
    image.data[i + 2] = 127.5 + dy * 127.5
    image.data[i + 3] = 255
  }
  ctx.putImageData(image, 0, 0)
  return canvas.toDataURL('image/png')
}

function el<K extends keyof SVGElementTagNameMap>(tag: K): SVGElementTagNameMap[K] {
  return document.createElementNS(SVG_NS, tag)
}

/**
 * 构造一个折射滤镜：三通道分别位移，产生真实边缘折射 + 轻微色散。
 * @param scale 位移强度（像素），越大边缘弯折越明显
 */
function buildFilter(id: string, mapUrl: string, scale: number): SVGFilterElement {
  const filter = el('filter')
  filter.setAttribute('id', id)
  filter.setAttribute('x', '-12%')
  filter.setAttribute('y', '-12%')
  filter.setAttribute('width', '124%')
  filter.setAttribute('height', '124%')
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

  // 单次位移即可产生真实边缘折射。三通道 feBlend(screen) 合成在浅色背景下
  // 会把 alpha 叠成灰色（实测新增菜品卡变深灰），故不在生产路径使用。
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

  const mapUrl = generateDisplacementMap()
  // 卡片/面板：明显折射；胶囊/dock：柔和折射；选中滑块：极轻折射
  defs.appendChild(buildFilter('lg-refract', mapUrl, 56))
  defs.appendChild(buildFilter('lg-refract-soft', mapUrl, 36))
  defs.appendChild(buildFilter('lg-refract-thumb', mapUrl, 18))
  svg.appendChild(defs)
  document.body.appendChild(svg)
}
