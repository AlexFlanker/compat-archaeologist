# Lanes（第 2 名）代码考古报告

仓库：`SomeoneElseSt/aie-hack`，分支 `master`，HEAD = `f7f4896`。全部结论来自 `git` 只读命令与源码阅读，未执行仓库内任何代码。时间均为太平洋时间（PT，UTC-8）。

## 一句话定位

Lanes 是一个 **Pi 编码代理（`earendil-works/pi`）的 TypeScript 扩展**（`extensions/lane-router/`，14 个文件、约 1.1k 行）：每个用户回合先用 SubQ Decisions API（`subq-snap-1.1`）分成 `one_shot / straightforward / complex` 三类，再通过 Pi 的“虚拟模型”路由到 Meta 的三个不同价位模型；**便宜车道只看到自己的回合 + 一个共享 scratchpad 的增量，昂贵车道保留完整对话**，以此让每个模型的 prompt 前缀保持 append-only、provider 缓存不失效。后期又加了一条“本地车道”：从作者本人的 Claude Code / Codex / OpenCode 历史里挖 git 类请求，用 Muse Wonder 做教师、沙箱执行验证后 LoRA 微调 Qwen2.5-Coder-1.5B，在 Pi 的 `input` 钩子里直接拦截并本地执行。

## 仓库概况

| 项 | 数值 | 证据 |
|---|---|---|
| 提交数 | 16（无 merge、无 PR、单分支 `master`） | `git log --all` |
| 作者 | Stiven 15 次（11-07 10:21–19:35），Shehryar Hassan 1 次（11-10 05:02，仅加 README 配图） | `f7f4896` |
| author/committer 时间 | 16 个提交全部相同，无 rebase/amend 痕迹 | `%ad` vs `%cd` |
| HEAD 文件数 | 5812 | `git ls-tree -r HEAD` |
| 语言 | TypeScript（扩展 + 视图脚本）、Python（评测 / 蒸馏 / gate 实验）、少量 C++（`ioi/`） | — |

HEAD 体积拆分（按 blob 字节）：

| 目录 | 文件数 | 字节 | 性质 |
|---|---|---|---|
| `extensions/lane-router/` | 14 | 50 KB | **核心自写代码** |
| `evals/` | 18 | 99 KB | 自写评测脚本 + 结果 JSON |
| `distill/`（不含模型） | 8 | 27 KB | 自写蒸馏管线 |
| `distill/models/v1/` | 2 | 21.1 MB | 训练产物（LoRA `adapters.safetensors`，`19a6762`） |
| `docs/` | 10 | 389 KB | 代理写的调研笔记 + 1 份 Codex 运行日志 + 配图 |
| `vendors/subq/` | 17 | 442 KB | SubQ 官方文档快照（vendored） |
| `gate/cache*` | 5692 | 28.9 MB | 另一个实验的 API/PR diff 缓存 |
| `gate/data/` | 3 | 39.2 MB | HuggingFace 数据集 `dcloud347/CRJudgeBenchmark` 的拷贝 |
| `gate/` 其余 | 33 | 5.5 MB | gate 实验脚本、结果、日志 |

`vendors/pi`（`085c84e`）与 `vendors/opencode`（`f460cce`）是 **git submodule 指针**（`.gitmodules:1-6`），克隆中为空目录；OpenCode 子模块在代码里没有被任何自写文件引用（推断：只作参考阅读）。

**编码代理痕迹：**
- `Co-Authored-By: Claude Opus 5.5` 出现在 7 个提交：`1a5ed1e 2da7549 8625d4e 8fc74ce 08f2edf 19a6762 f7f4896`；其中 5 个带同一个 `Claude-Session: session_01GDkvsmNWweNERWkcBwodMu`（`2da7549`–`19a6762`），即 14:37–15:40 的主线由同一个 Claude Code 会话完成。
- OpenAI Codex CLI v0.166.0（`model: gpt-6.1-sol`）：`docs/codex-run.log:1-12` 是 `5c47e73` 那次工作的完整转录；`gate/codex.log:1-12`、`gate/codex_kpass.log:1-12` 是并行的 gate 实验。即 **Claude Code 主写 + Codex 并行分包**。
- 无 `claude/`、`codex/` 前缀分支。

## 架构与数据流

### Pi 是什么、路由器怎么挂上去

Pi 是一个开源终端编码代理（`.gitmodules:3`：`https://github.com/earendil-works/pi.git`）。作者让代理先把 Pi 内部读了一遍并写成 4 份笔记（`docs/pi/*.md`，共 1726 行，`1a5ed1e`）。关键结论记录在 `docs/pi/model-router-analysis.md:11-13,39`：Pi 自身“零路由”，但提供一等公民的扩展 API **virtual model**——一个目录项，其 `route()` 回调为每一次 LLM 请求挑选物理模型。Lanes 没有改 Pi 内核，全部通过扩展钩子实现，`run.sh:9` 用 `pi-test.sh --no-extensions -e extensions/lane-router/index.ts` 从源码加载。

用到的 Pi 扩展点（`extensions/lane-router/index.ts`）：

| 钩子 / API | 行 | 作用 |
|---|---|---|
| `pi.registerVirtualModel` ×3 | 109-122 | 注册 `lanes/auto`、`lanes/auto-verbose`、`lanes/naive`，共用同一个 `route` |
| `pi.on("input")` | `local-lane.ts:136` | 本地 git 车道：在任何云模型之前拦截消息 |
| `pi.on("before_agent_start")` | 142-160 | 后台发起 SubQ 分类（不 await）；往 system prompt 注入固定的 `lane_scratchpad` 段 |
| `route()` → `resolveLane()` | 78-107 | await 分类结果与上一回合的 bookkeeping，返回物理模型 + thinking level |
| `pi.on("context")` | 163-167 | 每次 LLM 请求前把消息列表改写成“该车道视角” |
| `pi.on("agent_end")` | 192-211 | 统计用量；后台跑 scratchpad 记账 |
| `pi.appendEntry` | 98, 171, 182 | 把分类 / 用量 / scratchpad 增量写成会话自定义条目（随会话持久化） |
| `pi.registerEntryRenderer` / `ctx.ui.setFooter` | `verbose.ts:46`、`quiet-footer.ts:34` | verbose 模式逐回合标注；quiet 模式连页脚的“→ 路由模型”都隐藏 |

