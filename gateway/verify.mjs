// Checks that the landing gateway and AgroGuard are wired to the right running services.
// Run while `npm run start` is up.
import { loadConfig, probe } from './config.mjs'

const { gateway, apps } = loadConfig()
const landing = `http://${gateway.host}:${gateway.port}/`
let failures = 0

function check(ok, message) {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${message}`)
  if (!ok) failures += 1
}

const landingResponse = await fetch(landing)
check(
  landingResponse.redirected && landingResponse.url === apps.agroguard.url,
  `${landing} forwards to the AgroGuard landing page (${apps.agroguard.url}) without a redirect loop`,
)

const served = await (await fetch(new URL('/apps.json', landing))).json()

for (const [id, app] of Object.entries(apps)) {
  check(served[id]?.url === app.url, `${app.label} entry in /apps.json matches gateway.config.json`)

  if (app.url) {
    const ui = await probe(served[id].url, app.fingerprint)
    check(ui.up && ui.matches, `${served[id].url} serves ${app.label} (found ${app.fingerprint})`)
  }

  const api = await probe(app.apiUrl)
  check(api.up, `${app.label} answers at ${app.apiUrl}`)
}

const landingSource = await (await fetch(new URL('/src/LandingPage.jsx', apps.agroguard.url))).text()
check(landingSource.includes('open-agroguard'), 'AgroGuard landing page keeps its "Explore the dashboard" action')

const agroguard = await (await fetch(apps.agroguard.url)).text()
check(
  agroguard.includes('name="application-name" content="AgroGuard"'),
  'AgroGuard entry point serves the AgroGuard application',
)

const viaGuard = await (await fetch(new URL('/api/v1/health', apps.agroguard.url))).json().catch(() => null)
check(viaGuard?.status !== undefined, `AgroGuard frontend proxy reaches AgroGuard API (${JSON.stringify(viaGuard)})`)

const diseaseApi = await probe(apps.agroguard.diseaseApiUrl)
check(diseaseApi.up, `Disease detection service answers at ${apps.agroguard.diseaseApiUrl}`)
const diseaseViaGuard = await fetch(new URL('/api/v1/ml/predict', apps.agroguard.url))
check(diseaseViaGuard.status === 405, `AgroGuard frontend proxies /api/v1/ml to the disease service (HTTP ${diseaseViaGuard.status})`)
const healthUpdates = await fetch(new URL('/api/v1/health-updates?limit=1', apps.agroguard.url))
check(healthUpdates.ok, `Health updates are readable from MongoDB (HTTP ${healthUpdates.status})`)

console.log(failures ? `\n${failures} check(s) failed` : '\nAll checks passed')
process.exitCode = failures ? 1 : 0
