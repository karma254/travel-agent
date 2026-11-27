# 单元 0—1：环境、Python 基础与状态复制——个人总结与回顾

学习记录范围：2026-11-17 至 2026-11-19。  
本次文件与运行结果复核日期：2026-11-19。  
依据：本轮聊天、当前学习指南，以及三个实际练习脚本。

## 1. 我的起点与这一轮的变化

本轮学习以 Java / Spring Boot / Vue 的概念作对照，重点是建立 Python 的运行方式与代码执行顺序。起初，即使看到很短的程序，也会同时被解释器、函数参数、对象、字典、缩进和返回值卡住。

我曾觉得“代码已经够简单，还是出现各种编译错误”，也问过 AI 编程时代是否还需要专门学习 Python。这轮确定的方法是：围绕 Agent 项目补够用的基础，让 AI 帮助搭骨架和解释错误，自己练习预测结果、修改关键逻辑和验证行为。

| 最初卡住的地方 | 本轮已经建立的理解 |
|---|---|
| 不知道 Python 在哪里，`py -3.12` 失败就以为没有安装 | 解释器是具体的 `python.exe`；项目 `.venv` 能否运行，要直接核对它 |
| 在 PowerShell 直接输入 `import sys` | 终端命令和 Python 代码有不同的输入位置 |
| 从空白写 `describe()` 时不知道接收什么、返回什么 | 先明确输入对象，再决定读取的字段和返回的字典 |
| 以为打印了标签，调用者就能从结果里取得标签 | `print` 负责显示，`return` 才把数据交回调用者 |
| 对 `range` 的终点和结果有误判 | 后来能正确预测 `range(4)` 产生 `0、1、2、3` |
| 不理解浅复制为何有时跟着变、有时不变 | 能区分修改内层字典与替换外层的引用，并口述历史状态失真的原因 |

当前状态：完成了一轮有提示、有排错帮助的练习。三个脚本可以运行，部分概念已能用自己的话解释；脱离完整答案组织程序，还要通过后续小变体巩固。

## 2. 单元 0：先确定在哪里运行、用哪个 Python

### 2.1 几个容易混在一起的概念

| 名称 | 在本项目中怎样理解 |
|---|---|
| 解释器 | 真正执行 Python 代码的程序，Windows 中通常是 `python.exe`，可类比 `java.exe` 的运行角色 |
| Python 环境 | 选用的解释器，以及它可使用的一组库 |
| `.venv` | 当前项目的虚拟环境，有自己的依赖安装位置；本项目已存在 |
| Conda 的 `base` | Conda 默认环境；终端提示符中的 `(base)` 表示它被激活 |
| `py` | Windows Python 启动器，按注册信息查找和选择解释器 |
| `uv` | Python 工具；IDEA 日志中的 `uv run ...python.exe ...py` 是启动命令，实际解释器仍用 `sys.executable` 核对 |
| `pip` | 给指定 Python 环境安装依赖的工具；用“解释器路径 + `-m pip`”明确安装目标 |
| IDEA | 编辑和调试代码的工具；运行配置决定点击运行时使用哪个解释器 |

### 2.2 我的机器上实际发生过什么

项目当前可用的解释器是：

```text
C:\Users\C\IdeaProjects\travel-agent\.venv\Scripts\python.exe
```

2026-11-19 复核版本为 **Python 3.12.15**。`.venv/pyvenv.cfg` 记录的基础安装位置是：

```text
C:\Users\C\AppData\Roaming\uv\python\cpython-3.12.15-windows-x86_64-none
```

不同入口曾看到不同结果，需要把“历史输出”和“当前状态”分开：

- 初次在 `(base)` 中检查时，普通 `python` 指向 Miniforge，显示 3.14.7。
- 本次工具终端复核中，普通 `python` 指向 `C:\Users\C\AppData\Local\Programs\Python\Python311\python.exe`，显示 3.11.9。
- `py -3.12` 最初失败。早期工具会话曾能用完整 Astral 标签调用 3.12；本次工具终端中，`py -0p` 只列出 ArcGIS 的 2.7，完整 Astral 标签也未找到运行时。
- 不同运行上下文中启动器列表变化的具体原因尚未核实；项目 `.venv` 的完整路径在本次复核中仍能正常运行。

因此，我应以实际执行的解释器路径为准。`py` 的列表、终端的 `python` 和 IDEA 的运行配置，是不同的选择入口。