### 数据流

```
用户消息
  │
  ├─[input 钩子] local-lane.ts ── SubQ choice(git intent) ≥0.8 且已有 adopted 模型？
  │        是 → 本地 Qwen1.5B+LoRA 出命令 → prepareLocalCommands 校验 → bash 执行 → {action:"handled"}（无云调用）
  │        否/失败 → continue（失败写 distill/data/failures.jsonl）
  │
  ├─[before_agent_start] classifyTurn() 起飞（Promise，不阻塞 UI）
  │        state = {new_message, scratchpad, conversation(≤350K token)}
  │
  ├─[route()] await 分类 + await 上一回合 bookkeeping
  │        lane = ok ? choice : "complex"   → mappings.json[lane] → 物理模型
  │
  ├─[context 钩子] buildLaneView(messages, branch, lane)
  │        complex        → 全量对话
  │        straightforward→ 仅本车道回合，每个 user 消息前拼 <scratchpad_updates>
  │        one_shot       → 仅当前回合
  │
  ├─ 物理模型执行（一个回合内所有 tool round 都复用 pendingTurn.lane）
  │
  └─[agent_end] 后台：SubQ noul 门(≥0.35) → 最便宜模型写 {add,remove} → 改 .lanes/scratchpad.md
               → appendEntry("lane-router.scratchpad-delta") + .lanes/log.jsonl
```

### 车道定义（`extensions/lane-router/mappings.json`）

| 集合 | one_shot | straightforward | complex | 引入 |
|---|---|---|---|---|
| `meta`（默认） | `meta/muse-spark-1.3-contributor` | `meta/muse-spark-1.3` | `meta/muse-wonder-1.0` | `1a5ed1e` |
| `google` | `gemini-flash-lite-latest` | `gemini-flash-latest` | `gemini-pro-latest` | `1a5ed1e` |
| `meta-effort` | wonder + thinking `low` | wonder + `medium` | wonder + `high` | `8625d4e` |
| `google-effort` | pro + `low` | pro + `medium` | pro + `high` | `8625d4e` |

每个集合还有 `direct: "straightforward"`（`mappings.json:17`），用于循环外请求（压缩摘要）。用环境变量 `LANES_MAPPING` 选集合（`mappings.ts:25-30`）。`docs/PROJECT.md:22-24` 记录的 Meta 价格（$/M 输入·输出·缓存读）：contributor 0.10·0.20·0.002，spark 1.25·4.25·0.15，wonder 4.00·20.00·0.20——三档之间输入价相差 40 倍，这是整个方案成立的前提。

### SubQ 分类器（`classifier.ts`）

- 端点：`POST https://api.subq.ai/v1/systemone`，`model: "subq-snap-1.1"`，body 为 `{model, state, questions}`（`classifier.ts:50-57`，`constants.ts:1-3`）。
- 车道问题是 `type: "choice"`，三条 criteria 就是三个标签（`classifier.ts:17-35`）；指令里明确“Substantial work is always complex, even as the first message”。返回 `choice / confidence / probabilities`（`classifier.ts:77-87`）。
- 输入不是只看新消息：`state` 含**整段对话**（工具调用渲染成 `[tool call name args]`）+ scratchpad，从最旧处裁剪到 350K token（`transcript.ts:30-43`，`constants.ts:5-9`，注释写明 Snap 上下文 393,216 token）。
- 延迟处理：分类在 `before_agent_start` 里只创建 Promise（`index.ts:154-156`），用户消息立即渲染；真正等待发生在 `route()`（`index.ts:82`）。超时 30 s（`constants.ts:3`，`AbortSignal.timeout`）。
- 降级：没有 key、网络错误、HTTP 非 2xx、返回值不是合法 lane，一律走 `FALLBACK_LANE = "complex"`（`constants.ts:24-25`，`index.ts:83`）——即“分不出来就用最贵最全的”。
- 没有置信度阈值：车道分类直接取 `choice`，`confidence` 只记日志。

## 实现时间线

