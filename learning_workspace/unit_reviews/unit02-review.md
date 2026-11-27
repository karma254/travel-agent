# 单元 2 模块、类型校验、虚拟环境与异步

复核日期 2026-11-21。依赖和 demo 配置已检查，四项增量实验已在引导下运行。本单元最值得复习的是沿着实际执行顺序读代码，分清一个名字指向什么、这一行会不会推进函数体，以及什么条件满足后才会走到下一行。

## 1. 模块、依赖和配置

| 文件或写法 | 在项目里负责什么 |
|---|---|
| `import asyncio`、`import time` | 导入 Python 标准库模块。`asyncio.gather` 函数来自 `asyncio`，`time.perf_counter` 函数来自 `time`。 |
| `from learning_workspace.models import WeatherRequest` | 从练习目录下的 `models.py` 导入模型类。`model_check.py` 是调用这个类的练习入口。 |
| [app/config.py](../../app/config.py) | `Settings` 集中保存环境变量读入后的配置，职责类似 Spring 的配置对象。这里用的是冻结的 dataclass，`Settings.load()` 显式做类型转换、模式检查和数值范围检查。 |
| [requirements.txt](../../requirements.txt) | 声明工程依赖和允许的版本范围，类似在 Maven 的 `pom.xml` 中声明依赖。例如 `pydantic>=2.10,<3`。 |
| [requirements.lock.txt](../../requirements.lock.txt) | 固定本次 Windows / Python 3.12 环境的精确版本，例如 `pydantic==2.14.2`。首次复现按锁文件安装。研究升级时，根据 `requirements.txt` 的范围重新解析依赖，并重新测试。 |

在 PowerShell 的项目根目录执行。`-m` 让选定的 Python 按模块名运行入口。`-m pip`、`-m scripts.doctor` 和 `-m learning_workspace.model_check` 用的是同一条规则。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check

if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
.\.venv\Scripts\python.exe -m scripts.doctor
```

条件检查只在 `.env` 缺失时复制模板。`load_dotenv(..., override=False)` 保留进程里已有的同名环境变量。学习时用 `APP_MODE=demo`，模型和地图配置项可以留空。记录配置时只记状态，检查包时只记版本和路径。

本轮 `pip check` 输出 `No broken requirements found.`。`doctor` 确认项目 Python 为 **3.12.15**，`Mode: demo`，`Engine: guarded`，模型和地图的三个配置项均显示 `not configured`，最终输出 `Configuration OK`。这条结果的范围是本机配置、导入条件和列出的依赖版本。远程凭据和工具调用需要各自的实际验证。

## 2. 顺序、并发与异步程序的完整执行过程

练习入口是 [async_basics.py](../async_basics.py)。原始实验的两次查询都在 `query` 内用 `await asyncio.sleep(0.2)` 模拟 I/O 等待，然后把 `{"label": label, "demo": True}` 交回调用方。

### 2.1 谁定义、调用和运行 query

1. Python 导入模块，读到 `async def query(...)` 和 `async def main()` 时定义两个协程函数。脚本走到末尾时，`main()` 创建一个协程对象。
2. Python 标准库 `asyncio` 实现了事件循环。`asyncio.run(main())` 创建事件循环，让它运行 `main` 的函数体，运行完毕后关闭事件循环。
3. 在 `main` 中，`query("起点")` 是一次协程函数调用。它先生成一个协程对象，记住参数和后续执行所需的状态。直接 `await` 这个对象时，才会开始推进对应的函数体。
4. `query` 的第一行打印 `进入 query`。下一行执行内部的 `await asyncio.sleep(0.2)`，查询在计时结束前暂停，事件循环可以推进已经安排好的其他工作。到期后查询恢复，执行 `return`，把字典交回等待它的代码。

```python
pending = query("起点")   # 这里得到协程对象
first = await pending    # 这里得到 query 返回的字典
```

`await` 是 Python 关键字。`await pending` 可以读成“等这个操作完成，取它的结果”。待执行的协程可以在这里开始运行。上面的两行都执行完后，`pending` 仍指向已执行完的协程对象，`first` 指向返回的字典。`query` 是自己定义的协程函数，`asyncio.gather` 是模块里的函数。

### 2.2 两段程序中的数据和时间

```text
main 开始
  │
  ▼
顺序段记录 started
  await query("起点") → 等约 0.2 秒 → 返回字典给 first
  await query("终点") → 等约 0.2 秒 → 返回字典给 second
  打印 first、second 和本段耗时
  │
  ▼
并发段重新记录 started
  main 调用 query("起点") 和 query("终点") → 得到两个新协程
  gather 安排这两个协程 → main 等整组结果
      起点 [等待约 0.2 秒] ─┐
      终点 [等待约 0.2 秒] ─┴→ 两个字典按传入顺序组成 results
  打印 results 和本段耗时
  │
  ▼
