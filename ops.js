const $ = id => document.getElementById(id)
const api = document.documentElement.dataset.mode === 'live'
let browser = document.documentElement.dataset.mode === 'browser' && !location.search.includes('replay=1')
let live = api || browser, pg
const repo = 'https://github.com/supeer-shz/market-lab'
let ja = new URLSearchParams(location.search).get('lang') === 'ja'
const t = pair => pair.split('|')[Number(ja)]
let step = 0, state = null, pending = false, disconnected = false
const messages = {
  DUPLICATE: '同一代码的交易日重复。请检查来源是否重复导入。|銘柄と取引日の組が重複しています。二重取込を確認してください。',
  COVERAGE: '代码或交易日不完整。每组须覆盖 D01 至 D80。|銘柄または日付が不足しています。各銘柄の D01〜D80 を確認してください。',
  INPUT: '无法读取输入，请检查 CSV 路径及列类型。|CSV の場所と列の型を確認してください。',
  FORMAT: 'CSV 表头不匹配。|CSV のヘッダーが一致しません。',
  RANGE: '收盘价或成交量超出允许范围。|終値または出来高が範囲外です。',
  INTERRUPTED: '上次运行中断，请重新执行。|前回の処理が中断されました。再実行してください。',
  INTERNAL: '内部异常，请查看服务日志。|内部エラーです。ログを確認してください。'
}
const triggers = {manual:'手动|手動', timer:'定时|定期', drill:'故障演练|障害訓練', startup:'启动|起動'}
const outcomes = {failed:'失败|失敗', success:'成功|成功', running:'执行中|実行中'}
const time = ts => new Date(ts * 1000).toLocaleTimeString('en-GB')
const version = id => id ? '#' + String(id).padStart(3,'0') : '—'