| PT 时间 | commit | 作者 | 新增 / 调整 | 规模 |
|---|---|---|---|---|
| **阶段 0：占位** | | | | |
| 10:21 | `b208e4a` | Stiven | `initial commit`：只有一个 **0 字节的 `README.md`**（`git cat-file -s` = 0）。早于 10:45 开赛 24 分钟，但无任何内容 | 1 文件 / 0 行 |
| 12:50 | `455b3ff` | Stiven | `mur init` 生成 `AGENTS.md`、`CLAUDE.md`（两者内容完全相同，各 7 行 Murmur 说明） | +14 |
| **阶段 1：路由器一次性落库** | | | | |
| 13:23 | `1a5ed1e` | Stiven + Claude | `extensions/lane-router/` 12 个文件、`run.sh`、`scripts/lanes-view.ts`、`docs/`、`vendors/` | 41 文件 / +15142 |
| **阶段 2：基准 + 第一次结构性修正** | | | | |
| 14:37 | `2da7549` | Stiven + Claude | `evals/demo/`（12 回合 Splitwise-lite 重放 + 评分器 + 结果）、`evals/local_runner.py`、`analyze.py`、`harbor_lanes/`；`lanes/naive` 基线；**complex 车道改为保留全量对话** | 16 文件 / +1527 −10 |
| 15:03 | `8625d4e` | 同上 | Google 模型集结果；thinking-effort 路由（`mappings.ts` 加 `thinking` 字段）；EvoCode-Bench 汇总；评委模型可配置 | 8 文件 / +2725 −595（其中 `turns.json` 重写占 ~2.4k） |
| 15:05 | `8fc74ce` | 同上 | effort 运行的 rubric 分数 JSON | +212 −10 |
| 15:14 | `08f2edf` | 同上 | `docs/lane-architecture.html`（273 行结果页）；`PROJECT.md` 勾掉 benchmark、写下“下一步：本地小模型” | +279 −1 |
| **阶段 3：本地蒸馏（26 分钟）** | | | | |
| 15:40 | `19a6762` | 同上 | `distill/`（mine / scenarios / gen_data / evaluate / roster / LoRA 适配器 21 MB）；`local-lane.ts`（134 行） | 13 文件 / +853 |
| 16:35 | `5c47e73` | Stiven（Codex 实际编写，见下） | `local-lane.ts` 加跳过原因日志、SubQ 重试、收紧意图判定；`prompts-git.json`、`costsplit.py`、Wonder+local 结果 | 8 文件 / +254 −21 |
| **阶段 4：提交收尾（踩线）** | | | | |
| 16:45:41 | `990ffdc` | Stiven | `README.md` 第一次有内容：标题 + 演示文稿链接 | +3 |
| **截止后** | | | | |
| 16:59 | `8b0d692` | Stiven | README 链接文字改名 | +1 −1 |
| 17:01 | `b761081` | Stiven | README 加 Google Drive 视频链接 | +3 |
| 17:45 | `bab2ab1` | Stiven | 提交信息写“update readme and add project presentation”，实际是 `gate/` 整个副实验 + 日志 + `ioi/race` + `local-commands.ts`；**README 未被改动** | 5737 文件 / +334814 −6 |
| 18:06 | `ef1a221` | Stiven | 提交信息写“add google drive video link…”，实际只加了 `ioi/postoffice/` 3 个文件 | +210 |
| 19:35 | `801fd44` | Stiven | `.gitignore` 加 `*.log` | +1 |
| 11-10 05:02 | `f7f4896` | Shehryar Hassan + Claude | README 加 `docs/lanes-diagram.png`（98,896 字节） | +4 |

**对 `1a5ed1e`（+15142）的拆解**（`git show --numstat`）：

| 类别 | 行数 | 说明 |
|---|---|---|
| vendored | 12,206 | `vendors/subq/` 17 个文件 = SubQ 官方文档快照（`llms-full.txt` 一个就 6089 行）+ 2 个 submodule gitlink |
| 文档 | 1,948 | `docs/PROJECT.md`、`evals-research.md`、`docs/pi/*.md`（代理撰写的调研） |
| **源码** | **980** | 扩展 854 + `scripts/lanes-view.ts` 117 + `run.sh` 9 |
| 配置 | 8 | `.gitignore`、`.gitmodules` |

所以这个“1.5 万行提交”里真正的手写/代理写代码不到 1000 行。它在开赛 2 小时 38 分后才第一次入库，且已是迭代过的形态：`docs/PROJECT.md:68-70` 的状态栏描述的是“由工作模型调用专用 `scratchpad` 工具写事实”，而同一提交里的代码已经没有任何 `registerTool`，改成了 SubQ 门控 + 最便宜模型自动记账（`bookkeeping.ts`）。**至少有一轮设计更替发生在首次提交之前，未留下 git 历史**；`docs/pi/model-router-analysis.md:5` 自述“Line numbers verified … on 2026-11-07”，说明调研文档是当天写的。没有证据表明代码是赛前预制的。

**对 `bab2ab1`（5737 文件）的拆解**：不是演示文稿构建产物，也不是 `node_modules`。

| 内容 | 文件数 | 行数 |
|---|---|---|
| `gate/cache`、`cache_more`、`cache_kpass`、`cache_crj_isolated`：GitHub PR diff / 文件全文 + SubQ 原始响应缓存 | 5692 | 319,767 |
| 15 个 `.log` / `.err`（Codex 转录、cloudflared 隧道日志、跑分日志） | 15 | 10,881 |
| `gate/*.py` 7 个脚本 | 7 | 1,254 |
| gate 结果 md/json + `gate/site/index.html` | 13 | 2,089 |
| `gate/data/`（CRJudgeBench 的 test/validation，39 MB） | 3 | 486 |
| `ioi/race/`（IOI 2011 Race 的重心分治解 + 对拍） | 3 | 262 |
| Lanes 本体：`local-commands.ts` 新增 32 行、`local-lane.ts` +12 −5、`run.sh` 加 `--no-extensions`、`docs/codex-task-local-lane.md` | 4 | 75 |

`gate/` 是一个**独立的副实验“SubQ Merge Gate”**（`gate/site/index.html:6`）：用 SubQ `noul` 问题判断 AI 代码评审评论是否是真缺陷，在 Martian Code Review Bench、CRJudgeBench、ReviewBench 上重算 P/R/F1（`gate/subq_gate.py:1-33`，`gate/RESULTS_more.md:1-12`）。`gate/tunnel.log` 首行时间 23:47Z = 15:47 PT，说明它与 Lanes 主线并行进行，由另一个 Claude Code 会话 + Codex 完成（`gate/codex.log:12-20`）。它与 Lanes 的路由代码没有任何 import 关系。`ioi/` 两个目录的用途仓库内没有说明，无法确定。

### 结构性调整

