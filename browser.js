import { PGlite } from './pg/index.js'

const seconds = () => Date.now()/1000
const interval = 60
let db, nextDue, raw

async function textFile(path) {
  const res = await fetch(path)
  if (!res.ok) throw new Error(path)
  return res.text()
}

export async function start(input) {
  const [schema, query] = await Promise.all([textFile('postgres.sql'), textFile('screen.sql')])
  db = new PGlite()
  await db.exec(schema.replace('/* SCREEN_QUERY */',query.trim().replace(/;$/,'')))
  raw = input.map(({symbol,day,close,volume}) => ({symbol,day,close,volume}))
  return run('startup')
}

export async function run(fault) {
  const timer = fault === 'timer'
  const trigger = timer || fault === 'startup' ? fault : fault === 'none' ? 'manual' : 'drill'
  const input = fault === 'duplicate' ? [...raw, raw[0]] : fault === 'gap' ? raw.slice(1) : raw
  await db.query('SELECT market_lab.process_batch($1, $2::jsonb, NULL)', [trigger,JSON.stringify(input)])
  if (timer || !nextDue) nextDue = seconds()+interval
  const {status} = (await db.query('SELECT status FROM market_lab.dashboard')).rows[0]
  const warn = status.alerts.some(a => !a.resolved_by)
  if (!status.version) throw new Error('Missing snapshot')
  const rows = (await db.query('SELECT payload FROM market_lab.snapshot ORDER BY symbol,day')).rows
  window.marketSnapshot = {version:status.version,rows:rows.map(r=>r.payload)}
  return {...status,source:'fixture',engine:'PostgreSQL',health:warn?'degraded':'ok',interval,next_due:nextDue}
}
