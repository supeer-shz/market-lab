# Market Lab · 2.0

[中文控制台](https://supeer-shz.github.io/market-lab/ops.html) · [日本語パネル](https://supeer-shz.github.io/market-lab/ops.html?lang=ja) · [交互筛选](https://supeer-shz.github.io/market-lab/) · [面试演示 / デモ手順](DEMO.md)

面向日本股票日线数据的本地批处理平台。原始个人工具使用 pandas、Tkinter 和 Excel。本版借助 Codex 将均线规则迁移到 SQLite，增加 FastAPI、调度、质量检查、批次追踪及中日双语控制台。默认数据是确定性模拟样本。无交易功能。

公開版はローカルで記録した障害と復旧の 3 ステップを再生します。実際に処理を動かす場合は Python 3.11 を用意し、Windows で start.cmd を実行してください。ブラウザで「日本語」を選択できます。

**GitHub Pages 是静态演示。** 在线控制台回放 [replay.py](replay.py) 用临时库实际执行的三次任务。运行按钮、定时刷新、数据库、API 和告警监控仅在本地服务启动期间工作。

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

## 本地 CSV

可在 PowerShell 设置以下变量后再启动。每批重新读取同一文件，外部程序可通过原子替换更新它。模拟输入和不同文件路径各用独立数据库。

~~~powershell
python -c "import csv,pipeline; f=open('sample.csv','w',newline=''); w=csv.writer(f); w.writerow(['symbol','day','close','volume']); w.writerows(pipeline.fixture()); f.close()"
$env:LAB_CSV = (Resolve-Path sample.csv).Path
$env:LAB_INTERVAL = '60'
.\start.cmd
~~~

UTF-8 表头为 symbol,day,close,volume。代码用 A、B、C，交易日序号各 1–80，每对键唯一。收盘价为整数日元 1–100000000，成交量为整数股 0–10000000000。没有连接交易所，未处理复权、休市或实时行情。

## 验证与范围

17 项 unittest 涵盖窗口、缺行、回放、故障去重、并发拒绝、真实定时触发及写入中途回滚等。测试主动制造故障，日志中的 test 异常是回滚用例的一部分。静态样本用 python pipeline.py 重建，故障回放用 python replay.py 更新，运行时间和耗时会变化。

本地单进程演示，使用单个 worker。数据库保存在 var/，未配置用户认证、跨主机调度、外部告警推送或历史清理。请仅绑定回环地址。个人原始工作簿、运行库和第三方仓库均不在发布范围内。
