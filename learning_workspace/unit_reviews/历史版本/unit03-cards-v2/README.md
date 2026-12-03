# 单元 3 个人易错点速查卡

更新日期 2026-11-28。新版共 11 张图片，按对话里出现的具体疑问编排。每张卡用当时的代码、执行过程和改法对照。示例有的省略了与当前问题无关的字段，有的将长表达式展开为普通循环。原始练习文件可与完整复习笔记一同打开核对。

快速复查时，只打开对应问题的一张。代码记不清时，从这次传入的值开始跟，不要求一口气背完。测试通过记录来自 2026-11-26，本次更新复核了源码和图片内容。

[完整学习笔记](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/unit03-review.md) · [下载全部 PNG](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/unit03-review-cards.zip)

| 卡片 | 当时的疑问 | 复查内容 |
| --- | --- | --- |
| 01 | [我取到的是字典，还是一个值？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/01-dictionary.png) | 字典与列表逐层取值，修正 candidates 的层级与形状 |
| 02 | [ok() 怎样把结果交回 main？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/02-ok-return.png) | ok() 包装前后、两次 return、成功失败判断 |
| 03 | [**self.meta() 到底怎么执行？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/03-meta.png) | meta() 的定义与调用，三个位置的双星号 |
| 04 | [Amap(cfg, transport) 为什么这样写？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/04-objects.png) | 类、对象、初始化参数与 self，两个 Amap 的出处 |
| 05 | [这些短写法，我该怎样展开读？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/05-syntax.png) | strip、get 默认值、切片、列表推导式与 append |
| 06 | [count 不是已经等于 2 了吗？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/06-count.png) | 函数定义与真正执行、计数器时间线、demo 与 live |
| 07 | [200 为什么失败？重试由谁决定？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/07-http.png) | HTTP 与业务状态，503 重试及 False / 2 的成因 |
| 08 | [为什么最后一轮还打印 0.0？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/08-duration.png) | 先赋值再建字典，缩进导致旧值，None 与零 |
| 09 | [哪些键在内层？为什么打印没引号？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/09-weather.png) | 内外层字段、KeyError、打印字符串与三个时间 |
| 10 | [把地点、天气和 HTTP 的路串起来](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/10-flow.png) | 从地点到天气的完整路径、候选确认与 POI 范围 |
| 11 | [maps.py 和测试，各自做了什么？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/11-maps-tests.png) | MCP 成功与失败入口、pytest.raises、缓存与断言 |

## 图片全文

### 01 我取到的是字典，还是一个值？

![我取到的是字典，还是一个值？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/01-dictionary.png)

### 02 ok() 怎样把结果交回 main？

![ok() 怎样把结果交回 main？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/02-ok-return.png)

### 03 **self.meta() 到底怎么执行？

![**self.meta() 到底怎么执行？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/03-meta.png)

### 04 Amap(cfg, transport) 为什么这样写？

![Amap(cfg, transport) 为什么这样写？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/04-objects.png)

### 05 这些短写法，我该怎样展开读？

![这些短写法，我该怎样展开读？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/05-syntax.png)

### 06 count 不是已经等于 2 了吗？

![count 不是已经等于 2 了吗？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/06-count.png)

### 07 200 为什么失败？重试由谁决定？

![200 为什么失败？重试由谁决定？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/07-http.png)

### 08 为什么最后一轮还打印 0.0？

![为什么最后一轮还打印 0.0？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/08-duration.png)

### 09 哪些键在内层？为什么打印没引号？

![哪些键在内层？为什么打印没引号？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/09-weather.png)

### 10 把地点、天气和 HTTP 的路串起来

![把地点、天气和 HTTP 的路串起来](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/10-flow.png)

### 11 maps.py 和测试，各自做了什么？

![maps.py 和测试，各自做了什么？](C:/Users/C/IdeaProjects/travel-agent/learning_workspace/unit_reviews/历史版本/unit03-cards-v2/11-maps-tests.png)

## 继续维护

cards.json 保存卡片文字，render.ps1 按这些内容生成 PNG。项目 PowerShell 中可运行下列命令重新生成。

```powershell
& .\learning_workspace\unit_reviews\unit03-cards-v2\render.ps1 `
    -ContentPath .\learning_workspace\unit_reviews\unit03-cards-v2\cards.json `
    -OutputDirectory .\learning_workspace\unit_reviews\unit03-cards-v2
```
