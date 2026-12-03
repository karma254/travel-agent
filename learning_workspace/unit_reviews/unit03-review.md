# 单元 3 不用模型，先跑通地点、天气和路线

复核日期 2026-11-26。本单元从读不懂 `provider.py` 开始，先自己写简版 `Amap`，再做 HTTP 重试和路线耗时实验，最后回到项目源码。复习时每次只跟一条执行路径，同时记下当前在哪个函数、变量里是什么，以及这一行跑完会去哪里。

2026-11-28 增补了地图入口、异常转换与测试的学习进度，并将速查图重排为 11 张个人易错点卡片。[按遇到的问题找图片](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/README.md)。

## 1. 学到哪里了

| 环节 | 学习记录 |
| --- | --- |
| 地点 → 天气 | 在引导下手写并运行了简版 `Amap`。从广州塔候选中取出 `"440105"`，再打印天气来源、发布时间、查询时间。 |
| HTTP 故障实验 | 跑过一次 503 后重试成功，也跑过 HTTP 200 但正文 `status="0"` 的情况。先试了交互终端，后来用独立脚本逐行跟读。 |
| 路线耗时 | 亲手改过取值、赋值和缩进，跑出 `2.0`、`0.0`、`None`。能解释把缺失写成零会丢掉什么信息。 |
| 项目参考程序 | 已逐行串起教学模式下的查地点、取编码、查天气和打印。实时分支也读到了 HTTP、字段适配和天气结果包装。 |
| MCP 和测试 | 已逐段读过地点入口、参数检查、`try/except` 转换失败结果、路线入口和 stdio 启动；已讲解业务失败、重试与缓存、路线缺失耗时和预报日期四条测试。两组测试在 2026-11-26 实跑共 49 项通过。 |

三个核心文件各有自己的工作。可以借用 Spring 项目的分工来理解。

| 文件 | 职责 |
| --- | --- |
| [app/provider.py](../../app/provider.py) | 外部服务客户端加业务适配层。`get()` 处理 HTTP，`geocode()`、`weather()` 和 `route()` 处理各自的业务字段。 |
| [mcp_servers/maps.py](../../mcp_servers/maps.py) | 地图业务的 MCP 调用入口。函数把参数交给 `Amap`，再把结果交给调用方。 |
| [tests/test_core.py](../../tests/test_core.py) | 用断言固定行为，例如 503 会重试、业务拒绝只查一次、缺少耗时保留 `None`。 |
| [lessons/stage01_provider.py](../../lessons/stage01_provider.py) | 从 Python 直接调用项目版 `Amap` 的参考入口。默认演示地点和当前天气。 |

## 2. 独立练习一：自己写一个地点到天气的程序

源码见 [provider_client.py](../provider_client.py)。原题给的是 `from app.provider import Amap`。学习时先在练习文件里自己定义了一个同名类，只从项目导入 `ok`。简版 `geocode()` 固定给广州塔，简版 `weather()` 固定给时间，刚好可以先专注于 Python 怎么传值。参考程序导入项目版 `Amap`，两处同名的方法各有自己的定义。

### 完整代码对照

```python
import asyncio
from app.provider import ok


class Amap:
    async def geocode(self, address):
        place = {"address": "广州塔", "adcode": "440105"}
        return ok({"candidates": [place]})

    def meta(self):
        return {"source": "我写的模拟数据", "queried_at": "12:00"}

    async def weather(self, adcode, kind):
        data = {"reporttime": "08:00"}
        return ok(data, **self.meta())


async def main():
    provider = Amap()
    result = await provider.geocode("广州塔")
    if not result["ok"]:
        return

    candidates = result["data"]["candidates"]
    if len(candidates) != 1:
        return

    place = candidates[0]
    adcode = place["adcode"]
    weather = await provider.weather(adcode, "current")
    if not weather["ok"]:
        return

    print("来源", weather["source"])
    print("发布时间", weather["data"]["reporttime"])
    print("查询时间", weather["queried_at"])


asyncio.run(main())
```

```text
来源 我写的模拟数据
发布时间 08:00
查询时间 12:00
```

