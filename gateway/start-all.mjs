// Starts AgroGuard's frontend, backend, optional disease detection service, and landing gateway.
import { existsSync } from 'node:fs'
import { spawn, spawnSync } from 'node:child_process'
import { connect } from 'node:net'
import { join, resolve } from 'node:path'
import { here, loadConfig, probe } from './config.mjs'

const { apps } = loadConfig()
const win = process.platform === 'win32'

function resolvePython(name, envVar, backendDir) {
  const configured = process.env[envVar]
  if (configured) {
    if (!existsSync(configured)) {
      console.error(
        `[setup] ${envVar}="${configured}" (from gateway/.env or your shell) does not exist.\n` +
          `        Fix the path, or remove it to fall back to ${backendDir}'s own .venv.`,
      )
      process.exit(1)
    }
    return configured
  }
  const venvPython = resolve(backendDir, '.venv', win ? 'Scripts/python.exe' : 'bin/python')
  if (existsSync(venvPython)) return venvPython
  console.error(
    `[setup] No Python interpreter found for ${name}.\n` +
      `        Expected a venv at ${venvPython} (see README "One-time setup"),\n` +
      `        or set ${envVar} in gateway/.env to an existing interpreter (see gateway/.env.example).`,
  )
  process.exit(1)
}

const agroguardPython = resolvePython('agroguard', 'AGROGUARD_PYTHON', apps.agroguard.backendDir)
console.log(`[setup] agroguard interpreter: ${agroguardPython}`)

function pythonCanRunDisease(pythonPath) {
  if (!pythonPath || !existsSync(pythonPath)) return false
  const res = spawnSync(
    pythonPath,
    [
      '-c',
      "import importlib.util, sys; mods = ('uvicorn', 'fastapi', 'multipart', 'torch', 'torchvision', 'PIL', 'numpy'); sys.exit(0 if all(importlib.util.find_spec(m) for m in mods) else 1)",
    ],
    { stdio: 'ignore' },
  )
  return res.status === 0
}

// Plant disease detection is its own service (the 5-group classifier in
// plant_disease_detection/), served on :8001. It is optional: if it is already
// running it is left alone, and if it has no interpreter or crashes, everything
// else keeps working and only disease detection reports it unreachable.
const diseaseDir = resolve(here, '..', 'plant_disease_detection')
const diseasePort = new URL(apps.agroguard.diseaseApiUrl).port || '8001'
const disease = await probe(apps.agroguard.diseaseApiUrl)
const configuredDiseasePython = process.env.DISEASE_PYTHON
const localDiseasePython = resolve(diseaseDir, '.venv', win ? 'Scripts/python.exe' : 'bin/python')
let diseasePython = ''
let startDisease = false
if (disease.up) {
  console.log(`[setup] disease detection service: ${apps.agroguard.diseaseApiUrl} is already up, leaving it running`)
} else if (configuredDiseasePython) {
  if (pythonCanRunDisease(configuredDiseasePython)) {
    diseasePython = configuredDiseasePython
    startDisease = true
    console.log(`[setup] disease detection interpreter: ${diseasePython} (starting it on :${diseasePort})`)
  } else {
    console.log(
      `[setup] WARNING DISEASE_PYTHON="${configuredDiseasePython}" does not exist or is missing required packages (uvicorn, fastapi, python-multipart, torch, torchvision, Pillow, numpy).`,
    )
  }
} else if (pythonCanRunDisease(localDiseasePython)) {
  diseasePython = localDiseasePython
  startDisease = true
  console.log(`[setup] disease detection interpreter: ${diseasePython} (starting it on :${diseasePort})`)
} else if (pythonCanRunDisease(agroguardPython)) {
  diseasePython = agroguardPython
  startDisease = true
  const reason = existsSync(localDiseasePython)
    ? `${localDiseasePython} is missing required packages`
    : `${localDiseasePython} not found`
  console.log(
    `[setup] disease detection interpreter: ${diseasePython} (${reason}; reusing agroguard .venv on :${diseasePort})`,
  )
} else {
  console.log(
    `[setup] WARNING disease detection service not reachable at ${apps.agroguard.diseaseApiUrl} and no interpreter with its dependencies was found.\n` +
      '        Install plant_disease_detection/requirements.txt into plant_disease_detection/.venv or set DISEASE_PYTHON in gateway/.env.',
  )
}

