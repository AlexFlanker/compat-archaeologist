# SubQ API 模型实测（2026-11-08）

> 用仓库里的 `SUBQ_API_KEY` 直接打 `https://api.subq.ai/v1`。所有数字都是实际请求得到的，不是文档抄的。
> 本次测试一共消耗约 2000 万 input tokens（新账号送 1 亿）。

## 1. 这把 key 能用的模型

`GET /v1/models` 返回 5 个 id（文档只写了其中 2 个）：

| 模型 id | 能用的端点 | 实测说明 |
|---|---|---|
| `subq-preview` | `/chat/completions`、`/responses` | 文本生成，长上下文主力 |
| `subq-1p2-medium`（显示名 "Subq Preview 1"） | 同上 | 与 `subq-preview` 共享 prompt cache（同一 prompt 在另一个模型上显示 `cached_tokens`），延迟、输出一致，基本是同一后端 |
| `subq-snap-1.1` | 只有 `/systemone`（Decisions） | 概率/判定模型，输出是概率不是文本 |
| `subq-snap-latest` | 同上 | 同一输入返回与 1.1 完全相同的概率，是别名 |
| `subq-snap-preview` | 同上 | 同上，也是别名 |

- Snap 系列打 `/chat/completions` 返回 400 "does not support completions requests"；Preview 系列打 `/systemone` 返回 422 "Unknown model"。
- `reasoning_effort: medium` 被拒，错误信息原文：`The model rejected the request: DeepSeek V4.1 reasoning_effort must be low, high, xhigh, max, or an integer within [1, 100] in chat_template_kwargs`。也就是说 `subq-preview` 聊天端点后面跑的是 DeepSeek V4.1 的 chat template。有效档位：`none`、`low`、`high`、`xhigh`、`max`。
- 模型自己不知道自己的上下文长度（问它会说"不知道，是部署配置"）。

## 2. 上下文上限（实测）

| 模型 | 输入 tokens | 结果 | 耗时 |
|---|---|---|---|
| `subq-snap-1.1` | 359K | 200 | 3.7 s |
| `subq-snap-1.1` | ~400K | 400 "Input exceeds the token limit" | 文档说 384K（393,216），符合 |
| `subq-preview` | 500K | 200 | 6.5 s |
| `subq-preview` | 1.0M | 200 | 12.9 s |
| `subq-preview` | 2.0M | 200 | 25.0 s |
| `subq-preview` | 3.0M | 200 | 35.9 s |
| `subq-preview` | 3.5M（3M 命中缓存） | 200 | 21.1 s |
| `subq-preview` | 3.9M / 4.0M（干净的 150 秒窗口后单发） | 429 "Tokens per minute limit exceeded" | 1.5 s |
| `subq-preview` | 4.5M（28 MB body） | 连接被服务端直接断开 | — |

结论：
- **4M 这个数字用这把 key 验证不了。** 卡住的是每分钟 token 配额（TPM，介于 3.5M 和 3.9M 之间），不是模型上下文（`context_length_exceeded` 一次都没出现过）。要试 4M 得找 SubQ 提额。
- **单次能用的实际上限 ≈ 3.5M tokens**，而且一分钟内只能发这一个请求。
- 预填充速度非常稳定，约 **80K tokens/秒**，1M 用 12 秒、3M 用 36 秒，线性。缓存命中能省 40% 左右。
- 文档/官网都没有 "4M" 字样，只有 "1M-Preview"、"2M 到 12M 规划"、"研究模型 12M"。

## 3. 检索质量（needle-in-haystack）

合成的订单流水账本（每行约 34 tokens，长得都一样），在 3%、13%…93% 十个深度各埋一条 "FLAGGED by auditor X for reason Y; rerouted to Z"，一次问 10 条 + 1 条不存在的（看会不会编）+ 1 条计数题。`temperature=0`。

