# 单元 4 · 亲手实现最小 Agent 循环

复核日期：2026-12-03。本单元先用 `17 + 25` 读懂工具调用协议，再从伪代码手写循环。跑通加法后，加入乘法、故障实验、同轮多个工具和连续请求，最后把同一套消息协议迁移到天气任务。

**复习时用三个问题跟踪每一轮。** 这一轮交给模型哪些消息？应用实际执行了什么？下一轮又多看到了哪些消息？

| 要找什么 | 从哪里看 |
| --- | --- |
| 单元任务和验收要求 | [Agent 工程学习指南](../../docs/Agent工程学习指南.md)的单元 4 |
| 可运行的参考加法、天气和上限实验 | [stage02_manual_agent.py](../../lessons/stage02_manual_agent.py) |
| 自己写的模型替身、注册表与循环 | [manual_loop.py](../manual_loop.py) |
| 对照代码看两轮的完整消息序列 | [消息序列代码标注图](unit04-cards/add-message-sequence-code.png) · [完整执行长图](unit04-cards/full-code-execution.png) |
| 快速定位易错点 | [复习卡合集](unit04-cards/unit04-cards.zip) · [小节主题速览卡](历史版本/unit04-topic-cards/unit04-topic-cards.zip) |

## 1. 读懂加法工具和三个角色

先读参考脚本中的 `AddArguments`、`add` 和 `ScriptedLessonModel` 的加法分支。模型、应用和工具各有一件事情要做：

| 角色 | 本例中的工作 |
| --- | --- |
| 模型 | 返回一个 `AIMessage` 对象并填写 `tool_calls`，提出执行请求。 |
| 应用 | 读取请求，查注册表，校验参数并调用 Python 函数。 |
| 工具 | 接收 `a=17`、`b=25`，算出 `42` 并把结果返回给应用。应用再回填一条 `ToolMessage`。 |

一次加法请求的结构可以简写为：

```python
{"name": "add", "args": {"a": 17, "b": 25}, "id": "add-1"}
# name 选工具，args 传输入，id 标识这一次调用
```

最初容易把 `name` 理解成函数的位置。实际走的是 `tools[name]`，也就是拿工具名到应用的注册表里查配置。`id` 则用来区分不同的执行请求。同一个工具可以被请求多次，每次结果都应对应自己的调用 ID。

`args` 中的两个数最终会成为 `add(a=17, b=25)` 的命名参数。`AddArguments` 中的 `Field(strict=True)` 要求整数，字符串 `"17"` 会被参数校验拦住。类型提示 `a: int` 告诉读代码的人函数期待什么，运行时的严格检查由参数模型完成。

## 2. 跑参考加法，画出两次模型请求

从项目根目录运行：

```powershell
.\.venv\Scripts\python.exe -m lessons.stage02_manual_agent
```

在 IDEA 中，Python SDK 选项目 `.venv`，运行目标选模块 `lessons.stage02_manual_agent`，工作目录填项目根目录。默认输出里的 `real_model: false` 表示回复来自预设的脚本模型。它会按固定规则请求加法，因此这个实验能用来核对消息协议和代码行为。

用 **M0–M4** 给五条历史消息做笔记。它们是图上的标记，对应参考控制台的 `00` 到 `04`。

| 消息 | 对象与内容 | 由谁产生 |
| --- | --- | --- |
| M0 | `SystemMessage`，系统规则 | 应用初始化 |
| M1 | `HumanMessage`，请计算 17 加 25 | 应用把用户问题做成消息 |
| M2 | `AIMessage`，`tool_calls` 请求 `add`，调用 ID 为 `add-1` | 第一次模型回复 |
| M3 | `ToolMessage`，结果为 `42`，`tool_call_id` 为 `add-1` | 应用执行工具后构造 |
| M4 | `AIMessage`，内容为「工具结果为 42。」，`tool_calls=[]` | 第二次模型回复 |