### 从创建对象到拿出编码

1. `from app.provider import Amap` 表示从模块中导入一个**类**。练习版本在文件里直接定义了类。走到 `provider = Amap()` 时才创建对象，`provider` 是程序用来找到这个对象的变量名。
2. `asyncio.run(main())` 运行 `main` 的协程；`await provider.geocode("广州塔")` 等这个方法跑完，再把返回的字典存进 `result`。方法里的 `self` 指向调用它的 `provider`，`address` 收到 `"广州塔"`。
3. `place = {"address": "广州塔", "adcode": "440105"}` 先创建一个地点字典。`[place]` 把**整个字典**放进只有一个元素的列表。
4. `ok({"candidates": [place]})` 把传入的字典放到结果的 `"data"` 下。先看外层的 `result["ok"]`，成功后才去取 `data`。失败结构形如 `{"ok": False, "error": {"code": "...", "message": "..."}}`。
5. `len(candidates)` 数列表里的地点数。这次是 1，进入下一行。`candidates[0]` 取出第一项，再用 `["adcode"]` 拿到字符串 `"440105"`。
6. `provider.weather(adcode, "current")` 把编码和查询类型交给天气方法。成功后取内层的 `reporttime` 和外层的 `source`、`queried_at`。

```text
result（字典）
  └─ ["data"]（字典）
       └─ ["candidates"]（列表）
            └─ [0]（第一个地点字典）
                 └─ ["adcode"] → "440105"（字符串）
```

**读写结果时遇到的卡点**

| 当时的写法或疑问 | 执行时发生什么 |
| --- | --- |
| `if not ["ok"]:` | `["ok"]` 创建了一个非空列表，取反得到 `False`，因此跳过分支。要判断查询结果就写 `if not result["ok"]:`。 |
| `result["candidates"]` 或 `data["address"]` | 键要在它所在的字典里找。先取 `result["data"]`，再取 `data["candidates"]`，地址在候选列表里的某个地点字典上。 |
| `"candidates": place["address"]` 或 `ok({"candidates": place})` | 前一种放进去的是字符串，后一种放进去的是字典。后续代码需要列表，写成 `ok({"candidates": [place]})`。 |
| `candidates[0]` 能直接拿到「广州塔」吗 | 第 0 项是整个地点字典。要拿名称，继续写 `candidates[0]["address"]`。数字下标是列表位置。 |
| `if weather["ok"]: return` | 查询成功就提前退出了。这里需要失败退出，也就是 `if not weather["ok"]:`。 |
| `weather_data["queried_at"]` 报 `KeyError` | `weather_data` 是内层 `weather["data"]`。发布时间在这里，查询时间要用外层的 `weather["queried_at"]`。 |
| `return ok(data, **meta)` 被编辑器提示在函数外部 | 把 `return` 缩进到 `weather()` 函数体内，与给 `data` 赋值那行对齐。 |
| `AttributeError: 'Amap' object has no attribute 'meta'` | 当时的简版类还没有 `meta()`。给同一个类加上 `def meta(self):`，和 `weather()` 的定义对齐。 |
| 类名写成 `Aamp` | 类名和创建对象时使用的名字要一致。`class Amap:` 定义好之后，才能用 `Amap()` 创建该类的对象。 |
| 编辑器自动加了 `from pip._internal.models import candidate` | 练习里的 `candidate` 是自己从字典里取得的变量，删掉这个无关导入即可。 |

练习目录已有空的 `__init__.py`。从项目根目录用 `-m learning_workspace.provider_client` 运行。文件名避开 `json.py`、`httpx.py` 和 `asyncio.py`，以免本地文件遮蔽要导入的模块。

## 3. `self`、`__init__` 和 `**` 最容易卡的三个位置

### 一看到 `Amap(cfg, transport)`，就去找参数在哪接住

项目的 `Amap.__init__(self, settings=None, transport=None)` 在 [provider.py](../../app/provider.py)。Python 创建实例时会自动执行这个初始化方法。`cfg` 交给形参 `settings`，模拟传输器交给形参 `transport`，新实例会存下 `self.cfg` 和 `self.transport`。`settings=None` 时会用 `Settings.load()` 取得配置。