1. **scratchpad 写入方式更替（首次提交前）**：工作模型调用 `scratchpad` 工具 → SubQ `noul` 门 + 最便宜模型离线写。只剩 `docs/PROJECT.md:67-70` 的过期描述作证。
2. **complex 车道从“隔离”改为“全量”（`2da7549`）**：`lane-view.ts` 只加了 4 行（`if (lane === "complex") return messages;`，现 `lane-view.ts:80-82`），但这是全项目影响最大的一次改动：大回合开销从约 +60% 降到 +13%（`evals/demo/RESULTS.md:41-42`）。同时把 system prompt 里“先去核对文件/git”的指令改成“更新是可靠的，不要为了复核而重读文件”（`scratchpad.ts:12-21`）。
3. **新增 `lanes/naive` 虚拟模型作对照（`2da7549`）**：同样的 SubQ 路由，但跳过 `context` 改写和 scratchpad（`index.ts:55-57,159,165,208`）。把基线做成同一扩展里的一个开关，保证对照组跑的是同一份 Pi。
4. **路由维度扩展（`8625d4e`）**：`route()` 返回值多带 `thinkingLevel: mapping.lanes[lane].thinking ?? request.thinkingLevel`（`index.ts:106`），一行代码把“换模型”实验变成“同模型换 effort”实验；结论是负面的并如实写入结果。
5. **训练框架更替**：`docs/PROJECT.md:81-82`（`08f2edf`，15:14）计划用 Tinker 训练；26 分钟后的 `19a6762` 实际用的是本机 MLX（`distill/README.md:39-40`）。
6. **本地车道加固两轮**：`5c47e73`（观测性 + 重试 + 意图收紧）→ `bab2ab1`（`local-commands.ts` 结构化校验 + push 目标绑定）。
7. 全历史 **无文件删除、无重命名**（`git log --diff-filter=DR -M` 为空）。

### 功能模块上线顺序

SubQ 分类器 + 虚拟模型路由 + 车道视图 + scratchpad 记账 + verbose/quiet 显示 + 实时日志视图（13:23）→ 12 回合演示基准 + 评分器 + naive 基线 + EvoCode 本地 runner + Harbor 适配器（14:37）→ Google 集 + effort 路由（15:03）→ 结果页（15:14）→ 蒸馏管线 + 本地车道（15:40）→ 本地车道可靠性 + git 版 prompts（16:35）→ README 链接（16:45）→ 截止后：命令计划校验、gate 副实验入库。

## 工程亮点

### 1. 缓存保留的真实机制：不是“保住缓存”，而是“让每个模型看到的前缀永远 append-only”

仓库里没有任何显式的 `cache_control`、缓存 key 或 provider 缓存 API 调用。机制完全靠**重写每个车道看到的消息序列**，依赖 provider 的自动前缀缓存（引入于 `1a5ed1e`，修正于 `2da7549`）。四个保证：

- **system prompt 恒定**：注入的 `SCRATCHPAD_INSTRUCTIONS` 是常量字符串，注释直说“Identical for every lane and every turn, so it never invalidates a lane's prompt cache”（`scratchpad.ts:10-21`）。变化的内容（scratchpad 增量）绝不进 system prompt。
- **增量挂在 user 消息上，且可确定性重建**：`unseenDeltas()` 取“该车道上一次出场之后、本回合之前”其他车道产生的全部增量（`lane-view.ts:39-49`），`prependText()` 把它拼到那一回合的 user 消息最前面（`lane-view.ts:60-64`）。增量来自持久化的会话条目 `lane-router.scratchpad-delta`（按 `turnId` 索引，`lane-view.ts:23-33`），所以每次请求重建历史回合时字节完全一致。
- **时序闭合**：下一回合的 `route()` 会 `await pendingBookkeeping`（`index.ts:74-75,82`），保证上一回合的增量已落盘再决定视图；`docs/pi/message-routing.md:75-76` 记录了 Pi 的顺序是先 `prepareRequest`（路由）后 `transformContext`（`context` 事件），所以 `context` 钩子里 `pendingTurn.lane` 已经有值。
- **回合内不换模型**：`resolveLane()` 把结果缓存在 `pendingTurn.lane`（`index.ts:80,84`），同一用户回合的所有 tool round 都走同一模型。

```ts
// lane-view.ts:80-88
if (lane === "complex") return messages;           // 全量：便宜回合被“追加”到它线程的尾部
if (lane === "one_shot") {                         // 只看当前回合
  const lastTurn = turns.at(-1);
  const start = messages.findIndex((m) => m.role === "user" && messageTimestamp(m) === lastTurn?.userTimestamp);
  return start === -1 ? messages : messages.slice(start);
}
```

回合与消息靠 **user 消息的 timestamp** 对齐（`index.ts:59-61,88`，`lane-view.ts:78,93-95`）。committed 数据可以印证效果：`lanes2` 第 4 回合（one_shot）`input=43, cacheRead=3825`，第 8 回合（complex）`input=19427, cacheRead=510704`（`evals/demo/results/turns.json`）；`docs/PROJECT.md:72-73` 记有“回到 complex 车道时命中约 33K 缓存 token”。

### 2. 非阻塞分类 + 失败安全

分类请求在 `before_agent_start` 起飞但不 await（`index.ts:141-157`），等待被推迟到必须知道模型的那一刻（`route()`）。失败一律落到 `complex`。scratchpad 门也是 fail-open：`const gateSaysUpdate = !gate.ok || gate.probability >= GATE_THRESHOLD;`，阈值 0.35 并注释“漏更新比多一次便宜调用更糟”（`bookkeeping.ts:7-8,93`）。`session_shutdown` 里 await 记账，防止 `-p` 打印模式退出时丢增量（`index.ts:186-189`）。全部来自 `1a5ed1e`。

### 3. scratchpad = “SubQ 判是否需要写” + “最便宜模型写 diff” + “代码做集合运算”

