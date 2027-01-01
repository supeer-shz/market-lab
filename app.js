if (window.parent !== window && new URLSearchParams(location.search).has('snapshot')) {
 document.body.classList.add('embedded')
 const liveData = window.parent.marketSnapshot
 if (liveData) {
  bars.splice(0,bars.length,...liveData.rows)
  window.batchVersion=liveData.version
  window.csvMode=false
 }
}
const $ = id => document.getElementById(id)
let ja = new URLSearchParams(location.search).get('lang') === 'ja'
let symbol = 'A'
const t = s => s.split('|')[Number(ja)]
const cases = [
 ['数据运行与异常恢复|データ運用と障害復旧','Docker · PostgreSQL · FastAPI','server.py / store.py / test_server.py',
 '本地 API 按固定间隔载入 3 组日线，检查重复、缺行和取值范围。只有整个批次通过校验，才会在同一事务中替换快照并关闭告警。|ローカル API が 3 銘柄の日足を定期的に取り込み、重複・欠損・値域を検査します。全件が合格した場合のみ、同一トランザクションでデータを入れ替え、アラートを閉じます。',
 '打开数据控制台，观察重复记录如何触发告警。云端版通过 Render 上的 FastAPI 连接 Neon PostgreSQL 17，浏览器版可独立运行。|運用パネルで重複検出時の動作を確認できます。クラウド版では Render 上の FastAPI から Neon の PostgreSQL 17 に接続します。ブラウザ版は独立して動作します。'],
 ['JPX 名单匹配|JPX の銘柄リスト照合','Requests · pandas · lxml','dataCollectionAll.py',
 '两份表的代码列分别叫「コード」和「銘柄コード」。先限定三个市场的日本国内股票，再按代码逐行比对，只保留貸借銘柄，最后补充网页字段并生成 Excel。|2 つの表でキーの列名が「コード」と「銘柄コード」に分かれていました。国内株を 3 市場に絞り、コードを 1 件ずつ照合して貸借銘柄だけを残し、Web の情報を加えて Excel に出力しました。',
 '原版双层循环会重复扫描名单。数据量增加时，可先对代码做类型统一和去重，再用集合查询。|元の二重ループでは同じ一覧を繰り返し走査します。件数が増えたら型を揃え、重複を除いた集合で照合できます。'],
 ['按指定日期补齐行情|銘柄別の株価履歴取得','yfinance · pandas','oldDataToNow.py',
 '每个代码的起始日期不同。工具逐行读取工作簿，从指定日期的前一天开始请求历史数据，补回代码和名称，按代码与日期排序后写入同一份文件。|銘柄ごとに開始日が異なるため、Excel を行ごとに読み、指定日の前日から履歴を取得しました。コードと銘柄名を付け直し、コード順・日付順で 1 ファイルにまとめました。',
 '原版会跳过空结果。要区分休市和请求失败，还需要交易日历和逐条下载日志。|元の処理は空の結果をスキップします。休場と取得失敗を区別するには、取引カレンダーと銘柄ごとのログが必要です。'],
 ['财报与均线桌面工具|決算と移動平均線の抽出ツール','Tkinter · pandas · Excel','jsfb_tactics_after.py / ydpj10_25_dcross.py / com_select_datas_base_new.py',
 '用 Tkinter 输入利润、成交额等条件。财报工具按公告后的营业日筛选，均线工具用 rolling 和 shift 比较相邻交易日。共用模块负责数据读取和报表着色。|Tkinter で利益や売買代金の条件を入力します。決算ツールは発表後の営業日で絞り込み、移動平均線ツールは rolling と shift で前日と比較します。データ取得と帳票の色分けは共通化しました。',
 '原脚本在回看期内找交叉，另查最新成交额，并对四价相同的行情放宽限制。上方演示只检查所选当天，统一应用门槛，便于逐项复核。|元の処理では期間内の交差と直近の売買代金を確認し、四本値が同じ場合は例外とします。デモでは検証しやすいように対象日を 1 日に固定し、下限を一律に適用します。'],
 ['新增演示 · 用 SQL 复核规则|新規デモ · SQL によるルール検証','Python · SQLite · unittest','pipeline.py / screen.sql / test_pipeline.py',
 '用固定种子生成 3 组各 80 天的模拟数据。SQLite 按代码分区计算窗口均值，窗口未满时保留空值。网页读取预计算结果，所以离线也能演示。|固定シードで 80 日分の架空データを 3 銘柄分作成しました。SQLite で銘柄ごとに移動平均を計算し、必要日数に満たない期間は NULL にします。計算済みの結果を使うため、オフラインでも動きます。',
 '以代码和交易日序号作为复合主键，拒绝重复记录。测试还会截掉未来数据重算，确认历史结果不变。|銘柄と取引日の連番を複合主キーとして重複を拒否します。将来のデータを除いて再計算し、過去の結果が変わらないこともテストします。']
]
function terrain(){
 const point=(i,j)=>{
   const peak=(x,y,w)=>Math.exp(-((i-x)**2+(j-y)**2)/w)
   const z=170*peak(23,13,47)+92*peak(11,23,36)+79*peak(31,28,29)+44*peak(8,7,23)+6*Math.sin(i*.55+j*.28)
   return [270+(i-j)*6.35,154+(i+j)*2.76-z,z]
 }
 let svg=''
 for(let j=0;j<40;j++)for(let i=0;i<40;i++){
   const p=point(i,j), corners=[p,point(i+1,j),point(i+1,j+1),point(i,j+1)]
   const light=95-p[2]*.26+(corners[1][2]-p[2])*.95
   svg+='<polygon points="'+corners.map(a=>a.slice(0,2).join(',')).join(' ')+'" fill="hsl(163 57% '+light+'%)" stroke="#007458" stroke-width=".65"/>'
 }
 for(const [i,j] of [[23,13],[11,23],[31,28]]){
   const [x,y]=point(i,j)
   svg+='<path d="M'+x+' '+y+'v-38" stroke="#123e36" stroke-dasharray="3 2"/><circle cx="'+x+'" cy="'+(y-38)+'" r="6" fill="#ff9a3c" stroke="white" stroke-width="2"/>'
 }
 $('terrain').innerHTML=svg
}
function plot(rows){
 const vals=rows.flatMap(r=>[r.close,r.fast,r.slow]).filter(Number.isFinite)
 const low=Math.floor(Math.min(...vals)/10)*10-10
 const step=Math.ceil((Math.max(...vals)-low+10)/40)*10
 const x=i=>50+i*578/(rows.length-1), y=v=>222-(v-low)*50/step
 let svg=''
 for(let i=0;i<5;i++){
  const v=low+i*step
  svg+='<path stroke="#e1ebe6" d="M50 '+y(v)+'h578"/><text x="0" y="'+(y(v)+5)+'">'+v+'</text>'
  const n=Math.round(i*(rows.length-1)/4)
  svg+='<text text-anchor="middle" x="'+x(n)+'" y="249">D'+rows[n].day+'</text>'
 }
 for(const [key,color] of [['close','#008766'],['fast','#f49a34'],['slow','#7064cf']]){
  const points=rows.map((r,i)=>r[key]==null?'':x(i)+','+y(r[key])).join(' ')
  svg+='<polyline fill="none" stroke="'+color+'" stroke-width="2.8" stroke-linejoin="round" points="'+points+'"/><circle cx="628" cy="'+y(rows.at(-1)[key])+'" r="4" fill="'+color+'"/>'
 }
 $('plot').innerHTML='<g font-size="15" fill="#61776e">'+svg+'</g>'
}
function render(){
 const url='ops.html'+(ja?'?lang=ja':'')
 $('opsLink').href=location.hostname==='supeer-shz.github.io' ? 'https://market-lab-vkk9.onrender.com/'+url : url
 $('opsNav').href=url
 if(typeof batchVersion!=='undefined'){
  $('source').textContent=(csvMode?'CSV':t('模拟数据|架空データ'))+' · #'+(batchVersion??'—')
  if(!bars.length){
   $('demo').innerHTML='<a href="'+url+'">'+t('暂无有效数据，前往控制台检查告警 ↗|有効なデータがありません。運用パネルへ ↗')+'</a>'
   return
  }
 }
 const day=+$('day').value, limit=+$('limit').value
 const rows=bars.filter(r=>r.symbol===symbol && r.day<=day), r=rows.at(-1)
 const unit=t(' 亿日元| 億円')
 $('date').textContent='D'+day+' / 80'
 $('value').textContent=limit+unit
 $('price').textContent='¥'+r.close.toLocaleString('en-US')
 const checks=[[r.crossed,t('10 日线当天下穿 25 日线|10 日線が当日 25 日線を下抜け')],
 [r.falling,t('25 日线连续 3 天下行|25 日線が 3 日連続で低下')],
 [r.below,t('连续 2 天收盘低于 10 日线|終値が 2 日連続で 10 日線未満')],
 [r.amount>=limit,t('估算成交额 |概算売買代金 ')+Number(r.amount.toFixed(4))+unit]]
 $('checks').innerHTML=checks.map(([ok,label])=>'<div><b class="'+(ok?'':'no')+'">'+(ok?'✓':'×')+'</b>'+label+'</div>').join('')
 const n=checks.filter(c=>c[0]).length
 $('result').className=n===4?'':'no'
 $('result').textContent=symbol+'  ·  '+(n===4?t('入选|該当'):t('未入选|対象外'))+'  ('+n+'/4)'
 for(const b of $('tabs').children)b.setAttribute('aria-pressed',b.dataset.symbol===symbol)
 plot(rows)
}
function translate(){
 if(!bars.length && !document.getElementById('tabs')){location.search=ja?'?lang=ja':'';return}
 document.documentElement.lang=ja?'ja':'zh-CN'
 $('lang').textContent=ja?'中文':'日本語'
 document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t(e.dataset.t))
 $('tabs').innerHTML=['A','B','C'].map(s=>'<button data-symbol="'+s+'">'+t('样本 |例 ')+s+'</button>').join('')
 $('cases').innerHTML=cases.map(([title,tech,file,desc,note],i)=>'<details '+(i===0?'open':'')+'><summary><small>0'+(i+1)+'</small><strong>'+t(title)+'</strong><span>'+tech+'</span></summary><p>'+t(desc)+'</p><p>'+t(note)+'</p><code>'+file+'</code></details>').join('')
 render()
}
$('tabs').onclick=e=>{if(e.target.dataset.symbol){symbol=e.target.dataset.symbol;render()}}
$('lang').onclick=()=>{ja=!ja;translate()}
$('day').oninput=$('limit').oninput=render
$('reset').onclick=()=>{symbol='A';$('day').value=80;$('limit').value=10;render()}
$('save').onclick=()=>{
 const limit=+$('limit').value
 const data=bars.filter(r=>r.day===+$('day').value)
 const csv=[Object.keys(data[0]).join(',')+',min_amount_100m_jpy,matched',...data.map(r=>[...Object.values(r),limit,Number(r.crossed&&r.falling&&r.below&&r.amount>=limit)].join(','))].join('\r\n')
 const a=document.createElement('a')
 a.href='data:text/csv;charset=utf-8,'+encodeURIComponent(csv)
 a.download='market-lab-D'+$('day').value+'.csv'
 document.body.append(a)
 a.click()
 a.remove()
}
terrain()
translate()
