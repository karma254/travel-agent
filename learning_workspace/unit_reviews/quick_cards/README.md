# 单元 0—1：六张核心速查图

整理日期：2026-11-26。  
来源：[个人复习笔记](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/unit00-01-review.md)。  
每张 PNG 为 1440 × 1920，可直接打开、放大或保存到手机。

## 从这里选择主题

| 图片 | 快速回顾什么 |
|---|---|
| [01 · Python 环境与运行位置](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/01-python-environment.png) | 解释器、.venv、PowerShell、Python 交互窗口、IDEA 的区别 |
| [02 · Agent 工程地图](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/02-agent-map.png) | 模型、工具、工作流、MCP、FastAPI，以及 HTTP / STDIO 两层连接 |
| [03 · 函数数据流](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/03-data-flow.png) | Request → request → describe → return → result → print |
| [04 · 条件、循环与 JSON](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/04-loop-and-json.png) | days 校验、range 终点、标签列表、返回字段、JSON 字符串 |
| [05 · 报错与异常处理](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/05-errors-and-exceptions.png) | 本轮常见报错、try/except 范围、缩进与 .get() |
| [06 · 两种复制实验](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/06-copy-experiments.png) | 内外层字典、引用关系、修改内部内容和替换外层引用的结果 |

针对本轮最容易混淆的地方，优先回顾 **03、05、06**。环境卡中的版本是笔记于 2026-11-19 记录的快照，实际运行路径仍用 `sys.executable` 确认。

## 总览与打包

- [六张图片总览](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/00-overview.png)
- [PNG 图片合集 ZIP](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/unit00-01-quick-cards.zip)

![六张速查图总览](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/quick_cards/00-overview.png)

## 后续更新

同目录保存了 `render_cards.ps1` 排版脚本，使用 Windows 自带的绘图能力和字体生成 PNG。修改文案后可在项目根目录的 PowerShell 运行：

```powershell
.\learning_workspace\unit_reviews\quick_cards\render_cards.ps1
```

脚本会重新生成六张 PNG 和总览图；ZIP 是本次导出的图片快照，后续修改图片后需重新打包。代码段是知识片段，配合原笔记中的完整程序理解。