三层分工（`bookkeeping.ts`，`1a5ed1e`）：`summarizeTurn()` 把一回合压成 `{request, actions[], final_reply}`（工具调用截到 200 字符，回复截到 3000，`bookkeeping.ts:9-10,42-54`）；SubQ `noul` 问题“这回合改了项目状态吗”（`classifier.ts:37-44`）；只有过门才调用 `one_shot` 车道的模型（`index.ts:199`），要求只输出 `{"add":[],"remove":[]}`、每条事实 ≤15 词（`bookkeeping.ts:26-33`）；`applyUpdate()` 做去重和逐行删除并返回**实际发生的变化**作为增量（`scratchpad.ts:47-55`）。好处是工作模型完全不用记得维护 scratchpad，也不会因为调工具而污染自己的线程。

### 4. 基线与实验组是同一个扩展的不同虚拟模型

`lanes/auto`、`lanes/naive`、直接选 `meta/muse-wonder-1.0` 三种配置都用同一份 `run.sh` 启动（`evals/demo/run_demo.py:39-51`），扩展在所选模型不是 `lanes/*` 时自动休眠（`index.ts:143,165`）。`evals/harbor_lanes/lane_pi.py:7-8` 也写明这一点。加上 `PI_CODING_AGENT_DIR` 隔离用户级扩展（`run_demo.py:43-44`），这是一个很干净的 A/B 设计，`2da7549` 引入。

### 5. “执行验证的蒸馏”：标签由沙箱里的 git 状态决定，而不是由教师决定

`distill/scenarios.py`（`19a6762`）为每个意图用种子随机搭一个带 bare remote 的临时仓库（`build()`，`scenarios.py:45-78`），给模型的上下文只有 `git status --short --branch` 和 `git log --oneline -3`（`scenarios.py:81-84`），然后 `run_commands()` 真的执行、`check()` 检查结果状态（`scenarios.py:99-137`）：

```python
# scenarios.py:131-136
if scenario.intent == "undo_last_commit":
    parent = git(repo, "rev-parse", f"{scenario.head_before}~1")
    if head != parent:
        return False, "last commit not undone"
    present = all((repo / name).exists() for name in scenario.changed_files)
    return (present, "" if present else "changes lost")
```

`gen_data.py:51-65` 只保留通过检查的教师样本（160 个任务留下 128 个，`distill/results/summary.json:53`）。这解释了“学生 100% 超过教师 65%”：教师在 undo 上只有 10%（常用 `git revert`，`distill/README.md:27-28`），而学生只见过通过检查的 `reset --soft` 式答案。准入规则是三重的：≥0.6 下限、与教师差距 ≤5 分、不低于当前在役模型（`evaluate.py:23-24,75-79`）；`roster.json:57-69` 里确有一条 `v2-candidate` 87.5% 被 `rolled_back` 的记录。

### 6. 本地车道的“可靠”是靠四层护栏堆出来的（`5c47e73` + `bab2ab1`）

问题来源写在 `docs/codex-task-local-lane.md:7-12`：基准里若干 git 回合静默跳过本地模型而上了云，处理函数 `return continue` 却不记原因。修复内容：

- **可观测**：每个早退路径都写 `{"type":"local_skip","reason":…}`，共 9 种原因（`not_router_or_forced / no_roster / streaming / too_long / subq_error / not_git / low_confidence / detached_head / local_failure`，`local-lane.ts:138-169`）。
- **重试**：SubQ 意图调用超时 30 s → 60 s，最多 2 次（`local-lane.ts:16-17,80-86`）；响应做严格类型校验（`local-lane.ts:67-71`）。
- **收紧意图**：问题文本直接写入反例“rename settle-up to settle, then commit and push = not_git_mechanics”（`local-lane.ts:62`），置信度门槛 0.8（`local-lane.ts:14,154`），超过 25 词不考虑（`local-lane.ts:13,147`）。
- **命令计划校验（`bab2ab1`）**：`prepareLocalCommands()` 在执行前检查“要求 commit 却没有 commit / 要求 push 却没有 / push 在 commit 之前 / 多出没要求的 push”，并把模型写的 `git push origin <任意>` 用正则白名单后**改写为 `origin 'HEAD:refs/heads/<当前分支>'`**（`local-commands.ts:3-32`）；另有 `FORBIDDEN` 子串黑名单（`local-lane.ts:19,117`）与 detached HEAD 检查（`local-lane.ts:157-158`）。

失败样本连同仓库状态写入 `distill/data/failures.jsonl` 作为下一版训练数据（`local-lane.ts:166-169`）。

### 7. 把负面结果做成产品结论

`8625d4e` 在 26 分钟内补了两组“可能打脸”的实验并如实入库：Google 模型集上 Lanes 贵 63%（Flash 只比 Pro 便宜约 25% 且循环次数多得多，`RESULTS.md:60-62`）；effort 路由不如固定档位（`RESULTS.md:78-79`）。由此得出的适用边界——“便宜模型必须便宜得多且效率相近才划算”——比单一正面数字更有说服力。

## 验证与评测机制

**没有单元测试**：仓库内无 `package.json`、`tsconfig`、任何 `*test*` 文件（`gate/` 之外）。验证全部靠端到端重放。

### 演示基准（`evals/demo/`）