### 2.3 我可以直接使用的检查命令

以下整段输入在 **PowerShell 终端**：

```powershell
Set-Location 'C:\Users\C\IdeaProjects\travel-agent'
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
```

其中 `-c` 表示让 Python 执行引号内的代码。`PYTHONUTF8` 影响当前终端启动的 Python；新开终端后需要重新设置。

| 输入位置 | 可以怎样操作 |
|---|---|
| 提示符含 `PS C:\...>` 的 PowerShell | 输入启动 Python 的终端命令 |
| 提示符为 `>>>` 的 Python 交互窗口 | 逐行输入 `import sys` 等 Python 代码 |
| IDEA 编辑区的 `.py` 文件 | 写 Python 代码，再运行整个文件 |

本轮曾把 `import sys` 直接输入 PowerShell，出现“无法识别 import”的错误。原因是 PowerShell 将它当成终端命令，而不是交给 Python 执行。

IDEA 中应选项目 `.venv\Scripts\python.exe`。此前保存的运行配置曾指向 `SegFlow Python 3.11`；后续用户提供的运行日志已出现项目 `.venv` 路径。

### 2.4 单元 0 的工程概念：还需补一次自己的口述

| 概念 | 本项目中的例子 |
|---|---|
| 模型 | live 模式下解释自然语言、提出结构化意图；demo 使用有限规则 |
| 工具 | 地点解析、天气查询、路线查询等具体可执行能力 |
| Agent / 工作流 | 连接意图解释、工具执行、状态处理与最终回答的程序 |
| MCP | 约定工具发现、参数和调用方式；本项目工具服务通过 STDIO 子进程通信 |
| FastAPI | 向浏览器提供网页与 HTTP API 的后端 |

连接层次可先记为：

```text
浏览器 ──HTTP──> FastAPI 后端
后端 Gateway ──MCP / STDIO──> 工具子进程
工具服务 ──HTTP──> 外部业务接口（live 模式）
```

这些是后续复习的工程地图。本轮尚未记录我独立解释五个概念、HTTP 与 STDIO 差别，以及在项目外运行模块的完整验收过程。

## 3. 单元 1：先看清数据怎样经过程序

### 3.1 四个名字分别是什么

| 名字 | 角色 | 我需要特别记住的点 |
|---|---|---|
| `Request` | 自己定义的类，描述城市和天数 | 使用前要在当前文件定义，或明确导入；不是 Python 自带名称 |
| `request` | 指向一个请求对象的变量 | 可以通过 `request.city`、`request.days` 读取属性 |
| `describe` | 接收对象、执行逻辑并返回数据的函数 | 定义函数时不立即执行函数体，调用时才执行 |
| `result` | 接收返回字典的变量 | 由赋值创建，无需从其他库导入 |

`Request` 与 `request` 是不同的名字。另一个文件定义过 `Request`，当前文件也不会自动获得它。

### 3.2 本轮最关键的数据流

```mermaid
flowchart TD
    A["定义 Request 类：city、days"] --> B["request = Request(city='北京', days=3)"]
    B -->|"将对象传给函数"| C["describe 的参数指向传入对象"]
    C --> D["读取属性，校验天数，循环生成 labels"]
    D -->|"return"| E["返回一个新字典"]
    E --> F["result 接收字典"]
    F --> G["print(result) 显示内容"]
```

逐步读代码：

1. `Request(...)` 先创建对象，左边的 `request` 再接收对象引用。
2. `describe(request)` 调用函数；函数参数获得这个对象的引用，没有自动复制对象。
3. 函数读取对象属性，并按代码创建返回字典。
4. `return` 结束本次函数调用，将数据交回调用位置。
5. `result = describe(request)` 将返回值保存到 `result`。
6. `print(result)` 才让字典显示在终端。

对象中有 `days`，不代表返回字典就自动含有 `"days"`。返回哪些键，要由 `return {...}` 明确写出。

### 3.3 参数名和作用域：我实际踩过的坑

我写过：

```python
def describe(reques):
    if request.days < 1:
        ...
```

这里形参叫 `reques`，函数体却使用 `request`，两者不一致。把形参统一为 `request` 后解决。

`main()` 中的 `request` 是它自己的局部变量。调用函数时传入的是对象；`describe` 用什么局部名称接收，由自己的参数列表决定。

因此，两种调用都可以：

```python
describe(request)   # 函数参数指向 request 所指的对象
describe(result1)   # 函数参数指向 result1 所指的对象
```

