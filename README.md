# Market Lab · 3.0

[![Platform CI](https://github.com/supeer-shz/market-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/supeer-shz/market-lab/actions/workflows/ci.yml)

[云端演示](https://market-lab-vkk9.onrender.com/ops.html) · [日本語デモ](https://market-lab-vkk9.onrender.com/ops.html?lang=ja) · [Swagger UI](https://market-lab-vkk9.onrender.com/docs) · [运行状态](https://market-lab-vkk9.onrender.com/api/status) · [交互筛选](https://supeer-shz.github.io/market-lab/) · [面试演示 / デモ手順](DEMO.md)

从个人日股数据处理脚本演进而来的可交互作品集。原版用 pandas、Tkinter 和 Excel，本版借助 Codex 迁移计算逻辑并增加 API、故障演练和自动测试。全部公开样本由固定随机种子生成，不连接交易所。

**日本語**　[運用パネル](https://market-lab-vkk9.onrender.com/ops.html?lang=ja) で「重複を挿入」→「欠損を挿入」→「正常実行」をお試しください。Render 上の FastAPI から Neon の PostgreSQL 17 に接続します。全員が同じデモ環境を使用します。起動に時間がかかる場合は [ブラウザ版](https://supeer-shz.github.io/market-lab/ops.html?lang=ja) もご利用ください。

| 运行方式 | 数据与调度 | 使用场景 |
|---|---|---|
| [Render + Neon](https://market-lab-vkk9.onrender.com/ops.html) | FastAPI、PostgreSQL 17，服务运行期间每 300 秒执行 | 多人共享演示数据，刷新后保留 |
| [GitHub Pages](https://supeer-shz.github.io/market-lab/ops.html) | PGlite 在浏览器执行 PostgreSQL，页面打开时每 60 秒尝试运行，刷新后重置 | 无需安装，访客相互隔离 |
| Docker Compose | FastAPI 与 PostgreSQL 17，持久卷，默认 300 秒 | 查看 API、事务、并发和持久化 |
| Windows start.cmd | FastAPI 与本地 SQLite，默认 300 秒 | 无 Docker 的电脑 |
| [录制回放](https://supeer-shz.github.io/market-lab/ops.html?replay=1) | 三次历史记录 | 浏览器无法加载 WebAssembly 时备用 |

GitHub Pages 与服务器复用 [postgres.sql](postgres.sql) 及 [screen.sql](screen.sql)。Pages 版从模拟日线中只取代码、序号、收盘、成交量，重新计算所有窗口。Pages 版在当前标签页内完成计算。点击控制台右上角的筛选实验室查询当前内存快照。首页单独使用预计算样本。

## 两分钟验证

1. 打开[日文控制台](https://market-lab-vkk9.onrender.com/ops.html?lang=ja)，观察当前快照编号和 240 行记录。页面右上角应为 Render · FastAPI。
2. 注入重复记录，检查 [/health](https://market-lab-vkk9.onrender.com/health) 返回 503、[/ready](https://market-lab-vkk9.onrender.com/ready) 保持 200。失败只写入运行记录，业务数据仍可读取。
3. 运行正常批次，查看编号更新和告警关闭。打开 [筛选接口](https://market-lab-vkk9.onrender.com/api/screen?day=80&limit=5)，检查 A、B 匹配，C 不匹配。
4. 查看 [Prometheus 指标](https://market-lab-vkk9.onrender.com/metrics) 和 [CI 结果](https://github.com/supeer-shz/market-lab/actions/workflows/ci.yml)。

## Docker 与 PostgreSQL

安装 Docker Compose v2，在仓库根目录新建未跟踪的 .env，设置 POSTGRES_PASSWORD 为随机长字符串，建议只用字母数字。下面的命令仅在文件不存在时生成新配置。

~~~sh
python -c "import secrets; open('.env','x').write('POSTGRES_PASSWORD='+secrets.token_hex(24))"
docker compose up --build --wait
~~~

访问 [控制台](http://127.0.0.1:8000/ops.html) 和 [Swagger](http://127.0.0.1:8000/docs)。docker compose down 停止服务并保留数据卷。数据库端口不对外开放。应用只映射本机 8000 端口。

### 实现要点

- 单次函数调用获得事务级 advisory lock。并发写入返回 409。临时表使用复合主键，检查完整性、价格和成交量。内部异常回滚快照替换，外层事务提交失败记录和告警。
- /ready 表示已有可查快照，/health 表示最近任务和调度是否正常。数据质量异常时仍可读上一版，避免健康检查反复重启容器。
- [GitHub Actions](.github/workflows/ci.yml) 启动临时 PostgreSQL 和 API，做 HTTP 冒烟测试后停止调度器，在一次性数据库中测试锁冲突、中途写入失败、恢复和 SQL 结果一致性。主分支通过后再用 Chrome 验证网页并发布 Pages。切勿将 TEST_DATABASE_URL 指向正式库，测试会修改表约束。
- Pages 构建使用校验 SHA-512 的 @electric-sql/pglite 0.6.4，随站点提供 [Apache 2.0 许可](https://supeer-shz.github.io/market-lab/pg/LICENSE)。本地可执行 python deploy/pages.py 后用 python -m http.server -d _site 预览。

### 已部署的公网服务

[Render Blueprint](render.yaml) 使用免费 Web 实例，需要在托管平台提供专用 PostgreSQL 数据库的 DATABASE_URL（启用 TLS）。不要将连接串提交到仓库。首次启动会在专用库创建 market_lab 模式。免费实例可能休眠，休眠期间不会定时执行。该配置仅用于模拟数据，所有访客共享批次，未启用身份验证。Render 控制台仅提供预设模拟任务，每分钟最多接受 20 次手动执行。请勿上传个人数据或将此环境用于生产。需要不受其他访客干扰时，选择上方的浏览器版。

<a id="quickstart"></a>
## 快速启动

Windows 安装 Python 3.11 x64，下载并解压仓库，双击 [start.cmd](start.cmd)。首次安装依赖需要联网，配有 .wheels 的本地面试包可断网安装。浏览器将打开 [控制台](http://127.0.0.1:8000/ops.html)。Ctrl+C 停止服务。

也可在项目目录执行以下命令。macOS 或 Linux 将 .venv/Scripts/python 改为 .venv/bin/python。SQLite 需支持 STRICT 表和窗口函数，最低版本 3.37。

~~~sh
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m unittest -v
.venv/Scripts/python -m uvicorn server:app --host 127.0.0.1 --port 8000
~~~

## 数据流与故障语义

~~~mermaid
flowchart LR
    A[Startup / Timer / POST] --> B{Single writer}
    B --> C[Fixture or local CSV]
    C --> D[Validate 3 x 80]
    D --> E[SQLite window functions]
    E --> F[Atomic snapshot replacement]
    D -->|Invalid| G[Runs and alerts]
    F -->|Recovered| G
    F --> H[Screening API]
    G --> I[Operations dashboard]
~~~

- [server.py](server.py) 在服务启动时执行一次，之后按固定延迟调度。默认 300 秒，环境变量 LAB_INTERVAL 最小 5 秒。手动触发不重置定时器。冲突时手动请求返回 409，定时任务跳过本轮并记录日志。
- [store.py](store.py) 使用 SQLite WAL。每次运行独立记录编号。覆盖 240 行快照、标记成功、关闭告警在单个事务里完成。失败后保留最近成功版本，错误按类型合并计数。重启时将未完成批次标为 INTERRUPTED。只保留当前快照，历史保存运行元数据。
- [screen.sql](screen.sql) 按代码分区。MA10 当天严格低于 MA25，前一天大于或等于 MA25。MA25 连降三次，连续两天收盘低于 MA10。再判断收盘价乘以成交量是否达到门槛，单位为亿日元。窗口未满时均值为 NULL。旧工具的回看期及四价相同的例外没有迁移。
- 控制台每 3 秒查询状态。任务逾期超过 10 秒，或最近成功时间超过两个周期加 10 秒，健康检查降级。页面显示最近 12 批和至多 8 条告警，累计总数来自数据库。筛选页在加载时读取快照，刷新后获取新版本。

## API

| 方法与路径 | 用途 |
|---|---|
| GET /api/status | 运行历史、告警、最近成功时间和调度时间 |
| POST /api/runs | JSON 字段 fault 可选 none、duplicate、gap。同步返回批次，检查 state 判断业务结果 |
| GET /api/screen?day=80&limit=5 | 快照版本、3 组条件值与 matched。日期 40–80，门槛 0–30 |
| GET /health | 正常 200，未解决的批次异常、超期或无有效数据时 503 |
| GET /metrics | Prometheus 文本指标，可由外部工具抓取 |
| GET /openapi.json、/docs | OpenAPI 定义和 Swagger UI。后者加载 CDN 资源，断网可直接访问 JSON |

## 本地 SQLite 版 CSV

可在 PowerShell 设置以下变量后再启动。每批重新读取同一文件，外部程序可通过原子替换更新它。模拟输入和不同文件路径各用独立数据库。

~~~powershell
python -c "import csv,pipeline; f=open('sample.csv','w',newline=''); w=csv.writer(f); w.writerow(['symbol','day','close','volume']); w.writerows(pipeline.fixture()); f.close()"
$env:LAB_CSV = (Resolve-Path sample.csv).Path
$env:LAB_INTERVAL = '60'
.\start.cmd
~~~

UTF-8 表头为 symbol,day,close,volume。代码用 A、B、C，交易日序号各 1–80，每对键唯一。收盘价为整数日元 1–100000000，成交量为整数股 0–10000000000。没有连接交易所，未处理复权、休市或实时行情。

## 验证与范围

18 项默认 unittest 和 4 项 PostgreSQL 集成测试涵盖窗口、缺行、回放、故障去重、并发拒绝、真实定时触发及写入中途回滚等。测试主动制造故障，日志中的 test 异常是回滚用例的一部分。静态样本用 python pipeline.py 重建，故障回放用 python replay.py 更新，运行时间和耗时会变化。

SQLite 版本为本地单进程演示，使用单个 worker。SQLite 数据库保存在 var/，未配置用户认证、跨主机调度、外部告警推送或历史清理。请仅绑定回环地址。个人原始工作簿、运行库和第三方仓库均不在发布范围内。
