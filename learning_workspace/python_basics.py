# 本次练习的排错记录（主要是运行时异常）
#
# 1. 函数名称不一致 → NameError
#    定义的是 display_request，调用时却写 describe。
#    定义和调用必须使用同一个名称。
#
# 2. 对象属性拼错 → AttributeError
#    Request 定义了 days，代码却访问 request.data。
#    正确写法是 request.days。
#
# 3. 变量名称不一致
#    reslt 和 result 是两个不同的名字。
#    本练习的赋值、打印、assert 统一使用 result。
#
# 4. return 缩进错误 → 返回 None，随后出现 TypeError
#    return 放在 if 内部，天数合法时会跳过它。
#    函数执行结束却没有返回值，就默认返回 None。
#    None 不能像字典一样使用 result["city"]。
#    正确缩进：return 与 if 对齐，raise 在 if 内部。
#
# 5. 误导入了无关变量
#    result 是在 main() 中赋值创建的局部变量。
#    不需要 from redis.commands.search import result。
#
# 补充知识：
# range(2) 产生 0、1，终点 2 不包含在内。
# [day for day in range(2)] 得到列表 [0, 1]。
# -> dict 是类型提示，不会在运行时强制函数返回字典。


# 增量练习 1：生成并返回 labels
#
# 1. 区分总天数与循环变量
#    request.days 是请求中的总天数，例如 2。
#    day 是循环变量，依次取 1、2。
#    Request 没有 day 属性，写 request.day 会出现 AttributeError。
#
# 2. 给变量赋值不等于循环
#    day = request.days 只会把总天数赋给 day。
#    要逐天生成标签，需要使用循环或列表推导式：
#    labels = [f"第{day}天" for day in range(1, request.days + 1)]
#    range 不包含终点，因此终点加 1，才能包含最后一天。
#
# 3. f-string 用于拼接字符串
#    f"第{day}天" 会将 day 的值填入字符串。
#    day 为 1 时，得到 "第1天"。
#
# 4. 区分打印与返回
#    print() 将内容显示到屏幕。
#    return 将数据交给调用者。
#    打印标签不会自动把标签加入返回字典。
#
# 5. 创建变量后，还需要将它放进返回字典
#    在 return 的字典中增加 "labels": labels。
#    左边 "labels" 是字典的键，右边 labels 是列表变量。
#    调用者才能通过 result["labels"] 读取这个列表。
#    如果返回字典缺少这个键，就会出现 KeyError: 'labels'。


# 增量练习 3：捕获 ValueError
#
# 1. raise 用于主动抛出异常
#    days < 1 时，describe() 执行 raise ValueError(...)。
#    函数立即中断，后面的标签生成和 return 不再执行。
#
# 2. try 中放入需要处理异常的调用
#    describe() 虽然定义在外部，但在 try 中调用它，
#    它抛出的 ValueError 也能被对应的 except 捕获。
#
# 3. except ValueError as error 的含义
#    捕获 ValueError，并用 error 保存异常对象。
#    print(error) 可以显示创建异常时填写的错误信息。
#
# 4. 注意异常处理的范围
#    try 之前的调用如果报错，不会由后面的 except 处理。
#    本练习中，正常请求使用 days=2；
#    错误请求使用 days=0，并在 try 内调用 describe()。
#
# 5. 注意 except 后面代码的缩进
#    缩进在 except 内：只有捕获到匹配异常时才执行。
#    与 try 对齐：正常执行或处理完匹配异常后，继续执行。
#
# 6. 捕获异常不会让错误输入变合法
#    days=0 仍然不符合业务要求。
#    捕获异常让程序显示友好提示，并按预定流程继续运行。
import json
from dataclasses import dataclass

@dataclass
class Request:
    days: int
    city: str
def describe(request: Request)-> dict:
    if request.days<1:
       raise ValueError("days 必须是正数")
    labels=[
        f"第{day}天"
        for day in range(1,request.days+1)
    ]
    return {
        "city": request.city,
        "days": request.days,
        "demo": True,
        "labels": labels
    }
def main():
    request=Request(city="北京",days=2)
    result=describe(request)
    print("python字典：",request)
    print("JSON文本：",json.dumps(result,ensure_ascii=False))
    print(result["city"])
    #print([day for day in range (request.days)])
    print(result["labels"])
    assert result["demo"] is True
    try:
        bad_request = Request(city="北京",days=0)
        describe(bad_request)
    except ValueError as error:
        print("输入错误", error)

        print("异常处理后，程序继续运行")

if __name__ == "__main__":
        main()