# ProcureFlow ｜ Windows 本机演示与部署

## 日常演示
在 项目根目录 双击 Start-ProcureFlow.cmd。浏览器打开管理驾驶舱。首次启动保留该窗口，结束时按 Ctrl+C。若启动器复用已有服务，启动窗口会退出，原服务继续运行。默认地址 http://127.0.0.1:8766/app/ ，仅本机访问。

在项目根目录的 PowerShell 中可以单独执行以下命令。
```powershell
.\Start-ProcureFlow.cmd --check
.\Start-ProcureFlow.cmd --no-browser
```
第一条检查依赖、接口结构、页面资源及两个数据库版本。第二条启动或复用服务，不弹浏览器。启动器验证健康、质量、规则、供应商接口及前端资源并预热数据。若端口被其他程序占用，不会结束该程序。

## 迁移到另一台 Windows 电脑
当前机器实测 Python 3.9.12、SQLite 3.38.2、Node 24。复制项目源码、requirements.txt、frontend/dist、api.db 和同版本的 quality.db。两个数据库和构建目录被 Git 忽略，单独复制。不要搬用原机器的 .venv。已有构建文件时演示不需要 Node。首次安装 Python 依赖需联网或使用本地包仓库。
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Start-ProcureFlow.cmd --check
.\Start-ProcureFlow.cmd
```
前端资源缺失或修改后，在 frontend 目录运行 npm ci 和 npm run build。回到根目录再启动。

## 数据与复核记录
日常启动不重建数据库。全量分析和测试另需 BPI2019 上游文件及分析库。确需重建时先停止服务、保留旧快照，在同日期的 new-chat-3/outputs/BPI2019 保留原始目录布局，使用项目虚拟环境按顺序运行 build.py、audit.py、review.py、dfg.py、snapshot.py、quality_index.py。最后两步须配套执行。重建会生成新的版本标识，之前浏览器中的复核意见将按版本隔离，先导出需要保留的证据。切换浏览器、用户或访问地址也可能看不到旧意见。

## 五分钟演示
1. 驾驶舱说明 251,734 个采购行与 76,349 张凭证的区别。
2. 打开清账待查，查询 2000013508_00001，解释收票、解除冻结、清账、收货的先后。不要将清账视为银行付款。
3. 进入流程关系，比较保留重复与精确折叠，区分序号转移和相邻时间组可能连接。
4. 供应商分析中限定公司及采购类型，展示样本覆盖率，避免用清账周期归责供应商。
5. 规则核查中以 4508068100_00010 说明改价和改量分别复核，导出前检查备注。请勿在演示中填写真实敏感信息。

## 故障处理
- 端口冲突或服务版本不符时，检查原启动窗口，确认属于自己的 ProcureFlow 后按 Ctrl+C，再重新启动。
- 页面返回 503 时检查快照和服务是否同版本。不要把不同批次的数据库混合使用。
- 全量回归使用 .\.venv\Scripts\python.exe -B -m unittest -q 。临时端口测试不会关闭 8766。浏览器测试需安装前端依赖及 Edge。
- 当前交付面向本机单人演示，未提供多人鉴权和集中复核存储。新机器安装流程尚未在另一台电脑上验证。

## 自动化检查
--check 仅静态检查，不访问运行中接口。--no-browser 会实际验证服务，冷启动时保持前台运行。批处理失败会暂停，非交互任务请直接调用 .\.venv\Scripts\python.exe -B launch.py --check，并检查退出码。

