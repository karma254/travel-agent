# 单元 5：个人复习小卡片

整理日期：2026-12-03。配套：[分节复习文档](unit05-review.md)。先看问题作答，再展开答案。优先复习带“易错”的卡片。

## 卡01｜创建与运行
问：create_agent 和 ainvoke 分别做什么？
<details><summary>查看答案</summary>

create_agent 组装模型、工具和系统提示词，创建 Agent 图；ainvoke 启动执行。创建时尚未处理加法任务。一次 Agent 执行可多次调用模型。
</details>

## 卡02｜正常终止
问：本课简单 Agent 的模型消息没有 tool_calls，会怎样？
<details><summary>查看答案</summary>

正常路径中结束执行，不会主动补调工具。课程脚本随后检查是否出现过工具调用；从未调用则验收失败。“必须调用工具”的提示词不是强制保证。
</details>

## 卡03｜加法与天气次数
问：两项脚本任务分别调用几次模型、几次工具？
<details><summary>查看答案</summary>

加法：模型 → add → 模型，2次模型、1次工具。天气：模型 → geocode → 模型 → query_weather → 模型，3次模型、2次工具。最终总结也需要一次模型调用。
</details>

## 卡04｜调用 ID
问：为什么不能只靠工具名关联结果？
<details><summary>查看答案</summary>

同一工具可被调用多次。tool_calls 中的 id 对应 ToolMessage.tool_call_id，标识具体调用；message.id 标识消息自身。
</details>

## 卡05｜易错：谁执行、谁追加？
问：手写版与框架版中，谁执行工具、追加结果、再次调用模型？
<details><summary>查看答案</summary>

手写版由 run_manual_loop 的代码组织；框架版由 Agent 执行图组织。模型读取消息并生成调用请求，不自己执行 Python 或追加 ToolMessage。
</details>

## 卡06｜易错：结果包装
问：框架会自动规定 ok/data 格式吗？
<details><summary>查看答案</summary>

不会。手写版主动把42包装为 {"ok": true, "data": 42}；框架课程版整数结果成为消息内容 "42"。业务格式由工具或适配代码定义。
</details>

## 卡07｜图上限实验
问：为什么本次上限3仍失败，4才能正常结束？
<details><summary>查看答案</summary>

当前版本已完成模型、工具、模型三次节点执行后，还需要结束检查；先检查上限导致3时报错。4不是四个业务节点，也不是四次模型调用。仅代表当前安装版本与本图的实测边界。
</details>

## 卡08｜工具预算
问：limit=2，第三次调用会怎样？图立即结束吗？
<details><summary>查看答案</summary>

Gateway 先计数，发现超预算，返回 TOOL_LIMIT，不实际执行 MCP 工具。图不一定立即结束；模型应说明未完成部分，图上限与整轮超时负责执行边界。
</details>

## 卡09｜错误分层
问：工具失败和整个 Agent 抛异常，分别谁记录、谁反馈？
<details><summary>查看答案</summary>

Gateway 内工具错误形成结果并写 traces，模型可据此解释；Agent 整体异常由 main.py 记录异常类型并返回固定提示。课程脚本未捕获时显示终端异常栈。
</details>

## 卡10｜天气参数依赖
问：谁生成 query_weather(adcode="110000")？
<details><summary>查看答案</summary>

脚本模型读取 geocode 返回的 adcode 后生成请求；不是 geocode 自己调用天气工具。框架负责传递消息和执行请求。
</details>

## 卡11｜测试证据
问：1 passed 能证明真实 Qwen 会查天气吗？
<details><summary>查看答案</summary>

不能。测试使用脚本模型和 demo 数据，实际执行 Agent 图、Gateway 和 MCP 子进程，证明可控链路能组合运行。课程天气脚本则直接调用 provider。
</details>

## 卡12｜测试排错
问：tmp_path 报 WinError 5，代表 Agent 断言失败吗？
<details><summary>查看答案</summary>

不是。此次测试在准备临时目录时失败，主体未运行。指定新的专用 --basetemp 后，用户实测1 passed、1 warning。不要将 basetemp 指向个人文件目录。
</details>

## 卡13｜模型与温度
问：ChatOpenAI 一定请求 OpenAI 吗？temperature=0 能免校验吗？
<details><summary>查看答案</summary>

都不能这样判断。实际服务和模型由 base_url、model 决定，可以请求兼容服务的 qwen-plus。温度降低随机性，不保证答案或工具参数正确。
</details>

## 卡14｜两种超时
问：每次模型请求都没超时，整轮仍可能超时吗？
<details><summary>查看答案</summary>

可能。整轮累计模型调用、工具执行和其他等待。model_timeout 是模型请求超时配置，chat_timeout 约束整轮，不要求“模型没请求到”才超时。
</details>

## 卡15｜请求重试
问：max_retries=1 会纠正模型算错吗？
<details><summary>查看答案</summary>

不会。可重试请求错误最多额外尝试一次；一次模型调用底层最多两次请求尝试。正常返回错误答案不触发此重试。
</details>

## 卡16｜易错：token 额度
问：max_tokens=2200，首轮用了100，下一轮剩多少？
<details><summary>查看答案</summary>

下一次响应上限仍是2200。它是单次响应的输出上限，不是 Agent 总额度、不限制输入，也不能直接等同汉字数。
</details>

## 卡17｜易错：八轮与消息数
问：一轮历史加当前问题几条？八轮呢？十二轮历史取哪些？
<details><summary>查看答案</summary>

一轮问答两条，加当前问题共3条。八轮最多16+1=17条，不计系统提示词。十二轮历史取第5～12轮。
</details>

## 卡18｜易错：保留与遗漏
问：最近八轮文本包含什么、遗漏什么？
<details><summary>查看答案</summary>

保留最近八轮用户输入和助手最终回答，再加当前问题；没有自动恢复历史工具调用、参数、ID 和原始结果。回答中已写出的证据文字可保留，但不等于完整证据。
</details>

## 卡19｜选择与状态
问：只保存“选第二个地点”为什么不够？
<details><summary>查看答案</summary>

必须关联候选列表与选择，或保存已确认地点的标识、名称、坐标等，才能准确继续。模型最终回答文本不能替代这些结构化状态。
</details>

## 卡20｜业务规则与基线
问：框架价值是什么？如何公平比较工作流？
<details><summary>查看答案</summary>

框架复用模型工具接口、消息和图执行；消歧、授权、预算、事实依据及状态仍由开发者设计。同模型、同任务、同数据、同初始历史等条件下比较执行方式。较强模型带来的提升不能直接归因于工作流。
</details>