function translate(){
  document.documentElement.lang = ja ? 'ja' : 'zh-CN'
  document.querySelectorAll('[data-t]').forEach(el => el.textContent = t(el.dataset.t))
  $('lang').textContent = ja ? '中文' : '日本語'
  $('home').href = 'index.html'+(ja ? '?lang=ja' : '')
  $('screen').href = $('home').href+'#demo'
  $('mode').textContent = browser ? t('浏览器 PostgreSQL|ブラウザ内 PostgreSQL') : api ? (location.hostname.endsWith('.onrender.com') ? 'Render · FastAPI' : 'FastAPI') : t('历史回放 · 非实时|記録再生 · 非リアルタイム')
  $('actionTitle').textContent = live ? t('运行任务|ジョブ実行') : t('故障与恢复回放|障害と復旧の記録')
  $('links').innerHTML = api
    ? '<a href="/api/screen?day=80&limit=5">GET /api/screen ↗</a><a href="/health">/health ↗</a><a href="/metrics">/metrics ↗</a><a href="/docs">Swagger UI ↗</a>'
    : '<a href="https://github.com/supeer-shz/market-lab#quickstart">'+t('启动本地 FastAPI ↗|ローカルで起動 ↗')+'</a><a href="https://github.com/supeer-shz/market-lab/blob/main/store.py">SQLite ↗</a>'
  if (browser) {
    $('links').innerHTML = '<button id="seeRows">'+t('查询 D80 数据|D80 を照会')+'</button><button id="seeState">'+t('查看运行数据|状態を表示')+'</button><a href="'+repo+'/actions/workflows/ci.yml">Docker CI ↗</a><a href="'+repo+'/blob/main/postgres.sql">SQL ↗</a>'
    $('links').insertAdjacentHTML('afterbegin','<a href="https://market-lab-vkk9.onrender.com/ops.html'+(ja?'?lang=ja':'')+'">'+t('云端 API 演示 ↗|クラウド版 ↗')+'</a>')
    $('seeRows').onclick = () => inspect('D80',window.marketSnapshot?.rows.filter(r=>r.day===80))
    $('seeState').onclick = () => inspect('PostgreSQL',state)
    if(!state) {
      $('health').textContent=t('正在初始化 PostgreSQL…|PostgreSQL を準備中…')
      $('guide').textContent=t('首次打开需要下载数据库引擎，请稍候。|初回はデータベースを読み込みます。')
    }
  }
  draw()
}
function inspect(title, data) {
  if (!state) return
  $('inspectTitle').textContent=title
  $('viewer').hidden=!!data
  $('json').hidden=!data
  if (data) $('json').textContent=JSON.stringify(data,null,2)
  else $('viewer').src='index.html?snapshot=1'+(ja?'&lang=ja':'')+'#demo'
  $('inspect').showModal()
}
$('dismiss').onclick=()=>$('inspect').close()
$('screen').onclick=e=>{
  if (browser && state) {
    e.preventDefault()
    inspect(t('筛选实验室|抽出画面'))
  }
}
function draw(){
  if (!state) return
  const s = state, last = s.runs[0], issue = s.health !== 'ok'
  $('health').className = issue || disconnected ? 'warn' : ''
  $('health').textContent = disconnected ? t('连接中断 · 上次状态|接続切れ · 前回の状態')
    : !issue ? t('运行正常|正常稼働')
    : s.version ? t('运行异常 · 保留上次快照|異常 · 前回データを保持') : t('暂无可用数据|有効データなし')
  $('clock').textContent = live ? t('间隔 |間隔 ')+s.interval+'s · '+t('下次 |次回 ')+time(s.next_due)
    : t('录制于 |記録日 ')+new Date(last.started*1000).toLocaleDateString(ja?'ja-JP':'zh-CN')+' · '+(step+1)+' / 3'
  $('source').textContent = s.source === 'csv' ? 'CSV' : t('模拟 · 3 × 80|架空 · 3 × 80')
  $('validation').textContent = last.error || (last.state==='running' ? '…' : 'PASS')
  $('snapshot').textContent = (s.engine || 'SQLite')+' '+version(s.version)
  $('rows').textContent = s.records
  $('total').textContent = s.total
  $('failed').textContent = s.failures
  $('duration').textContent = last.duration_ms == null ? '—' : last.duration_ms+' ms'
  $('runs').innerHTML = s.runs.map(r => `<tr>
    <td>${version(r.id)}</td><td>${time(r.started)}</td><td>${t(triggers[r.trigger])}</td>
    <td><span class="${r.error?'bad':'good'}">${t(outcomes[r.state])}</span></td>
    <td>${r.records}</td><td>${r.duration_ms ?? '—'}</td></tr>`).join('')
  const warnings = []
  if (s.overdue) warnings.push(t('定时任务逾期|定期処理の遅延'))
  if (s.stale) warnings.push(t('快照缺失或过期|データなし、または期限切れ'))
  $('open').textContent = (warnings.length+s.alerts.filter(a=>!a.resolved_by).length)+' OPEN'
  $('alerts').innerHTML = warnings.map(w=>'<div class="issue">'+w+'</div>').join('')+
    s.alerts.map(a=>`<div class="${a.resolved_by?'':'issue'}">
      <b>${a.code} × ${a.occurrences}</b><p>${t(messages[a.code])}</p>
      <p>${version(a.first_run)} · ${a.resolved_by ? t('已恢复 |復旧 ')+version(a.resolved_by) : t('待恢复|未解決')}</p></div>`).join('')
  if (!s.alerts.length && !warnings.length) $('alerts').textContent = t('暂无异常记录|アラート履歴なし')
  $('guide').textContent = live
    ? t('故障仅作用于本次输入。正常批次成功后自动关闭告警。|障害は今回の入力にのみ適用されます。次の成功時にアラートを閉じます。')
    : t(['本地程序的实测记录。下一步查看重复数据如何触发告警。|ローカルの実行記録です。次に重複データの検出を確認します。',
         '批次 #002 写入 0 行。筛选仍使用 #001 的 240 行。|#002 の書込は 0 行。#001 の 240 行を保持しています。',
         '批次 #003 恢复成功。历史失败仍可追溯。|#003 で復旧しました。失敗履歴は残ります。'][step])
  if (browser) $('guide').textContent=t('本页独立运行，每 60 秒自动执行。刷新会重置记录。|このページで 60 秒ごとに実行します。再読み込みで履歴が消えます。')
  if (api && location.hostname.endsWith('.onrender.com')) {
    $('guide').textContent=t('共享演示环境。故障仅影响当前批次，正常运行可关闭告警。|共有デモです。障害は今回の入力だけに適用され、正常実行で復旧します。')
  }
  const actions = live ? [['duplicate','注入重复|重複を挿入'],['gap','模拟缺行|欠損を挿入'],['none','运行正常批次|正常実行']]
    : [step>0 && ['prev','上一步|戻る'],['next',['查看故障 →|障害を見る →','查看恢复 →|復旧を見る →','重新回放 ↺|最初に戻る ↺'][step]]]
  const html = actions.filter(Boolean).map(([id,label])=>'<button data-action="'+id+'">'+t(label)+'</button>').join('')
  if ($('actions').innerHTML !== html) $('actions').innerHTML = html
}
async function load(fault){
  if (!live) { state = frames[step]; draw(); return }
  if (pending) return
  pending = true
  try {
    if (browser) {
      if (!pg) {
        pg=await import('./browser.js')
        state=await pg.start(bars)
      } else if (fault || Date.now()/1000 >= state.next_due) {
        state=await pg.run(fault || 'timer')
      }
      return
    }
    if (fault) {
      for(const b of $('actions').children) b.disabled = true
      const response = await fetch('/api/runs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({fault}),signal:AbortSignal.timeout(15000)})
      if (!response.ok) throw Error(response.status)
    }
    const response = await fetch('/api/status',{signal:AbortSignal.timeout(5000)})
    if (!response.ok) throw Error(response.status)
    state = await response.json()
    disconnected = false
    $('error').hidden = true
  } catch(e) {
    if (browser) {
      console.error(e)
      live=browser=false
      state=frames[0]
      translate()
      $('error').hidden=false
      $('error').textContent=t('数据库初始化或执行失败，已切换至历史回放。|データベースエラーのため記録再生に切り替えました。')
      return
    }
    if (e.message === '429') {
      $('error').hidden=false
      $('error').textContent=t('演示操作频繁，请一分钟后再试。|操作回数が上限に達しました。1 分後に再試行してください。')
      return
    }
    disconnected = e.message !== '409'
    $('error').hidden = false
    $('error').textContent = disconnected ? t('请求失败，正在重连。|通信に失敗しました。再接続中です。') : t('任务正在执行，请稍后重试。|実行中です。しばらくお待ちください。')
  } finally {
    pending = false
    for(const b of $('actions').children) b.disabled = false
    draw()
  }
}
$('lang').onclick = () => { ja=!ja; translate() }
$('actions').onclick = e => {
  const id = e.target.dataset.action
  if (!id) return
  if (!live) step = id==='prev' ? Math.max(0,step-1) : (step+1)%frames.length
  load(id)
}
translate()
load()
if (live) setInterval(()=>{if(live && !document.hidden)load()},api?10000:3000)
