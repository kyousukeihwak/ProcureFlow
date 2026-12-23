# ProcureFlow 只读 API v1
在项目根目录使用 .\.venv\Scripts\python.exe -B server.py 启动。仅监听 http://127.0.0.1:8766，/docs 为交互文档，/openapi.json 为定义。若本地代理返回 502，请用 curl.exe --noproxy "*" http://127.0.0.1:8766/api/v1/meta 验证。仅允许 localhost 和 127.0.0.1 的 5173 开发源、无身份验证，仅用于本机。停止前台服务用 Ctrl+C。
新环境 python -m venv .venv 后用虚拟环境执行 python -m pip install -r requirements.txt。按 README 生成分析数据后停止服务，执行 python -B snapshot.py，成功替换 api.db 后重启。快照从 flow.db 和 discovery.json 生成，核对类别和事件总量，版本为每次构建的随机 ID，支持弱 ETag 与 If-None-Match，命中返回 304；不支持热更新。请勿同时重建上游。主库不接受 API 写入。
## /api/v1
GET 与 HEAD。meta、health、items、items/{case_id}、items/{case_id}/events、documents、documents/{doc}、dfg、variants、cycles、early。路径编号是文本。列表页从 1 开始，默认 50，最大 100，明细完整返回。items 允许多个 category 取并集，其他重复参数及未知参数 422。q 字面前缀查行键、凭证或行号。无结果 200 且 total=0，资源不存在 404。错误有 trace_id。每个响应含 X-Dataset-Version。
dfg 的 scope 只影响图，min_support 以涉及行数为阈值。无 SES 层返回 200、available=false、空图。严格时间 possible_pair_count 代表相邻组可能连接。variants 返回前 20 位涉及的频次组，不含逐条路径。cycles 的 all 返回分层而非混合数值，quality 始终是全类，二方和寄售不适用。early 仅作时序核查。文档级分母为凭证行数。
## 验收
.\.venv\Scripts\python.exe -B -m unittest -q 全量测试。无业务库可在独立副本执行 -m unittest test_api.Fixture，只在临时目录生成一张两行凭证。合成样本仅验证只读、同凭证隔离及快照，不代表业务统计。其余数据测试需主库及快照。按 DS 第七、八轮累计独立验收，Round5 接口 A01–A78 全部通过，第八轮补验 A72 弱 ETag、条件请求 304 及快照变化 503。前端 U01–U15 全部通过。第八轮复跑 50 项自动化测试（含 11 项 API 测试），Edge regression OK。性能基准仅限本机，详见 bench.json。



数据质量中心 /app/?tab=数据质量。每次执行 snapshot.py 后，用项目虚拟环境运行 python -B quality_index.py，再启动服务。quality.db 来自只读 api.db，版本不一致时 /api/v1/quality 返回 503。kind 支持 exact（同一行活动、时间、金额原文、资源、用户相同的后续记录）、tie（相邻同刻对）、year（2017–2019 之外）、midnight（UTC 00:00:00）。page 从 1 开始，page_size 最大 100。关联序号指首条完全相同记录或前一事件。各项可重叠，不代表错误或违规。
