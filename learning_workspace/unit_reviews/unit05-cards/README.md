# 单元 5：八张图片复习卡

整理日期：2026-12-03。每张 PNG 为 1440×1920；参照已有复习卡采用浅色背景、分区文字和重点提示。内容来源于[第五单元复习文档](../unit05-review.md)，优先突出本次实际易错点。

| 图片 | 主题 |
|---|---|
| [01 · 框架接手了哪一段](01-framework-loop.png) | 创建、运行、模型与程序职责 |
| [02 · 消息、调用 ID 与结果](02-messages-results.png) | 消息顺序、ID 关联、结果包装 |
| [03 · 为何上限3仍然报错](03-recursion-limit.png) | 当前版本实测与结束检查 |
| [04 · 预算与异常](04-budget-errors.png) | Gateway 拦截、traces、应用兜底 |
| [05 · 天气与MCP测试](05-weather-mcp-tests.png) | 数据依赖、验证边界、临时目录排错 |
| [06 · 模型配置](06-model-config.png) | 服务与模型、温度、超时、重试、token |
| [07 · 八轮文本与状态](07-history-state.png) | 17条消息、工具证据、候选与选择 |
| [08 · 业务规则与基线](08-business-baseline.png) | 业务校验、框架价值、公平比较 |

[下载八张卡片及总览 ZIP](unit05-cards.zip)。文字问答版另见[20张问答卡](../unit05-cards.md)。

![八张复习卡总览](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/unit05-cards/00-overview.png)

## 维护

修改 `cards.json` 后，在项目根目录运行：

```powershell
.\learning_workspace\unit_reviews\unit05-cards\render.ps1
```

脚本复用既有图片卡的绘图函数，检查文字边界并生成PNG、总览及ZIP。图步数边界仅代表本次安装版本与课程图，不是所有图的通用公式。
