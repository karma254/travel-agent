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
        duration_minutes = float(duration_seconds)/ 60
    route = {"duration_minutes": duration_minutes}
    print(duration_seconds)
    print(duration_minutes)
    print(route)
    # 练习 1：取出 duration，存到 duration_seconds，再打印它。

    # 练习 2：把秒换算成分钟，缺少耗时时保留 None。
    # 练习 3：把结果放进字典的 duration_minutes 字段。