```text
第一次请求：交给模型 [M0, M1]
             ↓
模型返回 M2，应用保存 M2 → 校验并执行 add → 保存结果 M3
             ↓
第二次请求：交给模型 [M0, M1, M2, M3]
             ↓
模型返回 M4，应用保存 M4 → 返回回答
```

两次请求之间，列表从 **2 条 → 3 条 → 4 条**。第二次回复追加后，最终保留 **5 条**。第二次带完整历史，可以让模型同时看到原问题、它提出的请求和对应结果。只打印 `42` 给人看，不会把它交给下一次模型请求。

本例 `model_calls=2`，`traces` 只有一条成功的工具执行记录，`stop_reason=final_answer`。第一条模型回复的 `content` 可以是空字符串，因为循环看的是 **`reply.tool_calls` 是否为空**。即使普通文本里写了 `{"name":"add"}`，也要有结构化的 `tool_calls` 才会进入工具分支。

**配对时看内层调用的 `id`。** 参考日志里 `AIMessage` 外层的 `lc_run--…` 是消息自身的 ID。应用把 `call["id"]` 的 `add-1` 放入 M3 的 `tool_call_id`，模型便能知道 M3 对应 M2 里的哪一项请求。

## 3. 从伪代码手写循环的八步

实际练习先把流程写成八行中文，再逐块补 Python。每个编号放在对应代码前，每行解释贴在对应代码的下一行。第三步保存回复、第四步判断结束、第五步遍历工具请求，这三个动作的先后顺序要能从缩进看出来。

| 步骤 | 对应代码 | 复习重点 |
| --- | --- | --- |
| 1. 准备 | `model, messages, tools, max_steps` | 初始化消息列表、参数模型和工具注册表，再创建模型实例。 |
| 2. 请求模型 | `reply = await model.ainvoke(messages)` | 外层循环每轮请求一次，把当前历史交给模型。 |
| 3. 保存回复 | `messages.append(reply)` | 普通回答和含工具请求的回复都会先加入历史。 |
| 4. 判断结束 | `if not reply.tool_calls: return reply.content` | 工具列表为空时，立即返回本轮回答。 |
| 5. 遍历请求 | `for call in reply.tool_calls:` | 内层循环按顺序处理每一项工具请求。 |
| 6. 检查并执行 | `model_validate()` → `model_dump()` → `execute(**arguments)` | 先查工具名是否注册，再校验和运行。 |
| 7. 回填结果 | `messages.append(tool_messages)` | 每个已处理的结果都带原调用 ID，在内层循环中追加。 |
| 8. 处理上限 | `raise RuntimeError(...)` | 放在外层 `for` 后面，用完所有轮数时执行。 |

### 从注册表找到函数，校验后才执行

白名单检查通过后，手写版通过 `entry` 拿到两样东西。`schema` 是参数校验模型，`execute` 是实际函数。

```python
entry = tools[name]
# 用工具名取到配置，配置内保存 schema 和 execute

validate = entry["schema"].model_validate(call["args"])
# 用参数模型检查请求，得到校验后的对象

arguments = validate.model_dump()
# 把校验对象转换为普通字典

value = entry["execute"](**arguments)
# 展开字典为命名参数，调用注册的函数
```

注册时写 `"execute": add`，保存的是函数对象。调用时 `entry["execute"](**arguments)` 才执行计算。`**arguments` 将 `{"a": 17, "b": 25}` 展开成 `a=17, b=25`。

参考加法用带参数模型的 `@tool` 包装，调用已包装工具的 `ainvoke()` 时执行校验。手写版直接调用普通函数，所以把 `model_validate()` 明确写在循环中。两个版本都把参数校验放在真正执行之前。

### 把结果字典包装成 ToolMessage

```python
tool_messages = ToolMessage(
    # 创建一条工具结果消息
    content=json.dumps(result, ensure_ascii=False),
    # 将 Python 字典写成 JSON 文本，并保留中文字符
    tool_call_id=call["id"],
    # 沿用当前调用的 ID
    name=name,
    # 左边是构造参数名，右边是当前工具名变量
)
messages.append(tool_messages)
# 将结果加到同一个历史列表，供下一轮读取
```