```python
transport = httpx.MockTransport(handler)
provider = Amap(cfg, transport)
```

拆开后，第一行准备一个以后会调用 `handler` 的传输器，第二行把两个值交给 `Amap`。两行都跑完时，请求次数仍是 0。`provider.geocode(...)` 指向哪一段代码，要沿着 `provider = Amap(...)` 看这个 `Amap` 来自哪里。把变量名改成 `client`，对应的调用就写成 `client.geocode(...)`。

### `**` 的读法取决于位置

| 位置 | 当时发生的事 |
| --- | --- |
| 函数定义 `def get(self, path, **params)` | 把额外的带名字参数收进字典，例如 `address="北京"` 收成 `{"address": "北京"}`。 |
| 函数调用 `ok(rows[0], **self.meta())` | 先执行 `self.meta()` 得到字典，再把它展开成 `source=...`、`queried_at=...`、`demo=...` 来调用 `ok`。 |
| 字典里的 `{"ok": True, "data": data, **meta}` | 把 `meta` 的键和值展开到正在新建的字典里。 |

### 跟一遍 `return ok(rows[0], **self.meta())`

```python
weather_record = rows[0]
meta_fields = self.meta()
result = ok(weather_record, **meta_fields)
return result
```

`meta()` 与 `weather()` 同在项目的 `class Amap` 里。`self` 是这次调用天气方法的对象。`ok(data, **meta)` 收到第一个位置参数作为 `data`，剩下的带名字参数进入 `meta`。函数创建并返回新字典，接着 `weather()` 的外层 `return` 再把它交回参考程序。原天气记录现在位于 `weather["data"]`，所以温度取 `weather["data"]["temperature"]`。地点调用传进去的 `data` 则是 `{"candidates": results}`，所以地点结果多一层候选列表。

## 4. 独立练习二：503 重试与 HTTP 200 的业务失败

最初在 Python 交互终端里先试了单次 503，再手动调用两次 `client.get()` 得到 503 和 200。交互终端中的 `>>>` 和 `...` 是提示符。多行函数定义通常需要空行提交，实际学习时改用 IDE 里的脚本运行，便于一次写完再从头看。

后来跑了两个层次的实验。

- **项目版 `Amap` 实验**用 `replace(Settings.load(), mode="live", amap_key="fake-test-key")` 准备配置副本，再把 `httpx.MockTransport(handler)` 传给 `Amap`。这样会进入项目的 HTTP 代码，请求仍由本地 `handler` 接收。教学模式在预置地点那里提前 `return`，因此测不到 HTTP 重试。第一次 503、第二次 200 时，得到 `True 2`，说明调用成功且传输器接到两次请求。
- **独立脚本实验**随后按自己的学习需要去掉 `Amap`、配置和异步代码，只用 `httpx.Client` 和自己写的 `if` 演示同一思路。当前文件 [retry_experiment.py](../retry_experiment.py) 留在第五步的业务失败版本。

### 第四步：第一次 503，第二次 200

复现这个版本时，可把 `handler` 恢复成下面这样。后面的请求和判断逻辑按现有脚本执行。

```python
def handler(request):
    global count
    count += 1
    if count == 1:
        return httpx.Response(503)
    return httpx.Response(200, json={"status": "1", "geocodes": []})
```

```text
count = 0
  ↓ 定义 handler，创建 MockTransport 和 client，此时仍是 0
第一次 client.get(url) → handler 执行 → count = 1 → 返回 503
  ↓ response.status_code == 503 成立
第二次 client.get(url) → handler 执行 → count = 2 → 返回 200
  ↓ 第二次响应存回 response：HTTP 200 且正文 status 为 "1"
查询成功 True，请求次数 2
```

卡住的地方是把**讲解时提前演示的第二次请求**当成了**同一轮里已经发生的事情**。从头实际运行时，`def handler(...)` 只定义函数，`MockTransport(handler)` 把函数交给传输器。等 `client.get(url)` 真正执行，`handler` 内的 `count += 1` 才发生。独立脚本里的 `global count` 指向文件开头的计数器，测试函数里的 `nonlocal count` 指向外层测试函数中的计数器。