当前练习继续执行超时实验 → main 结束 → asyncio.run 关闭事件循环
```

`await asyncio.gather(query("起点"), query("终点"))` 从括号内往外读。`main` 先调用两次 `query`，`gather` 收到的是两个已经带上参数的协程对象，并把它们都安排给事件循环。外层的 `await` 等整组完成。两个查询各自仍有一次内部 `await`，起点暂停时终点就能进入自己的等待。**决定耗时差异的是第二次查询什么时候有机会开始**。

`time.perf_counter()` 读的是单调计时器，返回值单位为秒。`started = time.perf_counter()` 保存起始读数，`time.perf_counter() - started` 是当前读数减起始读数。例如起始读数 100.000，打印前读数 100.412，相差约 0.412 秒。两段各自给 `started` 赋值，各算各的耗时。本次复跑顺序约 **0.412 秒**、并发约 **0.203 秒**。这些数字体现的是同一个事件循环里模拟 I/O 等待的重叠，持续的同步 CPU 计算仍会占用事件循环。

工程里的地点与天气有输入依赖。先 `await` 地点解析，确认一个地点后取得 `adcode`，再发起天气查询。[地点与天气的练习入口](../../lessons/stage01_provider.py)

## 3. 增量实验一 删除一个 await

我把顺序段的第一行临时改成了 `first = query("起点")`，保留第二行的 `await`，并在 `query` 函数体第一行加上打印。实际日志里，顺序段只有 `进入 query 终点`。`print("顺序", first, second, ...)` 显示了一个协程对象和一个字典，耗时约 **0.214 秒**。并发段仍然运行了两次查询，耗时约 **0.202 秒**。脚本还报出 `RuntimeWarning: coroutine 'query' was never awaited`。

| 我当时的疑问 | 从输出怎么解释 |
|---|---|
| 已经写了 `query("起点")`，为什么里面的 `await asyncio.sleep(0.2)` 没执行？ | 调用协程函数得到协程对象。这个对象只被赋值和打印，函数体停在尚未开始的状态。内部 `await` 要等执行到它所在的那一行才起作用。 |
| 为什么 `first` 打印 `<coroutine object query at ...>`？ | 那就是 `first` 存的值。`print` 显示对象的文本表示。字典要等到这一次查询执行 `return` 时才会产生。 |
| 删了 `await` 为什么还有约 0.2 秒？`first` 会不会先打印？ | `main` 先创建起点协程，再在 `second = await query("终点")` 处等终点返回，之后才一次打印 `first`、`second` 和耗时。计时覆盖了终点的等待。 |
| 后来明明打印了 `进入 query 起点`，为什么还有警告？ | 并发段和超时段各自重新调用了 `query("起点")`。每次调用都会创建新的协程。警告指的是顺序段里始终没有执行的那一个。 |

恢复 `first = await query("起点")` 后，顺序段先进入起点查询并取得字典，再进入终点查询，耗时回到约 **0.4 秒**。当前文件保留了恢复后的写法和进入函数体的打印。

## 4. 增量实验二 给查询设置超时

```python
try:
    result = await asyncio.wait_for(query("起点"), timeout=0.01)
except TimeoutError:
    print("超时：查询未在 0.01 秒内完成")
else:
    print("查询成功", result)
```

`query(...)` 先创建查询协程。执行外层 `await` 后，`wait_for` 开始带时限的等待，查询也开始运行。本轮实际先打印了 `进入 query 起点`，随后打印超时信息。两个数字各管一件事。`sleep(0.2)` 是查询要等的时间，`timeout=0.01` 是给查询的等待时限。

时限到达时，这次查询仍停在 `sleep`，所以它被取消，`wait_for` 抛出 `TimeoutError`。`result` 没有完成赋值，程序转到 `except`。当前文件捕获的是 `asyncio.TimeoutError`，在项目使用的 Python 3.12 中它是内置 `TimeoutError` 的别名。

对照时可只把时限改成 `0.5`。查询约 0.2 秒后正常返回，程序会执行 `else`。因此“`await` 等查询完成”包含成功拿到结果或收到异常两种情况。

## 5. 增量实验三 从模型字段查到业务数据

在 [models.py](../models.py) 定义 `WeatherRequest(BaseModel)`，字段为 `target_date: date`。[model_check.py](../model_check.py) 导入模型。练习先让普通函数原样返回输入，再显式调用 Pydantic 校验，最后用解析后的日期查模拟字典。字典只含 `2030-01-01` 的天气。

```python
def echo_date(value: date) -> date:
    return value

