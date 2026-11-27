# 可靠出行 Agent：学习与工程实践

面向有 Java / Spring Boot / Vue 基础、Python 零基础的学习者。使用 Python 3.12、FastAPI、LangChain、LangGraph、FastMCP 和 SQLite，完成可查询、可追问、可修改条件、可导出、有测试与评测的本地出行助手。

**从这里学习：[Agent 工程学习指南](docs/Agent工程学习指南.md)**。共16个单元，包含 Python 桥接、独立练习、四个可运行学习阶段、故障实验、验收和面试追问。[面试与实验记录](docs/面试与实验记录.md)用于记录你实际完成的工作。

原《智能出行Agent从零实战手册.md》保留为历史参考；不要再用旧附录覆盖当前源码。

## 第一次运行

本工作区已创建 `.venv` 并安装依赖。先确认解释器：

```powershell
Set-Location 'C:\Users\C\IdeaProjects\travel-agent'
$env:PYTHONUTF8='1'
.\.venv\Scripts\python.exe --version
```

在新的电脑上，先用 Windows x64 Python 3.12 创建环境：`py -3.12 -m venv .venv`。如果找不到该版本，使用 Python 3.12 解释器的完整路径创建；不要覆盖其他项目的环境。随后：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
.\.venv\Scripts\python.exe -m scripts.doctor
.\.venv\Scripts\python.exe -m scripts.smoke_mcp
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 [本地网页](http://127.0.0.1:8000)。终端用 Ctrl+C 停止。默认 `APP_MODE=demo`、`APP_ENGINE=guarded`，无真实模型和地图请求，无需填 Key。无需激活虚拟环境。

## 四个独立学习入口

先按指南自己写小程序，再运行参考实现：

```powershell
.\.venv\Scripts\python.exe -m lessons.stage01_provider
.\.venv\Scripts\python.exe -m lessons.stage02_manual_agent --task weather
.\.venv\Scripts\python.exe -m lessons.stage03_framework_agent --task weather
.\.venv\Scripts\python.exe -m lessons.stage04_mcp
```

分别学习普通业务函数、手写模型/工具循环、框架 Agent、MCP 子进程。默认使用教学数据或脚本式模型；只有显式 `--live` 才调用真实服务。CLI 完整项目入口为 `python -m scripts.cli`，有候选时输入 `选择1` 等确认；CLI状态仅在当前进程保留。

## 当前工程实现

- 地点解析与候选按钮确认，路线起终点不能用城市中心冒充具体位置。
- 实况和指定日期天气；程序筛选预报日期，超限返回 `OUT_OF_RANGE`。
- 驾车 / 步行与路线偏好；修改目的地、方式或日期后按依赖清除旧事实。
- 模型通过结构化工具调用提出意图；模型参数不包含可信坐标、行政区编码或查询事实。
- LangGraph 顺序执行 `interpret → apply → resolve → query → render`，事实回答与 Markdown 报告由成功工具结果生成。
- SQLite 将业务状态、对话和请求回执在同一事务内保存；旧版数据库按增量字段迁移。
- 请求幂等包含候选选择；会话锁、总执行容量、有限排队和整轮超时。
- 工具参数、返回、耗时、工作流节点、模型 token 用量（接口提供时）可查看；未知费用不补造。

这是**模型解释 + 程序编排的混合工作流**。`app/agent.py` 仍保留自由工具调用基线；将 `APP_ENGINE=baseline` 可对比其行为与边界。基线没有结构化行程状态保证，不能用于复现新版候选交互。两种引擎都可以用 demo / live，比较时必须记录两种设置。

| 文件 | 职责 |
|---|---|
| `app/domain.py` | 意图 DTO、业务状态、日期换算、事实依赖指纹 |
| `app/intent.py` | 模型结构化意图与有限规则 demo |
| `app/workflow.py` | LangGraph 编排、澄清、查询和失败处理 |
| `app/reporting.py` | 根据有效事实生成回答和报告 |
| `app/provider.py` | 高德业务、模拟数据、受限重试和内存缓存 |
| `app/gateway.py` | MCP 发现、LangChain 适配、会话归属注入和工具证据 |
| `app/main.py` / `app/store.py` | API、Cookie归属、排队、事务与状态恢复 |
| `lessons/` / `evals/` | 分阶段学习入口与33个固定任务 |

## 推荐演示顺序

1. `明天从广州塔到深圳北站，驾车少收费，查询两地天气`
2. `目的地改成深圳机场`，检查只重新查询受影响的事实。
3. `改成步行`，检查交通方式和偏好变化。
4. 新建会话，输入 `从广州塔到机场，驾车`，在“当前行程与地点确认”中选择机场。
5. `把刚才的结果导出成报告`，实际下载并核对。
6. `查询北京2030-01-01天气`，检查日期超限错误。

demo只实现有限句式和地点，数字均为教学数据。上述跨城步行仅用于模拟链路；真实接口请使用明确的同城短距离起终点。

## 测试与评测

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.evaluate --variant guarded --output data/evaluations/guarded-demo.json
.\.venv\Scripts\python.exe -m scripts.evaluate --variant baseline --output data/evaluations/baseline-demo.json
```

若本机默认临时目录无权限，测试可加 `--basetemp=.venv/test-tmp`。仅指定专用测试目录，pytest会清理该目录内容。

评测数据集有33个任务、45个步骤，支持 `--cases`、`--repeat`、`--live`。报告含数据集摘要、日期锚点、逐项判定、工具证据、导出正文及耗时。退出码1表示存在未通过项，报告仍会保存。

**demo分数只衡量模拟工作流回归。** 完整契约包含结构化状态断言；另提供排除状态断言后的行为契约指标。不同架构的分数不能直接作为Qwen能力或准确率提升。真实接口任务还需人工核对，测试数据和预期应先固定。

## 切换真实服务

在 `.env` 配置自己账号的 `QWEN_API_KEY`、`QWEN_BASE_URL`、`QWEN_MODEL`、高德 Web 服务 `AMAP_API_KEY`，保留 `APP_ENGINE=guarded`。

先运行 `python -m scripts.smoke_model` 验证真实模型结构化工具调用（即使demo也会调用模型并计费），再运行 `python -m scripts.smoke_intent --live` 验证最终意图Schema和强制工具选择。之后切 `APP_MODE=live`，执行 doctor、smoke_mcp，并重启网页。详细步骤和真实任务检查见指南单元13。

`python -m scripts.evaluate --live` 会真实调用服务，可能产生费用。默认评测不调用真实服务。本次未使用真实Qwen或高德Key，不能把离线测试写成真实模型联调结论。

## 边界与交付证据

- 默认单worker、127.0.0.1，本地Cookie归属并非账号登录；清除Cookie会失去旧会话访问凭证。
- 保存的是已完成请求的状态与历史；未接入执行检查点，进程崩溃中的任务不能自动续跑。
- 文件副作用与SQLite提交之间仍存在崩溃窗口；相同正文的导出ID稳定，但不承诺严格精确一次。
- 日期/地点确定性校验不等于自然语言理解绝对正确；live仍需评测模型提取意图的能力。
- 查询和报告使用事实模板；普通交流、澄清文本仍可能由模型生成，不能宣称完全消除幻觉。导出有额外词法门禁，覆盖明确触发和常见否定表达。
- 缓存为MCP进程内120秒缓存；未改动的事实可跨轮复用，始终保留原查询时间。明确天气/路线查询会刷新对应事实。
- 公交地铁、订票、支付、多日最优行程、营业时间数据库和公网账号系统未实现。
- 依赖锁是固定版本清单，面向Windows/Python3.12，不含供应链哈希。

实测版本与结果见 [验证记录](docs/验证记录.md)。后续把你的真实联调、失败与改进记录补入文档，再据实整理简历。