成功时 Python 字典形如 `{"ok": True, "data": 42}`，工具消息中的 JSON 文本形如 `{"ok": true, "data": 42}`。脚本模型在下一轮通过 `isinstance(last_message, ToolMessage)` 判断末条消息类型，再用 `json.loads(last_message.content)` 还原字典。成功取 `result["data"]`，失败取 `result["error"]["code"]`，最后构造一条普通的 `AIMessage`。

## 4. 跑通手写加法，复盘实际报错

```powershell
.\.venv\Scripts\python.exe -m learning_workspace.manual_loop
```

最初的单工具版输出「工具结果为 42。」。当前练习文件保留了后面的双工具实验，直接运行会先后看到加法、乘法的日志，以及最终回答「工具结果为 48。」。

| 当时遇到的问题 | 怎样从报错定位并修正 |
| --- | --- |
| IDEA 要求有效的 Python SDK | 选项目的 `.venv\Scripts\python.exe`，模块名和工作目录也要对应。 |
| 导入 `asynico`，出现 `ModuleNotFoundError` | 改成 `import asyncio`。调用处也要拼成 `asyncio.run(main())`，否则会出现 `NameError`。 |
| 只看到 `AuthlibDeprecationWarning`，没有最终输出 | 当时入口判断缩进在 `main()` 里。把 `if __name__ == "__main__":` 顶格，里面缩进写 `asyncio.run(main())`。弃用警告可以和正常运行同时出现。 |
| 用 `ScriptModel()` 创建对象，类却写成 `ScripteModel` | 用与 `class` 定义一致的名字。定义类和实例化类是两个位置。 |
| 把方法名写成 `ainovoke` | 改为 `ainvoke`，与模型类里的方法定义一致。 |
| 在 `AIMessage` 写 `tool_call=` | 请求列表字段为 `tool_calls`。循环读取这个字段做结束判断。 |
| 写 `except ValidateError`，校验失败又返回 `UNKNOWN_TOOL` | 捕获导入的 `ValidationError`，并将这个分支的错误码写成 `INVALID_ARGUMENTS`。 |
| 遍历历史时写成 `ininstance` | 内置函数名为 `isinstance`。实际日志已经打印 `48`，报错发生在后续的历史打印。 |
| 读取 `message.tool_calls_id` 得到 `AttributeError` | 改为 `message.tool_call_id`。请求列表是 `AIMessage.tool_calls`，单条结果关联 ID 是 `ToolMessage.tool_call_id`。 |

排错顺序可以固定下来：**先读 Traceback 最末行的异常类型和提示，再向上找自己文件里的报错行**。已经打印最终回答后才报错，就沿着 `main()` 的后续代码查。

## 5. 加入乘法，区分注册、描述和三种失败

定义 `multiply(a, b)` 后，在 `tools` 中给它增加配置。它和加法都接收两个严格整数，复用 `AddArguments`。再让脚本返回 `multiply(a=6, b=8)`，从结果 `48` 就能看出现在执行的是乘法。改变用户问题只能改变历史里的问题文本，脚本发出的预设请求由自己的代码决定。

| 对照实验 | 结果 | 卡在哪一层 |
| --- | --- | --- |
| 临时移除 `tools` 里的乘法注册，保留描述和预设乘法请求 | 已发出工具请求，应用回填 `UNKNOWN_TOOL` | 执行白名单 |
| 保留注册，只注释 `tool_descriptions` 里的乘法描述 | 你实际看到「没有看到 multiply 工具的描述」。这是一条普通回复，循环直接结束 | 脚本模型发出工具请求之前 |
| 保留注册和描述，把 `a=6` 改为 `a="6"` | 回填 `INVALID_ARGUMENTS`，函数未执行 | Pydantic 参数校验 |
| 参数合法，临时把乘法函数改成 `raise ValueError(...)` | 回填 `TOOL_ERROR`，并在结果中保存异常类型 `ValueError` | 已进入工具函数 |