### 第五步：第一次就返回 HTTP 200，正文是 status 0

保留计数，将 `handler` 的返回改成一条 `httpx.Response(200, json={"status": "0"})`。如果仍保留第一次返回 503 的分支，会先重试，然后业务判断失败，输出 `False / 2`。去掉 503 分支后，才复现本步骤的 **`False / 1`**。

```python
query_ok = response.status_code == 200 and response.json()["status"] == "1"
```

左边检查 HTTP，右边从正文的字典中取 `"status"` 做比较。左边为真，程序才看右边。这一轮是 `True and False`。HTTP 200 表示 HTTP 层收到了成功响应，正文里的 `"0"` 表示地图服务没有成功处理本次查询。账号权限、配额或 Key 类型等导致的业务拒绝需要按原因处理。故障模拟使用测试传输。

## 5. 独立练习三：路线耗时怎么从秒变成分钟

源码见 [route_duration_experiment.py](../route_duration_experiment.py)。这个脚本把项目里紧凑的 `numeric(cost.get("duration"), 60)` 拆成几步，三轮都按「取出原值 → 判断缺失 → 算分钟 → 建字典」执行。

```python
cases = [
    ("有耗时", {"duration": "120"}),
    ("耗时为零", {"duration": "0"}),
    ("缺少耗时", {}),
]

for label, cost in cases:
    print(label, cost)
    duration_seconds = cost.get("duration")
    if duration_seconds is None:
        duration_minutes = None
    else:
        duration_minutes = float(duration_seconds) / 60

    route = {"duration_minutes": duration_minutes}
    print(duration_seconds)
    print(duration_minutes)
    print(route)
```

| 循环拿到的 `cost` | 取出的秒 | 计算过程 | 最终字典 |
| --- | --- | --- | --- |
| `{"duration": "120"}` | 字符串 `"120"` | 走 `else`，`120.0 / 60` | `{"duration_minutes": 2.0}` |
| `{"duration": "0"}` | 字符串 `"0"` | 走 `else`，`0.0 / 60` | `{"duration_minutes": 0.0}` |
| `{}` | `None` | 走 `if`，把 `None` 赋给分钟变量 | `{"duration_minutes": None}` |

**练习里亲手排过的错误**

- `cost["duration"]` 遇到空字典会抛 `KeyError`，改用 `cost.get("duration")`。赋值用 `duration_minutes = None`，判断用 `duration_seconds is None`。
- 变量名写成 `float_duration_seconds` 不会触发转换。要调用 `float(duration_seconds)`，再除以 60。转换结果存到 `duration_minutes`，原字符串还在 `duration_seconds`。
- 提前创建 `route` 会把当时的字符串 `"120"` 存进去。后来重新给变量赋值，之前创建的字典仍保留原先的值。
- 如果 `route = ...` 只缩进在 `else` 下，第三轮会跳过创建字典，最后仍打印第二轮留下的 `0.0`。让它和 `print(route)` 对齐，每轮都在 `if/else` 之后创建字典。
- `print("120")` 和 `print(120)` 都显示 `120`。打印整个字典时，里面的字符串会显示引号。可以用 `type(duration_seconds)` 核对。输出 `退出代码为 0` 只说明脚本正常结束，仍要看每一轮的值对不对。

你最后的解释是「分不清，因为返回的和耗时为零打印得一模一样」。`0.0` 代表接口明确给了零，`None` 代表没给耗时。序列化为 JSON 时，`None` 写成 `null`。