| 模型 | 上下文 | effort | 10 针 ×3 要素 | 不存在的订单 | 计数（期望 10） | 耗时 |
|---|---|---|---|---|---|---|
| `subq-preview` | 50K | none | 27/30（丢 Q1） | NOT FLAGGED ✓ | 10 ✓ | 2.2 s |
| `subq-preview` | 50K | low | **30/30** | ✓ | ✓ | 2.0 s |
| `subq-1p2-medium` | 50K | none | 27/30（丢 Q1） | ✓ | ✓ | 1.8 s |
| `subq-preview` | 500K | none | 27/30（丢 Q1） | ✓ | ✓ | 6.9 s |
| `subq-preview` | 1M | none | 27/30（丢 Q1） | ✓ | ✓ | 12.6 s |
| `subq-preview` | 1M | low | **30/30** | ✓ | ✓ | 12.5 s |
| `subq-preview` | 2M | none | 27/30（丢 Q1） | ✓ | ✓ | 24.0 s |
| `subq-preview` | 3M | low | **30/30** | ✓ | ✓ | 36.1 s |

- 每个 `none` 档都是"丢 Q1"：不是没找到，而是 `none` 档会把模型的思考过程直接混进 `content`，第一题的答案被吃掉，输出格式不稳定。`low` 只多花 300 到 500 个 reasoning tokens，延迟几乎不变，30/30。**用 `low` 当默认，别用 `none`。**
- 3M tokens 里 10 个深度全部精确命中（人名、原因、城市三要素），计数题全对，不存在的订单没有瞎编。
- Files API：上传 54 KB 的项目 memo 秒级 processed，`/responses` 带 `file_id` 提问 2 秒答完，并且正确拒绝了"5 年 TCO"这个 memo 里没有的假前提，引用原文说只有 12 个月数字。

### Snap 当检索判定器（384K 内）

同一账本 359K tokens，13 个问题一次问，3.7 s，$0.04/M 即一次约 1.4 美分：

| 问题 | 真值 | 概率 |
|---|---|---|
| 5 个确实存在的审计员 | 在 | 0.37（5% 深度）、0.93、0.98、0.99、0.99 |
| 5 个不存在的审计员 | 不在 | 0.04 到 0.06 |
| 有没有包裹改道 Sapporo | 有 | 0.9999 |
| 有没有包裹改道 Palermo | 没有 | 0.03 |
| Teodor Ilves 那单改道到哪（10 选 1） | Tallinn | Tallinn，置信 0.999 |

除了最靠前的那一针偏弱（0.37），其他分得很开。适合做"这个文档块里有没有答案"的粗筛/重排。

## 4. 结论：能不能拿来做 RAG

**能，但是定位要对。它适合当"把整个语料塞进去直接问"的长上下文检索器，不适合当传统 RAG 的生成端。**

适合：
- 语料总量 ≤ 3M tokens（约 1.2 万页英文）时，可以**跳过切块、向量库、召回**，整本扔进去问。本仓库全部 docs + evidence + out 加起来远不到这个数。
- 批量问答：一次 prompt 里放几十个问题，预填充按 1M/12s 线性，很划算。
- Snap 做轻量重排/相关性判定：384K、$0.04/M、3.7 s，比再调一次大模型便宜得多。

不适合 / 要注意：
- **每分钟只能发一个 3M 级别的请求**（TPM 限制），不能并发、不能当在线服务用，除非提额。
- `subq-preview` 没有公开价格，账单看不到单价，上生产前要问清楚。
- 它是 DeepSeek V4.1 的 chat template（错误信息自曝），"SubQ 自研长上下文模型"这个说法至少在聊天端点上要打个问号；Snap 判定模型倒是自己的。
- 延迟是秒到几十秒级，不适合交互式对话，适合离线/批处理。
- 文档明说 Chat Completions 和 Decisions 的输入输出 60 天内删除，Responses/Files 持久直到你删。敏感语料要么用 chat 端点，要么用完删文件。

建议在本项目里的用法：把 evidence pack + 所有 ledger/memo 一次性塞给 `subq-preview`（`reasoning_effort: low`），让它直接回答"证据里有没有 X"，再用 Snap 给每条 finding 打概率。这比自己搭一套 Atlas Vector Search 召回链路省事得多，而且本项目语料规模完全在 3M 以内。
