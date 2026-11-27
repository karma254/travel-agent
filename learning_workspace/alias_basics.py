# 别名、浅复制与深复制实验：在 IDEA 中直接运行本文件。
import copy


state = {
    "route": {
            "mode": "driving"
        }
}

alias = state                 # 别名：与 state 指向同一个外层字典。
shallow = state.copy()         # 浅复制：外层字典独立，内部 route 字典共享。
deep = copy.deepcopy(state)   # 深复制：本例的外层、内部字典都独立。

# 实验 1：修改共享的内部字典。先直接运行，观察四行输出。
#state["route"]["mode"] = "walking"

# 实验 2：替换 state 中的 route。
# 先注释掉上面的修改语句，再取消下面一行的注释，重新运行整个文件。
# 两条修改语句每次只启用一条，才能比较两种操作的区别。
state["route"] = {"mode": "walking"}

print("state：  ", state)
print("alias：  ", alias)
print("shallow：", shallow)
print("deep：   ", deep)
