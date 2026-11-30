import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { parseArgs } from 'node:util'

const { values } = parseArgs({ options: {
  help: { type: 'boolean' }, version: { type: 'string', default: '0.23.4' },
  'payload-only': { type: 'boolean' }, 'skip-payload': { type: 'boolean' },
} })
if (values.help) {
  console.log('Build offline employee EXE: --version 0.23.4 [--payload-only | --skip-payload]')
  process.exit(0)
}
if (process.platform !== 'win32' || process.arch !== 'x64') throw new Error('Use Windows x64 to build this installer')
if (Number(process.versions.node.split('.')[0]) < 26) throw new Error('Node 26 or newer is required on the build host')
if (!/^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$/.test(values.version)) throw new Error('Invalid version')
if (values['payload-only'] && values['skip-payload']) throw new Error('Choose payload-only or skip-payload')
const app = path.resolve(import.meta.dirname, '..')
const root = path.resolve(app, '../..')
// Activation may expose Python on PATH without HERMES_PYTHON. Resolve it once
// and pass the absolute path to every build helper.
const python = process.env.HERMES_PYTHON || execFileSync('python', ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8' }).trim()
const env = { ...process.env, HERMES_PYTHON: python, HERMES_DESKTOP_VARIANT: 'bundled' }
const run = (file, args) => execFileSync(file, args, { cwd: app, env, stdio: 'inherit' })
const payload = path.join(app, 'build/employee-payload')
if (!values['skip-payload']) run(python, [path.join(root, 'scripts/bundles/employee.py'), '--out', payload])
const marker = path.join(payload, 'hermes-agent/employee-runtime.json')
if (!fs.existsSync(marker)) throw new Error('No completed employee payload; run without --skip-payload')
if (!values['payload-only']) {
  run(process.execPath, ['scripts/build.mjs', '--payload', payload])
  run(process.execPath, ['scripts/run-electron-builder.mjs', '--win', 'nsis', '--x64', '--publish', 'never',
    `-c.extraMetadata.version=${values.version}`])
  console.log(`Installer: ${path.join(app, 'release', `HermesEmployee-${values.version}-win-x64-full.exe`)}`)
}