function portOpen(port, host = '127.0.0.1') {
  return new Promise((done) => {
    const socket = connect({ host, port, timeout: 1500 })
    socket.once('connect', () => { socket.destroy(); done(true) })
    socket.once('timeout', () => { socket.destroy(); done(false) })
    socket.once('error', () => done(false))
  })
}

const OWN_PORTS = { 5173: 'agroguard-web', 8000: 'agroguard-api', 4000: 'gateway' }
const busy = []
for (const [port, name] of Object.entries(OWN_PORTS)) {
  if ((await portOpen(Number(port))) || (await portOpen(Number(port), '::1'))) busy.push(`${port} (${name})`)
}
if (busy.length) {
  console.error(
    `[setup] Already in use: ${busy.join(', ')}.\n` +
      '        Another copy of this workspace (or another app) is still running.\n' +
      '        Stop it with `npm run stop`, then run `npm run start` again.',
  )
  process.exit(1)
}

const postgresUp = (await portOpen(5432)) || (await portOpen(5432, '::1'))
console.log(
  postgresUp
    ? '[setup] PostgreSQL (AgroGuard): 127.0.0.1:5432 is up'
    : '[setup] WARNING PostgreSQL not reachable on 127.0.0.1:5432 — AgroGuard database routes will fail.\n' +
        '        Start both local databases from the workspace root: docker compose up -d',
)
const mongoUp = (await portOpen(27017)) || (await portOpen(27017, '::1'))
console.log(
  mongoUp
    ? '[setup] MongoDB (health updates & chat): 127.0.0.1:27017 is up'
    : '[setup] WARNING MongoDB not reachable on 127.0.0.1:27017 — Health Updates and chat history will not save.\n' +
        '        Start local services from the workspace root: docker compose up -d postgres mongo redis',
)
const redisUp = (await portOpen(6379)) || (await portOpen(6379, '::1'))
console.log(
  redisUp
    ? '[setup] Redis (JWT sessions & revocation): 127.0.0.1:6379 is up'
    : '[setup] WARNING Redis not reachable on 127.0.0.1:6379 — JWT authentication and session revocation will fail.\n' +
        '        Start local services from the workspace root: docker compose up -d postgres mongo redis',
)

function withPythonPath(entry) {
  const existing = process.env.PYTHONPATH || ''
  const sep = win ? ';' : ':'
  return { PYTHONPATH: existing ? `${entry}${sep}${existing}` : entry }
}

const processes = [
  {
    name: 'agroguard-web',
    command: 'npm',
    args: ['run', 'dev'],
    cwd: apps.agroguard.frontendDir,
    shell: win,
  },
  {
    name: 'agroguard-api',
    command: agroguardPython,
    args: [
      '-m',
      'uvicorn',
      'app.main:app',
      '--reload',
      '--reload-dir',
      'src',
      '--host',
      '127.0.0.1',
      '--port',
      '8000',
    ],
    cwd: apps.agroguard.backendDir,
    env: withPythonPath(resolve(apps.agroguard.backendDir, 'src')),
  },
  { name: 'gateway', command: process.execPath, args: [join(here, 'server.mjs')], cwd: here },
]
if (startDisease) {
  processes.push({
    name: 'disease-api',
    command: diseasePython,
    args: ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', diseasePort],
    cwd: diseaseDir,
    env: withPythonPath(resolve(diseaseDir, 'src')),
    optional: true,
  })
}

const children = []
let stopping = false

function prefix(name, stream, target) {
  let buffer = ''
  stream.on('data', (chunk) => {
    buffer += chunk
    const lines = buffer.split(/\r?\n/)
    buffer = lines.pop()
    for (const line of lines) target.write(`[${name}] ${line}\n`)
  })
}

function stopAll(code) {
  if (stopping) return
  stopping = true
  for (const child of children) {
    if (child.exitCode !== null) continue
    if (win) spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    else child.kill('SIGTERM')
  }
  process.exit(code)
}

for (const spec of processes) {
  const child = spawn(spec.command, spec.args, {
    cwd: spec.cwd,
    shell: spec.shell ?? false,
    env: { ...process.env, ...spec.env },
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  prefix(spec.name, child.stdout, process.stdout)
  prefix(spec.name, child.stderr, process.stderr)
  child.on('error', (error) => console.error(`[${spec.name}] failed to start: ${error.message}`))
  child.on('exit', (code) => {
    console.error(`[${spec.name}] exited with code ${code}`)
    if (spec.optional) return
    stopAll(code ?? 1)
  })
  children.push(child)
}

process.on('SIGINT', () => stopAll(0))
process.on('SIGTERM', () => stopAll(0))
