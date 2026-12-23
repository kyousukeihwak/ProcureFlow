# ProcureFlow · 采购流程挖掘与风险分析

基于 BPI Challenge 2019 匿名采购事件日志的本地分析原型。沿着采购凭证、采购行和事件逐层下钻，查看采购周期、供应商分布和需要人工复核的记录。

**Python · SQLite · FastAPI · Vue 3 · TypeScript · Playwright**

[业务分析报告](docs/BUSINESS_REPORT.md) · [技术答辩页（下载后打开）](docs/ProcureFlow-Defense.html) · [接口说明](docs/API.md) · [部署指南](docs/DEPLOY.md)

## 从一个业务问题开始

发票登记到清账用了 141 天，时间花在哪里？在采购行 4507030019_00110 中，登记到收货占了 138.28 天。这一案例值得追查收货流程，但无法解释大多数长周期。

在 151,360 个简单周期样本中排除 16 行清账顺序待查记录后，20,572 行从发票登记到清账至少用了 90 天。其中 3,046 行先收票，仅 6 行的收货前等待占总时长一半及以上。判断原因还需要付款条件、冻结和审批记录。清账不等于银行付款。

## 数据范围与结果

| 指标 | 原始项目快照结果 |
|---|---:|
| 采购凭证 / 采购行 | 76,349 / 251,734 |
| 事件 / 供应商编号 | 1,595,923 / 1,975 |
| 简单周期样本覆盖率 | 60.1% |
| 简单周期 P50 / P90 | 42.03 / 97.75 天 |
| 五类规则命中次数 / 去重采购行 | 3,957 / 3,779 |
| 多规则交集 | 169 行 |

## 实现方式

- **流程发现**　按采购行隔离事件。比较原始记录与精确折叠结果，区分顺序相邻边与相邻时间组之间的可能连接。见 [discovery.py](discovery.py) 和 [dfg.py](dfg.py)。
- **周期与供应商**　用 [cycles.sql](cycles.sql) 界定简单样本，按公司和采购类别比较供应商分位数，同时展示样本覆盖率。
- **风险核查**　[五类规则](risk.py)覆盖清账顺序、多次改价、改量、收货冲销和收票冲销。命中仅提示人工复核。页面支持定位关联事件、保存本机意见和导出单行证据。
- **数据服务**　SQLite 快照通过 FastAPI 提供只读查询。Vue 驾驶舱支持筛选、深链和明细下钻。复核意见保存在浏览器本地，不提供多人审批。

## 无业务数据也可以运行的测试

在 Windows PowerShell 中进入仓库根目录。原环境使用 Python 3.9.12 和 Node 24。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest -v test_api.Fixture test_api.EmptyDocument
~~~

这两项测试使用临时数据。原项目最近一次记录的全量回归通过 59 项，依赖完整数据和运行环境。

## 启动完整演示

仓库仅包含源码、测试和精选文档。原始 XES、转换后的 CSV、数据库及构建产物均未随仓库分发。仅克隆仓库无法启动完整数据演示。

1. 准备同一版本的 api.db 和 quality.db，放在根目录。若要从源数据重建，还需另备上游 BPI2019 转换结果及基线文件，具体输入见 [build.py](build.py)。
2. 安装上述 Python 依赖，执行以下命令。

~~~powershell
cd frontend
npm ci
npm run build
cd ..
.\Start-ProcureFlow.cmd --check
.\Start-ProcureFlow.cmd
~~~

浏览器访问 http://127.0.0.1:8766/app/ 。本项目为 AI 辅助开发的学习与分析原型，未接入企业生产 SAP 系统。