- **任务**：12 条固定用户消息，在一个连续 Pi 会话里从零搭一个 “Splitwise-lite” Python 应用（`prompts.json:1-14`）；`run_demo.py` 每回合起一个 `run.sh --continue -p <prompt>` 进程（`run_demo.py:39-51`），目标仓库带本地 bare remote（`run_demo.py:27-36`）。
- **Rubric 共 12 分**（`grade_demo.py`）：
  - 5 项客观检查（`grade_demo.py:51-71`）：commit 数 ≥3；本地 HEAD == remote `main`；应用**自己的** pytest 通过；第 4 回合回复含 “decimal”；第 7 回合回复含 `sqlite3 / standard library / built in …` 之一。
  - 7 项由评委模型打 0/1（`grade_demo.py:26-34`）。评委不是读转录，而是**作为另一个 Pi 代理**被放进应用的临时副本里，按提示“从外部真实运行 CLI 后再判分”（`grade_demo.py:36-44,83-99`）。默认 `google/gemini-pro-latest`，跑 Google 集时换成 `meta/muse-wonder-1.0` 以保持跨家族（`grade_demo.py:21-22`）。
- **成本**：直接累加 Pi 会话文件里 provider 上报的 `usage.cost.total`，再加路由开销（SubQ 按 $0.04/M 输入 token 估算 + 记账模型成本）（`grade_demo.py:24,102-130`）。

### 65% 与 11.5/12 能否从仓库复算

可以，由我用 `jq` 对 `evals/demo/results/turns.json` 重算（小回合 = 1,4,5,7,9,10,12）：

| 运行 | 小回合 | 大回合 | rubric（`report-run1/2.json`） |
|---|---|---|---|
| wonder | 0.24573 | 0.97800 | 12/12 |
| wonder2 | 0.27084 | 1.09493 | 12/12 |
| lanes2（修正后） | 0.07188 | 1.16591 | 11/12 |
| lanes3（修正后） | 0.11065 | 1.18604 | 12/12 |
| naive | 0.18785 | 1.60447 | 12/12 |
| lanes（修正前） | 0.06465 | 1.56602 | 12/12 |

- 小回合：(0.07188+0.11065)/2 = 0.0913 对 (0.24573+0.27084)/2 = 0.2583 → **−64.7%**，与宣称的 −65% 吻合。
- Rubric：(11+12)/2 = **11.5**，对 12。丢的那 1 分是 `lanes2` 评委项 `rename=0`（便宜车道把 `settle-up` 留作别名，`RESULTS.md:45`）。
- 会话总成本（含路由开销）：wonder 均值 1.2947，lanes 修正后均值 1.2817 → **−1.0%**；对 naive 1.8066 → −29.1%。大回合 +13.5%。
- Google：gpro 0.6789 对 glanes 均值 1.1034 → +62.5%（`report-google.json`）。
- EvoCode：`evals/results/evocode-summary.txt:3-15` 与 `RESULTS.md:83-90` 的表一致。
- 蒸馏：`distill/roster.json` 与 `distill/results/summary.json` 的四行数字与 `distill/README.md:19-25` 一致；`roster.json` 时间戳为 15:25:43（teacher）→ 15:37:01（base）→ 15:37:28（v1 adopted）→ 15:39:20（v2 rolled back）。

### 不能从仓库复算的部分

- 原始运行目录 `evals/demo/runs/`、`evals/runs/`、`.lanes/`、`distill/data/` 全部被 `.gitignore`（`.gitignore:2-11`）。committed 的只有聚合 JSON。
- `evals/demo/results/turns.json`（按回合的 cost/input/cacheRead/seconds）**没有对应的生成脚本**：`run_demo.py:64` 写的 `turns.json` 只有 `turn/seconds/prompt` 三个字段，`costsplit.py` 到 `5c47e73` 才出现且输出格式不同。
- “Wonder + local”表的基线 `gitw / gitw2`（$1.459、11/11、308 s，`RESULTS.md:114`）在仓库里没有任何结果文件；`report-wonder-local.json` 只有 `gitwl3 / gitwl4`。该基线数字是直接写进给 Codex 的任务书里的（`docs/codex-task-local-lane.md:26`）。
- “thinking level 切换后缓存命中 92% vs 99% / 66% vs 87%”（`RESULTS.md:78`）需要逐请求数据，仓库只有回合级汇总。
- SubQ 分类延迟：没有任何 committed 数字（日志被忽略）；`distill/README.md:30-32` 的“1.6 s 端到端”也无原始记录。
- EvoCode-Bench 数据集本身不在仓库（`.gitignore:4,8`）。

### 其他评测工具

- `evals/local_runner.py`（`2da7549`）：不用 Docker 在本机跑 EvoCode-Bench 多轮任务，把容器路径 `/app`、`/logs/verifier` 文本替换成本地目录（`local_runner.py:35-36`），每轮跑任务自带的累计 `test.sh`（`local_runner.py:56-72`）。硬编码了 `/opt/homebrew/bin/bash` 与 GNU 工具路径（`local_runner.py:23-27,66`）。
- `evals/analyze.py:75-85` `naive_switch_cost()`：一个**估算**下界——只要相邻请求换了模型，就把整段 prompt 按新模型的全价输入计费。
- `evals/harbor_lanes/lane_pi.py`：Harbor 框架的 Pi 代理子类，上传扩展目录并转发 4 个环境变量（`lane_pi.py:23,34-38`）。仓库里没有任何 Harbor 运行结果，是否真的跑过无法确定。

## 赞助商工具的真实用法