这里两次调用传入的都是具有 `city`、`days` 属性的 `Request` 对象。当前 `result1` 是请求对象，不是 `describe` 返回的字典；变量叫什么，不会自动保证其内容和属性正确。

### 3.4 用于复习的完整参考版本

下面是便于重建执行顺序的规范示例。当前 `unit01_check.py` 的第二个请求已改为 `days=1` 做正常路径实验，和此处的 `days=0` 故障示例不同。

```python
from dataclasses import dataclass


@dataclass
class Request:
    city: str
    days: int


def describe(request):
    if request.days < 1:
        raise ValueError("days 必须是正数")

    labels = []
    for day in range(1, request.days + 1):
        labels.append(f"第{day}天")

    return {
        "city": request.city,
        "days": request.days,
        "labels": labels,
    }


def main():
    request = Request(city="北京", days=3)
    result = describe(request)
    print(result)

    try:
        bad_request = Request(city="北京", days=0)
        describe(bad_request)
    except ValueError as error:
        print("输入错误：", error)

    print("程序结束")


if __name__ == "__main__":
    main()
```

`@dataclass` 帮助生成初始化等常用方法；`city: str` 和 `days: int` 是类型提示，普通 Python 执行时不会仅凭这些提示自动校验输入。`-> dict` 也不会强制函数在运行时返回字典。

函数叫 `main` 本身不会自动运行。最后的入口判断使文件直接运行时调用 `main()`，被其他文件导入时跳过这次入口调用。

## 4. 我遇到的错误：从报错回到数据与执行路径

| 错误或现象 | 本轮的具体原因 | 修正与回顾 |
|---|---|---|
| `NameError: describe` | 定义 `display_request`，调用 `describe` | 定义与调用名称一致 |
| `NameError: Request` | 新文件中尚未定义或导入类 | 使用类前准备好定义 |
| `NameError: request` | 形参写成 `reques`，函数体用 `request` | 参数名与函数体引用一致；理解作用域 |
| `AttributeError` | 写成 `request.data` 或 `request.day` | 类中实际字段叫 `days` |
| `reslt` 与 `result` 混用 | 两个拼写是两个不同的名字 | 赋值、打印和检查统一名称 |
| `NoneType` 不能使用 `["city"]` | `return` 缩进在 `if` 中，合法输入跳过了它 | 合法路径执行结束没有返回值，默认得到 `None` |
| `KeyError: 'labels'` | 创建或打印了标签，却未把它放进返回字典 | 增加 `"labels": labels` |
| “Python字典”实际显示 `Request(...)` | 打印的是 `request` 对象 | 显示文字不能决定类型；字典应打印 `result` |
| 误导入 Redis 中的 `result` | 把局部变量当成需要导入的名称 | 删除无关导入；变量由自己的赋值创建 |
| `ValueError` 没有被捕获 | 第一次非法调用出现在 `try` 之前 | 将要处理的调用放进对应 `try` |
| 继续运行的打印只在错误时出现 | 那行仍缩进在 `except` 内 | 放到与 `try` 对齐，作为处理块之后的代码 |
| 故意制造 `IndentationError` | `if` 后没有合法缩进的代码块 | 恢复层级；与“缩进合法但逻辑错误”区分 |
| 故意制造 `KeyError: 'ctiy'` | 用拼错的字典键读取城市 | 与对象属性拼错造成的 `AttributeError` 区分 |

本轮用户反馈：故意缩进错误、拼错城市字典键的实验已完成。上表中的 `NameError`、`AttributeError`、`KeyError`、`TypeError`、`ValueError` 多数是运行时异常；`IndentationError` 则在解析代码时即可被发现。

我的排错顺序：先看最后一行的错误类型与消息，再看本文件对应行，判断那一行正在读取什么对象、属性、键或变量，以及代码实际走到哪个分支。

## 5. 三个增量练习需要留下的理解

### 5.1 标签生成：变量、列表和返回字段是三件事

- `range(3)` 产生 `0、1、2`；`range(1, 4)` 产生 `1、2、3`，终点都不包含。
- `day = request.days` 只是赋值一次，不会循环。
- `f"第{day}天"` 用当前数字生成字符串。
- `labels.append(...)` 每轮向列表末尾增加一个元素。
- 列表生成后，要通过返回字典中的 `"labels": labels` 交给调用者。

等价的列表推导式写法：