result = echo_date(raw_date)
request = WeatherRequest.model_validate({"target_date": raw_date})
weather = weather_by_date.get(request.target_date)
```

| 这一层 | 依据 | 实验里怎样看到 |
|---|---|---|
| 类型提示 | 函数参数和返回值上的 `date` 表达预期类型，IDE 和静态检查器可以使用它。 | 调用 `echo_date("2030-02-30")` 得到 `str`。函数体按原样返回。 |
| 模型校验 | 执行 `model_validate(...)` 时，Pydantic 根据模型字段声明和配置检查输入。本例会尝试把合法字符串转换成 `date`。 | `"2030-02-30"` 被拒绝。换成 `"2030-01-02"` 后，原输入仍是 `str`，`request.target_date` 是 `date`。 |
| 业务校验 | 根据当前天气数据检查目标日期是否有记录。 | `2030-01-02` 通过模型校验，字典查询得到 `None`。`2030-01-01` 也通过模型校验，并查到 `晴（模拟）`。 |

输入 `2030-02-30` 时，我先看到了 `2030-02-30 str`，然后在 `model_validate(...)` 处看到 `ValidationError`。其中 `target_date` 指出出错字段，`day value is outside expected range` 指出日期值越界。这次异常未捕获，进程退出代码为 `1`，后面的天气查询没有执行。把输入改成合法日期后，学习重点转到第三轮。**同一个合法日期是否有天气数据，取决于业务数据。** 只要往模拟字典里加上 `2030-01-02` 的天气，模型照样通过，业务结果才会由查不到变成查得到。

当前脚本保留 `2030-01-01` 的通过分支。真实工程也有相同的两层问题。`weather_on_date` 先解析传入日期，再查预报结果有没有该日期。查不到时可返回 `OUT_OF_RANGE` 和 `available_dates`。[指定日期的天气查询](../../app/provider.py)

## 6. 增量实验四 同一条 pip 命令检查不同环境

我先在 `(.venv) (base)` 的同一个 PowerShell 里分别运行裸写的 `python` 和显式的 `.\.venv\Scripts\python.exe`。两组打印出的解释器路径、Python 版本、Pydantic 版本和安装位置完全一样。这是因为激活 `.venv` 把项目的 `.venv\Scripts` 放到了 `PATH` 前面，PowerShell 查找 `python` 时也选中了项目解释器。

后来通过 `& $systemPython` 显式调用系统解释器，虽然提示符仍是 `(.venv) (base)`，`sys.executable` 显示的已是系统 Python。`(base)` 表示 Conda 的默认环境处于激活状态。本次命令实际用了哪个 Python，以 `sys.executable` 为准。

| 调用入口 | 实测解释器 | Python | Pydantic |
|---|---|---|---|
| 当前终端的 `python` 或显式 `.\.venv\Scripts\python.exe` | `C:\Users\C\IdeaProjects\travel-agent\.venv\Scripts\python.exe` | 3.12.15 | 2.14.2，安装位置为项目的 `.venv\Lib\site-packages` |
| 显式指定 `$systemPython` | `C:\Users\C\AppData\Local\Programs\Python\Python311\python.exe` | 3.11.9 | `Package(s) not found: pydantic` |

```powershell
$systemPython = 'C:\Users\C\AppData\Local\Programs\Python\Python311\python.exe'
& $systemPython -c "import sys; print(sys.executable); print(sys.version.split()[0])"
& $systemPython -m pip show pydantic | Select-String '^(Version|Location):'

.\.venv\Scripts\python.exe -c "import sys; print(sys.executable); print(sys.version.split()[0])"
.\.venv\Scripts\python.exe -m pip show pydantic | Select-String '^(Version|Location):'
```

`python -m pip` 由命令最前面选定的 Python 执行，因此检查的是那个解释器所用环境里的包。工程练习固定使用 `.\.venv\Scripts\python.exe`。前面 IDE 日志里的 `uv run ...\.venv\Scripts\python.exe ...` 则是 IDE 的启动方式，也可以用 `sys.executable` 核实。

## 7. 验收和自测

本轮已经在引导下实现并运行异步实验和四项增量练习。复述中已经说准了 `second` 会等终点查询返回字典，以及两次查询通过 `gather` 可以重叠等待。曾把 `first` 的打印放在 `second` 前面，后来用同一条 `print` 的实际位置和输出顺序纠正。模型的三种日期结果和两个解释器的路径也已核对。脱离现成代码写出最小示例，可作为下一次独立复现。

```powershell
.\.venv\Scripts\python.exe .\learning_workspace\async_basics.py
.\.venv\Scripts\python.exe -m learning_workspace.model_check
```

1. 解释 `first = query("起点")`、`first = await query("起点")` 的右边各产生什么，分别在什么时候能看到 `进入 query 起点`。
2. 删除顺序段第一个 `await` 后，预测 `进入 query`、`顺序` 和警告对应哪次调用。解释约 0.2 秒从哪里来，再实际运行核对。
3. 展开 `await asyncio.gather(query("起点"), query("终点"))`，分别指出谁调用查询、谁安排协程、`main` 等什么，以及结果怎样装进列表。
4. 分别设 `timeout=0.01` 和 `timeout=0.5`，预测会执行 `except` 还是 `else`，然后解释 `result` 在什么时候完成赋值。
5. 对 `2030-02-30`、`2030-01-02`、`2030-01-01`，逐个预测普通函数、模型和天气数据给出的结果。只加一条模拟天气记录，观察哪一层的结果会变。
6. 用 `sys.executable` 和 `-m pip show pydantic` 验证两个环境。解释为什么提示符有 `(.venv)` 时，显式路径仍能运行系统 Python。
7. 延伸题。若在 `async def` 里直接调用很慢的同步数据库查询，事件循环会怎样？小型本地工程何时可以接受，高并发时可以如何改？先从“这次调用等待期间，事件循环能不能推进其他工作”分析。

[Agent 工程学习指南](../../docs/Agent工程学习指南.md)
