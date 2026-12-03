# 1. 准备消息历史、工具注册表和循环上限
import asyncio
# 导入异步运行工具，用来启动异步函数
import json
# 用于将工具结果转换成 JSON 文本
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage, ToolMessage
# 新增 AIMessage，用来构造脚本模型的回复
# 导入系统消息、用户消息和工具结果消息，用于回填执行结果
from pydantic import BaseModel,ConfigDict, Field, ValidationError
# 导入参数模型基类、配置工具、字段规则和校验异常


class AddArguments(BaseModel):
    # 定义加法参数模型，继承 BaseModel 后可以使用 Pydantic 校验
    model_config = ConfigDict(extra="forbid")
    # 拒绝 a、b 之外的多余字段
    a: int =Field(strict=True)
    # 参数 a 必须是整数，不接受字符串 "17"
    b: int =Field(strict=True)
    # 参数 b 必须是整数，不接受字符串 "25"

def add(a:int,b:int) -> int:
    # 定义普通加法函数，两个参数和返回值的类型提示都是整数
    return a+b
# 计算两个数的和，并返回结果
def multiply(a:int,b:int) -> int:
    # 定义乘法函数，a、b 和返回值的类型提示都是整数
    return a*b
    # 将两个参数相乘，并把结果返回给调用方
tools={
    # 创建工具注册表，用工具名称查找对应配置
    "add":{
        # 注册名为 add 的工具
        "schema":AddArguments,
        # 指定参数校验模型，执行前用它检查输入
        "execute":add,
        # 指定实际执行函数，这里保存函数本身，不加括号
    },
    # add 工具的配置结束
    "multiply":{
        # 注册一个名为 multiply 的工具
        "schema":AddArguments,
        # 复用参数校验模型，因为乘法也要求传入两个整数 a 和 b
        "execute":multiply,
        # 把乘法函数存入注册表，等收到请求时再执行
    },
    # 结束 multiply 的配置
}
# 工具注册表创建完成
tool_descriptions = {
    # 准备一份工具说明，稍后交给脚本模型
    "add": "将两个整数 a 和 b 相加。",
    # 说明 add 的用途和输入
    "multiply": "将两个整数 a 和 b 相乘。",
    # 说明 multiply 的用途和输入
}
# 工具说明定义完成
messages=[
    # 创建消息历史列表
    SystemMessage(content="使用工具完成计算时间，工具失败时明确说明失败"),
    # 添加系统规则，告诉模型应该怎样完成任务

    HumanMessage(content="请调用工具计算6乘8"),
    # 添加用户问题
]
# 初始历史只有系统规则和用户问题两条消息

max_steps=2
# 最多允许请求模型三次，加法正常完成通常需要两次

class ScripteModel:
    # 定义教学用脚本模型，按预设规则返回消息，不调用真实模型
    async def ainvoke(self,messages):
        # 接收消息历史，返回下一条模型消息
        last_message=messages[-1]
        # 取出消息列表中的最后一条消息
        if isinstance(last_message,ToolMessage):
            # 如果最后一条是工具结果消息，就根据结果生成回答
            result=json.loads(last_message.content)
            # 将工具消息中的 JSON 文本转换成 Python 字典
            if result["ok"]:
                # 如果工具执行成功，就进入这个分支
                return AIMessage(content=f"工具结果为 {result['data']}。")
                # 返回工具结果，不提出新的工具调用，循环会正常结束
            return AIMessage(content=f"工具失败：{result['error']['code']}")
            # 如果工具失败，就返回错误码，不再请求工具
        if "multiply" not in tool_descriptions:
            # 检查工具描述里是否缺少 multiply
            return AIMessage(content="没有看到 multiply 工具的描述")
            # 直接返回一条普通回复，工具调用列表为空

        return AIMessage(
            # 返回一条模型消息
            content="",
            # 暂时不提供普通回答文本
            #tool_calls=[{"name":"multiply","args":{"a":6,"b":8},"id":"multiply-1"},],
            # 提出工具调用请求，创建一个加法请求
            # "name": "add",请求注册表中的 add 工具
            #"args": {"a": 17, "b": 25},指定本次计算的两个参数
            #"id": "add-1",设置本次调用的 ID，供工具结果关联                     #
            tool_calls=[
                # 在同一条模型消息里放入两个工具请求
                {"name": "add", "args": {"a": 17, "b": 25}, "id": "add-1"},
                # 第一个请求计算 17 + 25，结果应为 42
                {"name": "multiply", "args": {"a": 6, "b": 8}, "id": "multiply-1"},
                # 第二个请求计算 6 × 8，结果应为 48
            ],
            # 工具调用列表结束，每个请求都有自己的调用 ID
        )
        # 将构造好的模型消息返回给循环

class RepeatingModel:
    # 定义本次实验用的脚本模型

    async def ainvoke(self, messages):
        # 每次被调用，都提出一个加法请求

        call_id = f"repeat-{len(messages)}"
        # 用当前消息条数生成调用 ID，历史增长后 ID 也会变化

        return AIMessage(
            # 返回一条只有工具请求的模型消息
            content="",
            # 这次没有普通回答文本
            tool_calls=[{"name": "add", "args": {"a": 17, "b": 25}, "id": call_id}],
            # 每轮只请求一次加法
        )