```python
labels = [
    f"第{day}天"
    for day in range(1, request.days + 1)
]
```

### 5.2 JSON：对象、字典、字符串分清楚

```python
import json

print("Python字典：", result)
print("JSON文本：", json.dumps(result, ensure_ascii=False))
```

`json.dumps` 返回 JSON 字符串，原来的 `result` 仍是字典。`ensure_ascii=False` 让中文直接显示。

| 对比项 | Python | JSON 文本 |
|---|---|---|
| 布尔值 | `True / False` | `true / false` |
| 空值 | `None` | `null` |
| 字符串写法 | Python 源码可用单引号或双引号 | JSON 字符串使用双引号 |

本轮实际输出的 JSON 已正确包含中文、`true` 和标签列表；“Python字典”一行打印对象的问题仍需按第 7 节修正。

### 5.3 异常处理：处理范围由调用所在的位置决定

`raise ValueError(...)` 会中断当前函数的正常执行，后面的标签生成和 `return` 不再运行。`except ValueError as error` 处理匹配的异常，`error` 是异常对象，打印它可以看到错误信息。

- `try` 内部调用的函数抛出匹配异常，可以由对应的 `except` 捕获。
- `try` 前面的调用报错，不会自动跳到后面的 `except`。
- 放在 `except` 内的打印，只在捕获到该异常时执行。
- 放在处理块之后的打印，在正常路径或已处理的异常路径结束后继续执行。
- 捕获异常不会让 `days=0` 合法，只是按预定方式反馈失败。

我已正确预测：将 `try` 中的天数改为 `1` 后，“输入错误”不打印，“程序结束”仍打印。调用若正常返回但没有接收或打印，其返回字典也不会自动显示。

### 5.4 `.get()` 不等于业务校验

```python
result = {"city": "北京"}
print(result.get("ctiy"))  # None；没有成功读到城市
```

`.get` 在键缺失时返回默认值，不会证明字段存在或内容有效。缺失、`None`、空字符串或不符合业务要求的值，都要按具体规则处理；随意给默认城市还可能掩盖键名错误。

另外，我的旧 `python_basics.py` 字段顺序为 `days、city`，验收文件为 `city、days`。使用 `Request(city="北京", days=0)` 这样的关键字参数，可以明确对应字段，避免位置传参混淆。

## 6. 别名实验：从两层字典理解状态共享

### 6.1 先看清大括号和方括号

```python
state = {                    # 外层字典
    "route": {               # route 对应的值是内层字典
        "mode": "driving"
    }
}
```

| 表达式 | 得到什么 |
|---|---|
| `state` | 外层字典 |
| `state["route"]` | 内层字典 `{"mode": "driving"}` |
| `state["route"]["mode"]` | 字符串 `"driving"` |

这里的 `{...}` 创建字典，`["键名"]` 按键取值。连续两组方括号，是先取出内层字典，再读取它的值。

### 6.2 三种关系和两个实验

```python
alias = state
shallow = state.copy()
deep = copy.deepcopy(state)
```

- `alias` 与 `state` 指向同一个外层字典。
- `shallow` 的外层独立，内层 `route` 最初仍与 `state` 共享。
- `deep` 在本例中把外层和内层字典都独立复制。

每次从 `driving` 重新开始，且只启用一种修改：

| 实验 | 改动 | state | alias | shallow | deep |
|---|---|---|---|---|---|
| 1 | `state["route"]["mode"] = "walking"` | walking | walking | walking | driving |
| 2 | `state["route"] = {"mode": "walking"}` | walking | walking | driving | driving |

实验 1 修改原来的内部字典。前三个变量仍能访问同一个内部对象，因此看到同一个新值。

实验 2 创建新的内部字典，并替换外层 `route` 的引用。`state` 和 `alias` 共用外层，所以看到新字典；`shallow` 有独立外层，保留原来的 `route`；`deep` 保留自己的独立副本。

`deep` 不是永远只能为 `driving`，它本身也可以修改。这里是“只修改 `state`，独立副本不受这次修改影响”。

### 6.3 和 Agent 状态有什么关系

我已经能用自己的话解释：

> state.copy 是外层独立、内部共享；修改 state["route"]["mode"] 改变的是内部 mode 对应的值，所以保存的旧状态也会跟着变化。

历史风险：在内存中用浅复制保存旧行程，再修改共享的内部字典，旧记录会失去当时的内容。

