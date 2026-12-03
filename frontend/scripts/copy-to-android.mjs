import fs from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const dist = path.join(root, 'dist')
const target = path.resolve(root, '../android/app/src/main/assets/public')

if (!fs.existsSync(path.join(dist, 'index.html'))) {
  throw new Error('dist 不存在，请先运行 build:apk')
}

function copyTree(from, to) {
  const stat = fs.statSync(from)
  if (stat.isDirectory()) {
    fs.mkdirSync(to, { recursive: true })
    for (const name of fs.readdirSync(from)) copyTree(path.join(from, name), path.join(to, name))
  } else {
    fs.mkdirSync(path.dirname(to), { recursive: true })
    fs.copyFileSync(from, to)
  }
}

fs.mkdirSync(target, { recursive: true })
for (const name of fs.readdirSync(dist)) {
  if (name === 'app-update.zip') continue
  copyTree(path.join(dist, name), path.join(target, name))
}
console.log('bundled assets copied to', target)
