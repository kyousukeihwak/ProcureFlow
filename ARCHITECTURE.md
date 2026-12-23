# 数据流
XES 与 4TU 元信息 → 已有 convert.py 产出的 items/events CSV → build.py 流式读入 → SQLite 明细层 items 1:N events → cycles.sql 派生层 → quality.json 和 trace.py 只读查询。
建库在临时目录进行。主外键防重复和孤立事件，按 case_id 与 seq 查轨迹。EXPLAIN QUERY PLAN 实测先走 doc,item 联合索引，再走事件主键，部分排序使用临时 B 树。
后续分析层按 case_id 产生路径和规则证据，FastAPI 提供分页及下钻，Vue 3、TypeScript、ECharts 消费同一口径。复核写入与分析快照分离，避免重建覆盖人工判断。