并发风险：两个请求若浅复制同一份状态，仍可能共享内部对象，一个请求的修改影响另一个请求。

深复制可以隔离本例的内部字典；并发写入同一会话时，执行顺序、覆盖更新等问题，还需要锁、事务或版本检查等机制。

## 7. 当前文件与实际运行证据

本次使用项目 `.venv` 的 Python 3.12.15，复跑下面三个脚本，均退出 `0`：

| 文件 | 本次观察 |
|---|---|
| [python_basics.py](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/python_basics.py) | 输出 JSON 和两个标签，捕获 `days=0` 的异常；还保留下面两处复习问题 |
| [unit01_check.py](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit01_check.py) | 正常请求为 3 天；第二个请求当前为 1 天，跳过 `except`，打印“程序结束” |
| [alias_basics.py](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/alias_basics.py) | 当前启用实验 2，结果为 walking、walking、driving、driving |

运行入口，输入在项目根目录的 PowerShell：

```powershell
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe learning_workspace\python_basics.py
.\.venv\Scripts\python.exe learning_workspace\unit01_check.py
.\.venv\Scripts\python.exe learning_workspace\alias_basics.py
```

`unit01_check.py` 本次的实际输出：

```text
{'city': '北京', 'days': 3, 'labels': ['第1天', '第2天', '第3天']}
程序结束
```

目前仍应修正或复查的两点：

1. `python_basics.py` 中 `print("python字典：", request)` 实际打印请求对象，应改为打印 `result`，才能对比字典与 JSON。
2. 该文件“异常处理后，程序继续运行”的打印仍缩进在 `except` 内。若要正常和已处理异常两条路径都继续打印，应与 `try` 对齐。

这两处不妨碍当前脚本退出 `0`，但会影响输出含义和分支行为。总结保留了当前事实，未直接改动练习源码。后续也可统一使用每层四个空格，方便检查缩进。

## 8. 我的掌握程度与待复习清单

已观察到的进展：

- [x] 项目解释器路径和 3.12.15 版本已核对，三个练习脚本能够运行。
- [x] 在引导下串起数据对象、函数、条件、循环、返回字典、异常处理。
- [x] 正确判断 `days=1` 时不会触发“小于 1”的异常。
- [x] 正确判断错误请求改为 `days=1` 后，跳过错误打印，继续打印“程序结束”。
- [x] 能口述浅复制共享内层对象，以及历史跟着变化的原因。
- [x] 已反馈完成故意制造 `IndentationError` 和 `KeyError` 的实验。

下一轮用来检验独立复现：

- [ ] 修正第 7 节两个输出与缩进问题，并分别运行正常、异常两条路径。
- [ ] 不看完整答案，重新组织一个城市、天数、每日标签的小变体；语法可以查。
- [ ] 遇到报错，先自己指出错误对象、字段或分支，再向 AI 请求提示。
- [ ] 自己说明 `Request`、`request`、形参和 `result` 的区别，以及不同文件为什么不自动共享定义。
- [ ] 独立预测两个复制实验，并用“改内层内容”和“替换外层引用”解释。
- [ ] 用本项目例子复述模型、工具、Agent、MCP、FastAPI，以及 HTTP / STDIO 两层连接。

## 9. 下次复习时先回答这些问题

1. 在 IDEA 与 PowerShell 中，怎样证明这次真正使用的是项目 Python？
2. `def describe(request):` 执行时，函数体已经运行了吗？
3. 等号右侧调用结束后，数据怎样交到 `result`？没有 `print` 时会怎样？
4. `request.city` 和 `result["city"]` 各在读取什么？
5. 为什么只生成 `labels`，仍可能出现 `KeyError: 'labels'`？
6. 为什么 `return` 的缩进合法，也仍可能让函数返回 `None`？
7. `def describe(reques):` 的函数体中使用 `request.days`，为什么不能靠 `main` 的同名变量解决？
8. `.get("ctiy")` 返回 `None`，为什么不能算成功取得城市？
9. 将第二个请求依次改为 `0` 和 `1`，哪些打印会执行？返回的字典会自动显示吗？
10. 浅复制的外层与内层分别是否共享？这和行程历史、两个请求的状态干扰有什么关系？

接下来进入单元 2，先练“在一个文件定义数据类，在另一个文件明确导入并使用”，再逐步学习类型校验、异步与超时。继续采用“预测 → 小改动 → 运行 → 解释 → 记录”的方式。