项目的 [路线解析](../../app/provider.py#L170) 会读取 `route.paths`，最多处理前三条路线。它用 `numeric(path.get("distance"), 1000)` 把米转为公里，用 `numeric(cost.get("duration"), 60)` 把秒转为分钟。`numeric()` 还会舍入到两位小数，为缺失、转换失败或非有限数值保留 `None`。参考程序本身只演示地点和天气，路线行为由这个练习和测试补上。

## 6. 教学模式参考程序：完整跑一遍

[参考程序](../../lessons/stage01_provider.py) 默认地址是 **北京**。本节的数值来自项目自带的教学数据。独立练习的输入则是广州塔。

### 图 1 从输入找到北京市

```mermaid
flowchart TD
    A["args.address = 北京，mode = demo"] --> B["Amap.geocode：检查字符串和长度"]
    B --> C["strip() 去掉地址、城市首尾空白"]
    C --> D["进入教学分支，读取预置 records"]
    D --> E["aliases.get(address, address) 得到 北京"]
    E --> F["识别 city_name = 北京，筛选地址等于 北京市 的记录"]
    F --> G["exact[:5] 取前五项；本次只有一项"]
    G --> H["return ok(...)，结果交回 place"]
```

`strip()` 会返回去掉首尾空白的字符串，中间空白保留。`address, city = address.strip(), city.strip()` 可以拆成分别给两个变量赋值。`aliases.get(address, address)` 里的两个 `address` 值相同，第一个是查找键，第二个是找不到时的默认值。比如「深圳机场」能查到别名，「北京」查不到就沿用原输入。城市名识别把「北京」和「北京市」都归到 `city_name = "北京"`。如果是城市名，就找地址正好为「北京市」的记录；如果是普通关键词，教学分支会查地址中是否包含它。空的 `city` 表示这次没有另加城市过滤条件。教学分支一旦 `return`，这次查询就结束了。

### 图 2 从 place 取出 adcode

```mermaid
flowchart TD
    A["place（外层结果字典）"] -->|"取 data"| B["data（内层字典）"]
    B -->|"取 candidates"| C["candidates（列表）"]
    C --> D{"恰好一项？"}
    D -->|"是"| E["用 [0] 拿到北京市的整个地点字典"]
    E -->|"取 adcode"| F["字符串 110000"]
    D -->|"否"| G["打印候选确认提示并结束"]
```

```python
place = {
    "ok": True,
    "data": {
        "candidates": [
            {
                "address": "北京市",
                "location": "116.407526,39.904030",
                "adcode": "110000",
                "level": "市",
            }
        ]
    },
    "source": "教学模拟数据",
    "queried_at": "2026-11-26T16:54:22+08:00",
    "demo": True,
}
```

程序先打印地点结果，再用 `place.get("data", {}).get("candidates", [])` 取列表。这次两层都存在，也可以用 `place["data"]["candidates"]` 来理解。实际代码确认候选数为 1 后，再执行 `candidates[0]["adcode"]`。像教学数据里的「人民公园」可以匹配广州和深圳两条记录，候选数检查会阻止在地点还没确定时继续查天气。

### 图 3 查当前天气并打印

```mermaid
flowchart TD
    A["weather('110000', 'current')"] --> B["检查 adcode 是六位数字字符串，kind 受支持"]
    B --> C["教学分支：adcode[:2] 得到 11，查表得到北京"]
    C --> D["生成 data：晴（模拟）、温度 23、reporttime 等"]
    D --> E["ok(data, **self.meta()) 生成天气结果字典"]
    E --> F["参考程序拿到 weather，另加 application_time"]
    F --> G["json.dumps() 转成 JSON 文本，print() 打印"]
```

`json.dumps(..., ensure_ascii=False, indent=2)` 让中文直接显示，并为每层缩进两格。天气数据直接放进 `weather["data"]`；查询时间、来源和教学标记在 `weather` 的外层。最终打印时又加了一层 `{"weather": weather, "application_time": now()}`。

| 字段 | 在哪里取 | 表示什么 |
| --- | --- | --- |
| `ok` | `weather["ok"]` | 这次天气查询的业务结果 |
| `source` | `weather["source"]` | 教学模拟数据或高德 Web 服务 |
| `demo` | `weather["demo"]` | 是否为教学数据 |
| `reporttime` | `weather["data"]["reporttime"]` | 提供方的数据发布时间，教学分支用当前时间模拟 |
| `queried_at` | `weather["queried_at"]` | 应用查询时间 |
| `application_time` | 和最外层打印数据里的 `"weather"` 并列 | 参考程序准备打印时记录的应用时间 |

08:00 发布、12:00 查到的天气，可以写「气温 25°C，数据于 08:00 发布，程序于 12:00 查询」。仅凭这两个时间无法确定实际测量时刻。教学模式下几个时间也可能恰好显示为同一秒，字段含义仍各自独立。模拟的温度和距离只供练习。

如果 `weather["ok"]` 是 `False`，应读取 `weather["error"]` 中的错误码和消息，向用户说明查询失败。成功的天气描述只在查到天气时生成。

## 7. 实时分支：把自己的实验对回项目源码

1. **准备请求。** `geocode()` 的实时分支调用 `self.get('/v3/geocode/geo', address=address, city=city)`。`self.get()` 是项目自己的公共请求方法。它组合域名与路径，将 Key 和 `**params` 放入请求参数，再由 `httpx.AsyncClient` 的 `client.get(...)` 发 HTTP。
2. **HTTP、正文和重试。** `for attempt in range(2)` 的第一轮是 `attempt == 0`。第一次遇到 429、5xx 或代码列出的网络异常时，等待 0.5 秒，`continue` 跳回循环再试。收到可继续处理的响应后，`raise_for_status()` 检查 HTTP 状态，再用 `response.json()` 读正文。
3. **业务状态。** 正文须是字典，`body.get("status")` 须为字符串 `"1"`。模拟返回 `{"status": "0", "infocode": "10001"}` 时，项目抛出 `ProviderError`，错误码是 `AMAP_10001`。缺少 `infocode` 时会得到 `AMAP_UNKNOWN`。这里直接抛错，没有重试；成功正文才会进缓存。同一路径和参数在 120 秒内可以命中缓存。
4. **地点字段适配。** `geocode()` 从 `body.get("geocodes", [])[:5]` 取最多五条记录。列表推导式每轮创建一个新地点字典，作用等同于普通循环里的 `results.append(...)`。项目把 `formatted_address` 整理为 `address`，再保留 `location`、`adcode`、`level`。返回 `ok({"candidates": results}, **self.meta())` 后，调用方仍能按相同层级取编码。
5. **天气字段适配。** `weather("110000", "current")` 把行政区编码放进高德天气接口名为 `city` 的参数，当前天气对应 `extensions="base"`。正文当前天气使用 `lives` 键，预报使用 `forecasts`。列表为空时返回 `NO_WEATHER`；有记录时执行 `return ok(rows[0], **self.meta())`，第一条记录就成为 `weather["data"]`。

地理编码适合把用户已经给出的地址或地点解析为坐标和行政区编码。「北京市」匹配到城市级记录时，坐标代表该层级的位置。「帮我找附近的咖啡馆」则需要完整的 POI 搜索能力，例如按关键词、类别和周边范围搜索。拿到城市级坐标后，还需要确认用户的具体路线起点。

## 8. 读到的 MCP 入口与测试

先把 [maps.py](../../mcp_servers/maps.py) 当作一组普通函数。文件开头创建项目版 `provider = Amap()`。这个文件的 `geocode(address, city="")` 做基本长度检查，再执行 `return await provider.geocode(address.strip(), city.strip())`。它接收任务，交给 provider，最后返回结果。

`except ProviderError as exc:` 接住 ProviderError，并用 `exc.code` 和 `exc.message` 调用 `failed(...)`，把异常转换成调用方能读取的失败结果。路线入口 `plan_route()` 则把起点坐标、终点坐标、出行方式和偏好交给 `provider.route(...)`。直接运行文件时，`mcp.run(transport='stdio')` 启动服务。`@mcp.tool()` 目前只需记作登记工具，工作机制留待后续单元。

测试中 `with pytest.raises(ProviderError) as exc:` 表示预期指定异常，`exc.value` 才是被接住的错误对象。若没有抛错或异常类型不符，测试失败。`assert` 检查条件必须成立。缓存测试连续调用两次查北京，首次经历 503 和 200，第二次同参命中缓存，所以累计 HTTP 请求仍为两次。

### 本单元讲解中最容易丢失的位置

本次对话反复卡住的地方，是刚弄清一个值，又遇到新的函数名或紧凑语法。例如 `geocode` 来自哪个类、`meta` 定义在哪里、函数返回给谁，以及当前究竟执行到了第几次请求。讲解中曾先假设两次 handler 已执行、再跳回程序开头，导致计数器的时间点混淆。复习时在纸上记三个东西：当前函数、刚执行完的行、变量当前的值。每轮循环单独跟完，再换下一轮。

你提出应自己打代码、在不懂时停下，并指出复述答案式提问帮助有限。后续复习采用实际错误对照和短代码实验；需要拆行时，明确指出展开后的写法与源码的对应关系。读完一轮讲解代表已有跟读记录，独立重写或独立复现可继续用文末练习核对。

| 测试 | 建议先盯住的断言 |
| --- | --- |
| `test_provider_rejects_business_error_without_retry` | HTTP 200 但业务拒绝，错误码 `AMAP_10001`，`count == 1`。 |
| `test_provider_retry_and_cache` | 第一次查北京经历 503 和 200，第二次同参查北京走缓存，两个方法调用合计仍只有两次 HTTP 请求。 |
| `test_route_v5_missing_cost_is_not_zero` | 驾车路径、`show_fields=cost` 和少收费策略入参正确。1234 米变成 1.23 公里，缺失的耗时仍是 `None`。 |
| `test_forecast_returns_explicit_dates` | 教学预报有明确日期。 |
| [tests/test_provider_v2.py](../../tests/test_provider_v2.py) | 可继续对照候选歧义、城市过滤、指定日期、坐标格式、非有限路线数值和路线步骤截断。 |

## 9. 复跑命令与复习题

在项目根目录的 PowerShell 运行：

```powershell
.\.venv\Scripts\python.exe -m lessons.stage01_provider
.\.venv\Scripts\python.exe -m learning_workspace.provider_client
.\.venv\Scripts\python.exe -m learning_workspace.retry_experiment
.\.venv\Scripts\python.exe -m learning_workspace.route_duration_experiment
.\.venv\Scripts\python.exe -m pytest tests/test_core.py tests/test_provider_v2.py -q
```

本次复核得到参考程序的北京市候选和「晴（模拟）」天气、独立客户端的三行时间与来源输出、当前重试脚本的 `False / 1`，以及三条路线练习的 `2.0 / 0.0 / None`。两组测试共 **49 passed**。复核运行时加了 `-X utf8` 便于读取中文，测试加了 `-p no:cacheprovider` 避免生成缓存。

**先动手，再回头对照**

1. 闭卷画出地点返回字典。用四行取到北京市的 `"110000"`，每行旁边写出取值之前和之后的数据类型。
2. 用两个本地 `handler` 从头复现 `503 → 200` 和 `200 + status="0"`。分别指出何时调用第一次 `handler`，哪一行决定是否重试。
3. 把 `route = ...` 暂时缩进到 `else`，预测第三轮会打印什么，再按执行顺序解释原因。
4. 从 `return ok(rows[0], **self.meta())` 往里追，写出两次函数返回分别交给谁，最后画出温度和查询时间的位置。
5. 分别用一句话说明 `get()`、`geocode()`、`maps.py` 的职责，并说明「北京市」和「找附近咖啡馆」为什么需要不同的查询能力。

**三道面试题的答法**

- **为什么保留 `None`？** 接口没给耗时时，实际耗时未知。保留 `None` 可以区分缺失与明确返回的零，序列化为 JSON 后是 `null`。
- **为什么不能把查询时间说成观测时间？** 查询时间是应用读到数据的时间，发布时间是提供方发布数据的时间。实际观测时间需要提供方给出对应字段。
- **接口业务错误和 HTTP 错误有什么区别？** HTTP 错误先看响应状态码，业务结果再看正文的 `status`。503 在这个项目里可以触发一次临时重试；HTTP 200 加业务拒绝，应保留失败信息并按原因处理。