async def run_loop(model,messages,tools,max_steps):
    # 定义异步循环函数，接收模型、消息列表、工具注册表和最大轮数

    # 2. 开始循环，每轮请求模型一次
    for step in range(max_steps):
        # 最多循环 max_steps 轮，每轮请求模型一次
        reply=await model.ainvoke(messages)
        # 将当前消息历史交给模型，等待回复并保存到 reply

        # 3. 收到模型回复，追加到消息历史
        messages.append(reply)
        # 把模型回复追加到消息历史，供后续请求使用

        # 4. 如果没有工具调用，返回回复内容，结束函数
        if not reply.tool_calls:
        # 如果模型回复中的工具调用列表为空，就进入下面的分支
            return reply.content
            # 返回模型的回答内容，并结束整个 run_loop 函数

        # 5. 如果有工具调用，逐个处理请求
        for call in reply.tool_calls:
        # 逐个取出模型提出的工具调用请求，每次用 call 表示当前请求
            name = call["name"]
            # 取出当前请求的工具名称，例如 "add"

            # 6. 检查工具是否注册，校验参数，通过后执行工具
            if name not in tools:
                # 如果请求的工具名不在工具注册表中，进入这个分支
                result ={"ok":False, "error":{"code":"UNKNOWN_TOOL"}}
                # 保存失败结果，错误码表示模型请求了未注册的工具
            else:
                # 工具名在注册表中，进入这个分支
                entry = tools[name]
                # 从注册表中取出这个工具的配置，保存到 entry
                try:
                    # 尝试校验参数，校验失败时交给下面的 except 处理
                    validate =entry["schema"].model_validate(call["args"])
                    # 使用这个工具的参数模型校验请求参数，把通过校验的对象保存到 validated
                except ValidationError:
                    # 捕获 Pydantic 参数校验失败的异常
                    result={"ok":False, "error":{"code":"INVALID_ARGUMENTS"}}
                    # 保存参数错误结果，此时还没有执行工具函数

                else:
                    # 参数校验成功时，进入这个分支
                    arguments =validate.model_dump()
                    # 把校验后的参数对象转成字典，例如 {"a": 17, "b": 25}
                    try:
                        # 尝试执行工具函数
                        value=entry["execute"](**arguments)
                        # 取出实际函数并传入参数，相当于执行 add(a=17, b=25)
                    except ValueError as exc:
                        #捕获工具执行时抛出的 ValueError，并将异常保存到 exc
                        result={"ok":False, "error":{"code":"TOOL_ERROR","type":type(exc).__name__}}
                        #  "ok": False 标记本次执行失败
                        # "error": 保存错误信息
                        # "code": "TOOL_ERROR" 标记错误发生在工具执行阶段
                        # "type": type(exc).__name__ 记录异常类型，例如 "ValueError"

                        # 保存工具执行失败的结果，并记录异常类型
                    else:
                        #工具函数没有抛出异常时，进入这里
                        result={"ok":True,"data":value}
                        # 将执行结果包装成成功结果，例如 {"ok": True, "data": 42}

            # 7. 将成功或失败结果包装成带对应调用 ID 的工具消息，追加到历史
            tool_messages=ToolMessage(
                # 创建一条工具结果消息
                content=json.dumps(result,ensure_ascii=False),
                # 将 result 字典转换成 JSON 文本，并保留中文字符
                tool_call_id=call["id"],
                # 使用原请求的调用 ID，让模型知道结果属于哪次调用
                name=name,
                # 记录本次调用的工具名称 把右边变量 name 的值，传给 ToolMessage 的 name 参数
            )
            # 工具消息创建完成
            messages.append(tool_messages)
            # 将工具结果加入历史，下一轮请求模型时会带上它

            print(tool_messages.tool_call_id,tool_messages.content)
            # 每回填一条工具消息，就立刻打印它的调用 ID 和结果
    # 8. 所有轮数已用完，仍没有取得最终回答，报告达到上限
    raise RuntimeError("达到最大循环次数，尚未取得模型最终回答")
    # 抛出异常，明确表示循环因轮数耗尽而停止
async def main():
    # 定义异步入口，负责创建模型并启动循环
    model = ScripteModel()
    # 创建你刚才定义的脚本模型对象，类名与你的代码保持一致
    #model = RepeatingModel()
    # 让本次运行使用每轮都请求加法的测试模型
    answer =await run_loop(model,messages,tools,max_steps)
    # 将准备好的模型、消息、工具和上限交给循环，等待最终回答
    print(answer)
    # 打印循环返回的最终回答
    for message in messages:
        # 遍历本次运行保存的消息历史
        if isinstance(message,ToolMessage):
            # 只查看应用回填的工具结果
            print(message.tool_call_id,message.content)
            # 打印本次调用的 ID 和执行结果
if __name__ == "__main__":
    # 只有直接运行这个文件或模块时，才执行下面的入口代码
    asyncio.run(main())
    # 启动异步入口，并等待它执行完成