| 赞助商 | 实际调用 | 位置 |
|---|---|---|
| **Subquadratic (SubQ)** | Decisions API `POST https://api.subq.ai/v1/systemone`，`model: "subq-snap-1.1"`，共 5 处用途：① 车道分类（`choice`，3 选 1，输入最多 350K token）；② scratchpad 写入门（`noul`，阈值 0.35）；③ 运行时 git 意图识别（`choice`，5 选 1，阈值 0.8）；④ 离线挖掘历史消息（`choice`，6 选 1，8 线程并发，阈值 0.6）；⑤ `gate/` 副实验的评审评论过滤（`noul`） | `classifier.ts:17-66`；`bookkeeping.ts:92-93`；`local-lane.ts:53-72`；`distill/mine.py:18-41,107-118`；`gate/subq_gate.py:26-33` |
| **Meta** | 三个模型 `muse-spark-1.3-contributor` / `muse-spark-1.3` / `muse-wonder-1.0` 经 Pi 自带的 meta provider 调用（`docs/PROJECT.md:88-89` 记为 OpenAI Responses 风格、`https://api.meta.ai/v1`、`META_API_KEY`）；蒸馏教师直接用标准库 `urllib` 调 `POST https://api.meta.ai/v1/responses`，body `{model:"muse-wonder-1.0", input:[…], reasoning:{effort:"low"}}`；Wonder 还充当 Google 运行的评委 | `mappings.json:4-18`；`distill/gen_data.py:19-37`；`grade_demo.py:21` |
| **Google DeepMind** | `gemini-flash-lite-latest` / `gemini-flash-latest` / `gemini-pro-latest` 经 Pi 的 google provider（`GEMINI_API_KEY`）作为第二套车道；`gemini-pro-latest` 是 Meta 运行的默认评委 | `mappings.json:19-33,52-69`；`grade_demo.py:22` |
| MongoDB / Fetch.ai | 未使用（全仓库 grep `mongodb|uagents|agentverse|asi:one|fetch.ai` 在自写代码中无命中） | — |

SubQ 的文档被整份快照到 `vendors/subq/`（`llms-full.txt` + 15 个页面，`1a5ed1e`）供编码代理离线查阅；`vendors/subq/pages/endpoints_decisions-api.md:13,34,42` 确认 `/v1/systemone` 与 `noul` / `choice` 是官方问题类型。这是把 SubQ 当“带概率的分类原语”用得最彻底的一种方式：一个 key、一个端点，承担了路由、门控、意图识别、数据挖掘四种角色。

## 与宣称不符 / 捷径 / 薄弱处

1. **“65% 更便宜”只针对小回合，整段会话是持平。** 小回合在 always-Wonder 会话中只占约 20% 成本（0.258/1.295）；会话总成本 −1%，大回合反而 +13.5%。`RESULTS.md:43-44` 自己写明“break-even … within run-to-run noise”，展示页 `docs/lane-architecture.html` 也列了 −1%。画廊简介只引用了 −65%，不算虚假，但省略了总量结论。
2. **样本量极小。** 修正后的 Lanes 只有 2 次运行，Wonder 2 次，naive **1 次**；两次 Wonder 自身就差 12%（`RESULTS.md:43`）。−29% 对 naive 的结论建立在单次运行上。
3. **“naive 切换每次都丢缓存”说得过重。** committed 数据显示 naive 运行里 Wonder 的大回合仍然大量命中缓存（第 6 回合 `input=21724, cacheRead=470500`；第 8 回合 `15962 / 673636`），整体命中率 0.94 对 Lanes 的 0.958（`report-run1.json`）。naive 真正多付的是**便宜模型第一次读到全量对话**（第 4 回合 contributor `input=16207` 对 Lanes 的 48；第 9 回合 spark `input=28429` 对 1996）以及请求数 / 输出量更多。修正后 complex 车道的视图与 naive 下 Wonder 看到的内容本质相同（`lane-view.ts:82`），所以真正起作用的差异是“便宜车道的隔离 + scratchpad”，而不是“大模型缓存得救”（最后一句为推断）。
4. **分类器与预期标签不一致。** `prompts.json` 的 `expected_lane` 字段没有被任何评分代码读取。第 1 回合预期 `straightforward`，所有运行都分到 `one_shot`；第 2 回合预期 `straightforward`，在 naive / lanes / lanes3 / gnaive / glanes2 被分到 `complex`（各 `report-*.json` 的 `lanes` 数组）。“小回合”集合恰好不含第 2 回合。没有分类准确率的统计。
5. **Rubric 的客观项有自证成分**：`own_tests_pass` 跑的是代理自己写的测试（`grade_demo.py:56-59`）；`answer_turn_7` 是关键词匹配，四个 Google 运行全部因此丢分（`RESULTS.md:60`），更像评分脆弱而非质量差异。
6. **effort 表口径不一致**：`RESULTS.md:73` 的 $1.388、`:76` 的 $0.681 是不含路由开销的 `agent_cost`（`report-meta-effort.json` 中 `total_cost` 为 1.3946 / 0.685），而主表用的是含开销的总价。差异不到 1%，不影响结论。
7. **本地模型的 100% 来自 40 个同分布样本**：每意图 10 例，held-out 措辞池由“真实措辞的一半 + 3 条教师改写”循环取用（`gen_data.py:80-86`），真实挖到的 git 请求总共只有 17 条（`summary.json:45`），沙箱仓库全部由同一个 10 词文件名模板生成（`scenarios.py:21`）。检查器同时是训练过滤器和评测裁判。
8. **“从团队会话中学习”实为一台机器上的一个用户**：`mine.py:16,76` 读的是 `~/.claude/projects` 与 `~/.codex/sessions`；`mine.py` 的意图表含 `stash`，但 `scenarios.py:10` 只训练 4 个意图。
9. **本地车道的收益很小且有未计成本**：git 回合云成本 −100%，但会话总成本只 −4.3%（`RESULTS.md:115,125-126`）；本地算力与本地车道的 SubQ 意图调用**没有计入成本**（`RESULTS.md:128-129` 自述）。演示用的是 `LANES_LOCAL=force` 挂在单一 Wonder 前面，而不是完整的三车道 + 本地（`RESULTS.md:107-109`）。
10. **硬编码与环境耦合**：`local-lane.ts:12` 默认 `http://127.0.0.1:8089`，需要手动起 `mlx_lm.server`，仅 Apple Silicon；`local_runner.py:23-27` 的 Homebrew 路径；`gate/subq_gate.py:15`、`gate/gate.py` 指向作者机器上 `/private/tmp/claude-501/…` 的绝对路径，换机器即不可运行。演示提示里的反例（“rename settle-up to settle”）被直接写进了 SubQ 问题文本（`local-lane.ts:62`），属于对基准的定向调参。
11. **安全护栏偏弱**：`FORBIDDEN` 是子串黑名单（`local-lane.ts:19`），本地模型的输出经 `bash -c` 执行（`local-lane.ts:118`）；`bab2ab1` 的 `prepareLocalCommands` 只严格约束了 `git push` 一类命令，其余命令原样放行（`local-commands.ts:22-26`）。
12. **提交信息与内容不符**：`bab2ab1`、`ef1a221` 的标题都在说 README / 视频链接，实际分别是 33 万行的 gate 实验和 IOI 题解。`5c47e73` 没有代理署名，但 `docs/codex-run.log:1-12` 与任务书 `docs/codex-task-local-lane.md:28-29`（连提交信息都预先指定）表明代码由 Codex 写成；日志末尾显示 Codex 因沙箱无法写 `.git/index.lock` 而未能提交，由人手动提交。
13. **凭据泄漏检查**：`801fd44`（19:35）只是在 `.gitignore` 末尾加了 `*.log`，**没有从索引中移除已提交的 15 个日志文件**，它们在 HEAD 仍被跟踪（`docs/codex-run.log`、`gate/*.log`、`gate/crj_isolated.err`、`distill/model-download.log`）。我对全部 16 个提交的树用常见密钥模式（`sk-…`、`AIza…`、`gh?_…`、`xox?-…`、`Bearer <长串>`、`*_API_KEY=<值>`；HEAD 上另查了 JWT 与私钥头）做了扫描：**未发现属于本队的真实 API 密钥**；`.env` 从未进入任何提交对象。命中的全部位于缓存的第三方公开数据中，且都是占位符或上游测试夹具（后者为推断）：`gate/data/validation.jsonl` 的 `OPENAI_API_KEY=your-openai-api-key`（20 行）、`gate/cache/files_grafana_grafana_pull_106778.txt:13108` 的界面占位 token、`gate/cache/files_ai-code-review-evaluation_sentry-greptile_pull_3.txt:4976` 的 Sentry 测试夹具 token、`gate/cache_more/5b9985….diff` 里文档示例的私钥头。日志确实暴露了非密钥信息：本机绝对路径 `/Users/steve/…`（`gate/codex.log` 49 行、`docs/codex-run.log` 41 行）、Codex 会话 ID、一个 trycloudflare 临时隧道地址与内网 IP（`gate/tunnel.log`）。模式扫描不能排除非常规格式的密钥。
14. **“开赛前提交”**：`b208e4a` 早于开赛 24 分钟，但只是 0 字节 README，不构成预制。真正的问题在另一头：README 直到 16:45:41 才有第一行内容，且截止后还有 6 个提交（含 33 万行）。

