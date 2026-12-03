import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { ZipArchive } from 'archiver'

const root = path.resolve(import.meta.dirname, '..')
const dist = path.join(root, 'dist')
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'))
const zipPath = path.join(dist, 'app-update.zip')
const versionPath = path.join(dist, 'version.json')

if (!fs.existsSync(path.join(dist, 'index.html'))) {
  throw new Error('dist 不存在，请先运行 vite build')
}

const zip = new ZipArchive({ zlib: { level: 9 } })
const chunks = []
zip.on('data', c => chunks.push(c))
const done = new Promise((resolve, reject) => {
  zip.on('end', resolve)
  zip.on('error', reject)
})
zip.glob('**/*', {
  cwd: dist,
  ignore: ['app-update.zip', 'version.json'],
})
await zip.finalize()
await done
const buffer = Buffer.concat(chunks)
fs.writeFileSync(zipPath, buffer)

const hash = crypto.createHash('sha256').update(buffer).digest('hex')
const version = {
  version: pkg.version,
  hash,
  size: buffer.length,
  builtAt: new Date().toISOString(),
}
fs.writeFileSync(versionPath, JSON.stringify(version, null, 2) + '\n')
console.log(`update package: ${buffer.length} bytes, sha256=${hash}`)