手写版的 `tool_descriptions` 是为了观察“模型能看到哪些工具”的简化实验。当前 `ScripteModel` 在准备发请求时显式检查 `"multiply" in tool_descriptions`。参考脚本的默认脚本模型有固定请求，`bind_tools()` 直接返回自身。两个实验都应结合各自脚本的判断规则解释。

未知工具和参数错误都发生在函数执行之前，工具抛错发生在函数内部。三条路径最后都会构造失败结果并写入 `ToolMessage`。即使工具失败，下一轮模型仍可以读到错误码并正常给出失败说明。每次实验只改一处，跑完把注册、整数参数或 `return a * b` 恢复。

## 6. 一条模型消息包含两次工具调用

当前手写脚本第一轮返回一个 `AIMessage`，其中 `tool_calls` 有两项。应用遍历这个列表，分别得到两条工具消息：

```text
add-1      → add(17, 25)    → 42 → ToolMessage(tool_call_id="add-1")
multiply-1 → multiply(6, 8) → 48 → ToolMessage(tool_call_id="multiply-1")
```

你最初只看到「工具结果为 48。」。原因在 `ScripteModel.ainvoke()` 的 `messages[-1]`。它只使用最后一条工具消息生成回答，最后一条恰好是乘法。用 `isinstance(message, ToolMessage)` 筛出历史中的工具消息，再打印 `message.tool_call_id` 和 `message.content`，才能直接核对两条结果都完成了回填。

消息数量这次也不同。初始 **2 条**，追加一条含两项调用的回复后是 **3 条**，两个工具各追加一条后是 **5 条**。第二次模型请求看到这五条，它的最终回答再作为第 **6 条**保存。

## 7. 数清外层、内层和停止条件

### 一轮里的“四步”怎样算

学习时把第一轮拆成了四个动作：请求模型、保存回复、执行工具、回填结果。**`max_steps` 数的是外层模型请求，内层才数当前回复里的工具项。** 所以同一条回复带两个调用时，外层第一轮仍只请求模型一次，内部会执行两次工具并分别回填。

| 设置 | 共同发生的第 1 轮 | 第 1 轮之后 |
| --- | --- | --- |
| 手写版 `max_steps=1` | 循环内先打印 `add-1` 的 42，再打印 `multiply-1` 的 48 | 外层耗尽，抛出 `RuntimeError`。`main()` 中等待循环返回的那行收到异常，后面的回答和历史打印都不会执行。 |
| 手写版 `max_steps=2` 或 `3` | 同上 | 第 2 轮返回不含工具请求的回答。`main()` 打印回答，再遍历历史重印两条工具结果，合计 5 行。上限为 3 时也会在第 2 轮返回。 |
| 参考加法传 `--max-steps 1` | 只有一项加法，执行后回填 42 | 输出 `stop_reason=step_limit`，进程以退出码 `1` 结束。 |

```powershell
.\.venv\Scripts\python.exe -m lessons.stage02_manual_agent --max-steps 1
```

手写版成功时的五行是 **两条即时工具日志 + 一条最终回答 + 两条从历史读出的日志**。重复的是打印，实际执行加法和乘法各一次。运行时看整数赋值 `max_steps = 2`，文件旁边写“三次”的旧注释不会改变循环上限。

### 为什么换一个对象就能一直请求加法

```python
model = RepeatingModel()
# main 在进入循环前创建一次测试模型对象

answer = await run_loop(model, messages, tools, max_steps)
# 把实际对象传给 run_loop 的第一个参数
```

在 `run_loop` 里，每轮都会执行 `await model.ainvoke(messages)`。Python 根据点左边的对象查找方法。普通 `ScripteModel` 看到上一轮工具结果会生成最终回答。`RepeatingModel.ainvoke()` 每次都返回含 `add` 调用的回复，所以每轮都会走到内层工具处理。