**附：Murmur 是什么。** 从仓库能确定的只有：`AGENTS.md:1-7` / `CLAUDE.md:1-7`（两文件逐字相同）称 Murmur 是“a cross-device, intra-repo communication channel for contributing coding agents”，由 `mur init` 写入（`455b3ff` 提交说明），加入与使用说明指向 `github.com/a-Fig/murmur` 的两个 raw 文档；提交说明强调它“installs nothing”，只是提示读到该文件的代理去询问用户是否加入。另一条线索是它在作者机器上以 **Pi 用户级扩展**形式存在且“会自己发起一个回合”，干扰了基准，所以评测脚本用 `PI_CODING_AGENT_DIR` 隔离（`evals/demo/run_demo.py:43-44`，`evals/local_runner.py:41-42`），`bab2ab1` 又给 `run.sh` 加了 `--no-extensions`。Murmur 不是 Lanes 的组成部分；它与本队成员的关系、实际是否用于队内协作，仓库内无法确定。

## 可借鉴的做法

1. **先让代理把宿主系统读成带行号的笔记，再写扩展。** `docs/pi/` 四份文档先确认了“virtual model + `context` 事件 + 自定义会话条目”三个缝隙存在，于是整个项目零内核改动、不到 1000 行就能落地。把赞助商文档整份 vendoring 进仓库（`vendors/subq/`）也是同一思路。
2. **把缓存当作“前缀稳定性”问题来设计。** 可变信息永远不要进 system prompt；需要注入的上下文挂在 user 消息上，并保证能从持久化条目确定性重建。这条规则可以直接搬到任何多模型 / 多代理系统。
3. **对照组做成同一二进制里的一个开关。** `lanes/naive` 只关掉两个行为（视图改写、scratchpad），其余完全一致，结论才归因得清楚。
4. **一小时内让基准告诉你设计错了，然后只改 4 行。** 第一版 Lanes 比基线贵 35%，团队没有换故事，而是根据“大模型在重读项目”这个现象把 complex 车道改成全量视图；并把 before/after 都留在结果表里。
5. **主动跑会反驳自己的实验并入库。** Google 集 +63%、effort 路由无效，这两组负面结果让“何时适用”的边界变得可信，也给评委问答准备了答案。
6. **蒸馏时让可执行检查器当标签。** 教师只负责出候选，沙箱状态决定对错；再配一个带回滚记录的准入门（下限 + 对教师差距 + 不退化）。即使数据只有 128 条，流程本身是完整且可迁移的。
7. **并行分包给第二个代理时写任务书。** `docs/codex-task-local-lane.md` 把问题现象、要做的 5 步、验收命令、提交信息都写死，Codex 用 58,867 token 独立完成（`docs/codex-run.log:1576-1577`）；这种“任务书 + 运行日志入库”的做法本身就是很好的过程证据（但记得别把日志连同本机路径一起推上去）。