实验设为 `max_steps=2`，你实际观察到 `repeat-2` 和 `repeat-4` 各返回 42，再报上限错误。后缀来自测试模型的 `len(messages)`。两次请求时的历史长度分别是 2、4，因为中间追加了一条模型请求和一条工具结果。**循环能停下来靠应用的上限，拿到最终回答则靠模型返回空的工具请求列表。**

## 8. 把同一协议迁移到天气业务

```powershell
.\.venv\Scripts\python.exe -m lessons.stage02_manual_agent --task weather
```

| 模型请求 | 当次工具请求 | 应用回填或结束 |
| --- | --- | --- |
| 第 1 次 | 请求 `geocode` 查北京 | 从地点候选中得到行政区编码 `"110000"`，回填地点结果。 |
| 第 2 次 | 请求 `query_weather`，`args.adcode="110000"` | 用该编码查天气，回填「晴（模拟）」。 |
| 第 3 次 | 读取天气结果，返回普通回答 | 保存最终回复，结束。 |

你在输出中找到了 `"adcode": "110000"`，也找到了 `query_weather` 的请求参数使用同一个值。这里第一项工具的**输出**，成为第二项工具的**输入**，所以两项工具分在不同模型轮次。日志里的 `model_calls=3` 和两条 `traces` 与这条路径一致。天气值来自教学数据。

```powershell
.\.venv\Scripts\python.exe -m lessons.stage02_manual_agent --task weather --max-steps 2
```

上限为 2 时，第二轮仍能执行并回填天气结果。缺的是第 3 次模型请求，所以 `stop_reason=step_limit`。这和加法的上限实验是同一种停止行为。

类型校验可以证明 `adcode` 是字符串。业务还要判断是否找到地点、候选是否唯一、这个编码是否有可用天气数据。你当时的回答抓住了这一点：类型正确，查不到对应的真实内容时，业务仍然失败。

## 9. 闭卷验收与面试复述

目前完成了引导学习。你贴出过参考加法、保留注册但隐藏描述、同轮两个调用、连续请求触发上限、天气传递 `adcode` 等运行证据。未知工具、参数错误和工具抛错也逐个讨论并用模拟输入复验了。**独立验收请合上代码和卡片，自己画完一次，再回来核对。**

1. 用最初只有 `add` 的例子，画出 M0–M4 五条消息。
2. 标出第一次请求带的输入，以及第二次请求增加了哪两条。
3. 把 M2 内层的 `id="add-1"` 连到 M3 的 `tool_call_id="add-1"`。
4. 在 M2 和 M3 之间标出应用执行工具的位置。再指出代码里哪里调用 `ainvoke()`、哪里构造 `ToolMessage`、哪里 `append()`。
5. 重新跑一项失败，解释它发生在哪个分支、函数有没有执行、结果怎样到模型手里。

画不下完整图时，用 [纸上草图](历史版本/unit04-cards/add-sequence-sketch.png) 核对结构。对外层和内层仍有疑问时，看 [轮数分岔图](历史版本/unit04-cards/nested-loop-budget.png)。

| 面试追问 | 可以怎样回答 |
| --- | --- |
| 工具调用次数和模型调用次数相同吗？ | 每次模型回复可以有零项、一项或多项工具请求。单工具加法是 2 次模型、1 次工具，双工具示例是 2 次模型、2 次工具，天气是 3 次模型、2 次工具。 |
| 参数类型通过后，为什么仍需要业务校验？ | 类型校验检查数据形状和类型。业务校验确认对应的资源、数据和执行条件是否满足。 |
| 模型输出工具调用就意味着工具已执行吗？ | `tool_calls` 表达调用请求。应用还要查白名单、校验和执行，并生成带原 ID 的工具结果。 |
| 工具已成功，为什么程序仍可能抛出上限异常？ | 工具可以在本轮执行完。获取模型的最终回答还需要一次模型请求，达到上限时这次请求不会发生。 |

本次复核覆盖了手写双工具、缺描述、未知工具、错误参数、工具抛错、手写轮数上限、持续请求，以及参考加法和天气两种任务。运行与复核使用的是项目的脚本模型和教学数据。
