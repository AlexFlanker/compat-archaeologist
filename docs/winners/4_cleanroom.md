# Clean Room（ShriAli，Finalist）代码考古报告

仓库：`Shri2007/cleanroom`，分析对象为 `main`（`deadd60`）及全部 11 条远端分支。全程只读（仅 `git` 读命令与文件阅读，未执行仓库内任何代码）。时间均为 PT（UTC-8）。

## 一句话定位

一个"看行为、不看源码"的程序重建流水线：用截屏/摄像头 + 视觉模型把目标程序的每次按键读成 JSONL trace，让 LLM 先写"规则清单（seen/guessed）"再写 JavaScript 复制品，在 Node `vm` + `--permission` 沙箱里逐行对比 trace 打分，把不匹配项回灌给 LLM 修复；同一套流程套在 iPhone 计算器（主 demo）、Unix `cal`（经 Fetch.ai uAgents 编排）和 Block Blast（像素采样读棋盘的 spike）三个目标上。仓库里提交的计算器自动合成结果最高是 train 93.33% / held-out 75%（`copies/scores.json`），画廊文案中的"31/31、train 与 held-out 均 100%"只出现在一条未合并分支的 commit message 里，且对象是手工移植的参考实现而非 LLM 合成品（详见第 8 节）。

## 仓库概况

- **提交**：全部 ref 共 75 个 commit（61 个非 merge + 14 个 merge），其中 65 个可达 `main`，10 个只存在于未合并分支。首个 commit `a24c7c3` 10:47:17，最后一个 `deadd60` 19:29:14，全部在 2026-11-07 当天。按作者时间的小时分布：10 点 2 个、11 点 6 个、12 点 19 个、13 点 21 个、14 点 15 个、15 点 7 个、16 点 1 个、17 点 3 个、19 点 1 个。
- **作者**（`git log --all`）：Shri Charan Sriram 60、`Claude <noreply@anthropic.com>` 13、Ali Akca 1（`bb5a586`，本机邮箱，由 Shri 提交）、Ali Eren Akca 1（`b751f51`，GitHub 网页合并 PR #8）。README 自述分工是 Shri 负责 capture/watch/reader/brain/Modernize/大屏/twin，Ali 负责 camera/operator/checker/`cal` runner/tests（`README.md:324-325`）；但 git 上标注"(Ali)"的模块几乎都是以 Shri 身份或 `Claude` 身份提交的，Ali 名下只有 1 个未合并 commit 和 1 个 PR 合并（谁在操作哪个 agent 无法从仓库确定）。
- **编码 agent 证据**：
  - Claude Code 云端会话：13 个 commit 作者为 `Claude`，trailer 为 `Co-Authored-By: Claude Sonnet 5.5` + 同一个 `Claude-Session: …session_018sarUkpd3wdLK1bpJB3JCP`（如 `48a1b5a`、`5229742`、`c7d7320`、`fe24e70`）。
  - Codebuff（分支前缀 `freebuff/`）：4 个 commit 带 `🤖 Generated with Codebuff` / `Co-Authored-By: Codebuff`（`6cc0944`、`3be4264`、`91eec5b`、`8cbb2f8`）。
  - `opencode/` 分支：2 个 commit 带 `Co-Authored-By: Codex Opus 5 <noreply@anthropic.com>`（`19ac821`、`9adcd02`）；这个 trailer 字符串本身自相矛盾，实际模型无法核实。
  - `codex/` 分支：`846af4c`、`bb5a586` 无 trailer，仅分支名指向 Codex。README 只承认"Claude Code and Codex"（`README.md:327`）。
  - Shri 在 `main` 上的直接提交全部没有 trailer，用了什么工具无法确定。
- **语言与规模**（`main`，共 169 个文件）：
  - 手写/agent 写的代码与文档约 7,029 行：`server/` 2,090 行、`checker/check.mjs` 293 行、`explorer/` 84 行、`agent/` 905 行、`tests/` 1,161 行（64 个 `def test_`）+ `agent/test_runtime.py` 6 个、`web/` 1,447 行（`operator.html` 1,064 + `screen.html` 383）、`docs/play.html` 173 + `docs/blocks.html` 161、README 等 Markdown 451 行。
  - 模型生成物：`copies/` 下 98 个 JS（83 个 `calc_v*.js` 共 10,725 行、12 个 `cal_v*.js`、3 个 `blocks_*.js`）+ `copies/scores.json` 10,423 行；`docs/calc_best.js` 与 `copies/calc_v23.js` 的 blob 哈希相同（`b8a241d`），`docs/blocks_copy.js` 与 `copies/blocks_v1_rules_only.js` 相同。
  - 锁文件 `uv.lock` 2,085 行。没有 vendored 第三方源码。
  - 未提交：真实会话 trace（`traces/` 只有 5 行的 `sample.jsonl`，`README.md:283` 写明 session traces stay local）、Block Blast 的录像与 trace、`agent/.runtime/` 下的 snapshot 与聊天记录（`agent/.gitignore`）。
- **依赖**：`fastapi`、`openai`（当作所有模型的统一客户端）、`opencv-python`、`pyobjc-framework-quartz`、`python-dotenv`、`uagents==0.26.1`、`uvicorn`（`pyproject.toml`）。只能在 macOS 上跑（`server/app.py:23` 直接 `import Quartz`）。

### 分支与多 agent 工作流总表

| 分支 | 工具证据 | commit | 内容 | 命运 |
|---|---|---|---|---|
| `claude/vibrant-rubin-a765vk` | Claude Code 云会话 | `48a1b5a` `b9d180d` `108e3b5` `f184b39` `70aaab5` `5229742` `3495471` | checker（`check.mjs` + `server/checker.py`）、`cal` runner、cal 模式、沙箱加固、依赖声明、`checker.run()` | 分 4 次并入：`82acefd`(12:07)、`1ae88fb`(13:00)、PR #6 `0662732`(13:32)、PR #11 `9f2debe`(14:20) |
| `freebuff/camera-ui` | Codebuff trailer | `6cc0944` `e44238a` | `server/camera.py`、`web/operator.html`(1,054 行)、`web/screen.html`(782 行)、`tests/test_camera_operator.py` | `e3c476a`(13:01) 手工合并为"PR #4"，但 agent 写的 `screen.html` 被整体丢弃，保留 Shri 的版本 |
| `codex/screen-driver` | 分支名 | `846af4c` | `server/screen_driver.py`：用 Quartz 键盘事件驱动 macOS Calculator | PR #5 `cf25c76`(13:33) 合并；但 `server/app.py` 从未引用它 |
| `freebuff/live-demo-proof` | 分支名 | `45277dc` | `.github/workflows/checker.yml` | PR #7 `30740df`(13:33) |
| `freebuff/setup-docs` | 分支名 | `77d24b7` | README 开发者指南 103 行 | PR #8 `b751f51`(13:38，Ali 合并) |
| `freebuff/camera-failure-tests` | Codebuff trailer | `3be4264` `91eec5b` + 2 次回合并 main | 摄像头 fail-closed、watchdog、重连 | PR #12 `e3b013b`(15:13) |
| `codex/server-brain` | 作者 Ali Akca | `bb5a586` | `server/brain.py` 加 4 个独立 prompt 生成函数、`Trace.read` 字段校验、SSE 队列满处理 | **未合并**（fork 自 `b413502`） |
| `opencode/play-page` | "Codex Opus 5" trailer | `19ac821` | 手工移植的 104 行 `docs/calc_best.js` + 297 行 `docs/play.html` | **未合并**（fork 自 `e44238a`） |
| `opencode/explorer-play` | 同上 | `9adcd02` | 同一份 `calc_best.js` + 带 trace 录制/导出的 415 行 `play.html`；commit message 里出现"31/31" | **未合并**（fork 自 `b751f51`） |
| `freebuff/play-contract` | Codebuff + Claude | `8cbb2f8` `a302961` `fe24e70` | 让 play 页同时接受 `globalThis.Calc` 契约；Claude 接手后改成只追加 `docs/trace_recorder.js` + `tests/test_play_trace.py`（11 个测试） | **未合并** |
| `claude/replay` | Claude Code 云会话 | `56fa4a3` `9f2efed` `06f8d9c` `c7d7320` | `server/replay.py` 190 行 + `tests/test_replay.py` 384 行（35 个测试） | **未合并**；`main` 上 `server/replay.py` 至今是 1 行 stub |

仓库里**没有** `AGENTS.md`、`CLAUDE.md`、plan/task/contract 文件（在全部 12 个 ref 上搜索文件名均无结果）。协调靠的是下面四样东西：

1. **骨架 commit 即分工表**：`261c019`（10:47:59，首 commit 后 42 秒）一次建 28 个 stub 文件，每个文件只有一行 docstring 并标注负责人，例如 `server/brain.py` 写"(Shri)"、`checker/check.mjs` 写"(Ali)"、`explorer/lander_runner.py` 写"Stretch: LunarLander target, see plan (Shri)"。各 agent 分支基本只改自己名下的文件；从 merge message 看，并入 `main` 的 13 次 merge 中只有 `e3c476a`（`web/screen.html`）和 `1dad9b2`（README、依赖声明）提到需要人工取舍（推断），第 14 次 merge `a302961` 在未合并分支上，也写明冲突处保留 main 的版本。docstring 里的"see plan"和"contract v2"说明存在一份未提交的计划/契约文档（推断）。
2. **样例 trace 即数据契约**：`traces/sample.jsonl`（5 行，11 个字段，`261c019`）被所有分支当作格式基准，`9adcd02`、`fe24e70`、`bb5a586` 的 commit message 或代码都写"exact shape of traces/sample.jsonl"。
3. **接口探测 + 替身**：`server/brain.py` 自带一份 Node 打分替身，注释"Stand-in until Ali's checker/check.mjs lands"（`server/brain.py:172`）；`agent/compat.py:19-27` 的 `function()` 用 `importlib` 探测队友模块是否已提供某函数，没有就退回本地适配器，并通过 `need()` 打印 `NEED from Shri: …`（`agent/compat.py:13-16`）。`agent/README.md` 里还留着"this task does not edit pyproject.toml or uv.lock"这类给 agent 划边界的痕迹。
4. **PR + 人工合并**：可见 PR 编号 #4、#5、#6、#7、#8、#11、#12；#1–#3、#9、#10 在历史中没有 merge commit，可能对应未合并分支（推断）。

并行的代价也留在历史里：`uagents` 依赖被两边各声明一次（Claude 的 `70aaab5` 带 `pynacl` 安全覆盖，Shri 的 `77f1380`），play 页被三个 agent 各写一遍（`19ac821`、`9adcd02`、`8cbb2f8`）而最终上线的是 Shri 自己的 `a62b3e9`；Shri 的本地 `main` 在 13:22–14:26 之间与 GitHub `main` 分叉一小时，靠 `1dad9b2` 合回。

## 架构与数据流

```
 iPhone Mirroring 窗口 / 摄像头 / 静态图            /usr/bin/cal          Block Blast 镜像或录屏
        │ grab_screen() / camera.latest()               │                        │
        ▼                                                ▼                        ▼
 server/app.py  ── /tap /snap /undo（人工报键）   explorer/cal_runner.py    server/blocks.py
        │       ── watch_loop（自动推断按键）      trace_lines()             read_board() 像素采样
        ▼                                                │                   read_score() 视觉模型
 server/reader.py  muse-spark-1.3 → {display,            │                        │
        │           expression, clear_label, active_op}  │                        │
        ▼                                                ▼                        ▼
 server/trace.py  Trace.append → traces/<session>.jsonl（seq,test,t,source,key,4 个读数,suspect,deleted）
        │
        ▼
 server/brain.py  usable → episodes → split(70/30, seed=1)
        │   find_rules(train[:10]) → write_copy → score(train) / score(held)
        │   → fix_copy(best, rules, train mismatches, train) → …（≤7 轮，40 s 预算）
        ▼
 Node 沙箱（brain 内置 _SCORER；另有 checker/check.mjs 文件模式与 --job 模式）
        ▼
 copies/calc_vN.js + copies/scores.json ──► /scores /copies ──► docs/play.html（/twin）、web/screen.html（SSE）

 agent/coordinator.py（Chat Protocol + mailbox）→ explorer → builder(server.brain.run_cal，只给 train) → verifier(server.checker.run，9 个 held-out 日期)
```

**观测侧**

- 帧来源由 `CLEANROOM_SOURCE` 决定（`server/app.py:35`）：`screen` 时用 `CGWindowListCopyWindowInfo` 找到 owner 为 "iPhone Mirroring" 的窗口（`server/app.py:84-90`），先走进程内 `CGWindowListCreateImage` 抓取（`server/app.py:104-119`），失败退回 `/usr/sbin/screencapture -l<id>`（`server/app.py:133-140`）；`camera` 时用 `server/camera.py` 的后台线程；`CLEANROOM_FRAME` 可指定一张静态图（`server/app.py:144-145`）。
- 人工模式：操作员在 `web/operator.html` 上点和手机上相同的键，`POST /tap` 等待 0.25 s（屏幕源）或 0.6 s（摄像头）后抓帧、调视觉模型、`Trace.append`（`server/app.py:175-203`）。`/snap` 重读最后一行（`server/app.py:206-211`），`/undo` 把最新一行标 `deleted`（`server/trace.py:67-74`）。
- Watch 模式：不需要任何人报键。循环每约 40 ms 抓一帧，算一个 160×300 灰度签名（`server/watch.py:26-30`），超过 0.2% 像素变化超过 40 灰度即视为变化（`server/watch.py:15-16,33-34`），连续 2 帧一致才算稳定（`server/watch.py:20`），稳定帧入队（`server/app.py:233-267`）；读取协程把积压的帧并发送给视觉模型，再按屏幕顺序逐个做按键推断（`server/app.py:270-304`）。
- 视觉读取：`server/reader.py:63-81` 把 JPEG base64 放进 OpenAI 兼容的 `chat.completions`，按 `MODELS` 顺序尝试 Meta `muse-spark-1.3`（`reasoning_effort="minimal"`）再 Gemini `gemini-flash-lite-latest`（`server/reader.py:17-21`）。prompt 要求返回四个字段的 JSON 并"Do not guess digits you cannot see"（`server/reader.py:25-31`）。全部失败时四个字段都为 `None`，该行自动成为 suspect。
- Trace 格式：每行 11 个字段（`server/trace.py:45-54`）。`test` 号在每次 `AC` 时加一（`server/trace.py:36-40`）。`is_suspect` 是不用 AI 的健全性检查：按数字键后显示必须以该数字结尾（除非已满 9 位），按 `AC` 后必须显示 `0`（`server/trace.py:12-22`）。
- `cal`：`explorer/cal_runner.py:19-36` 以无 shell、只接受 `int`、`LC_ALL=C` 的方式跑 `/usr/bin/cal M Y`，输出装进同样形状的 trace 行（`key="M Y"`，`display=全文`，`source="cal"`）。
- Block Blast：`read_board` 在每个格子中心取 HSV 的 V 中位数，>120 为已填（`server/blocks.py:145-163`）；`watch_video` 从录屏按 15 fps 抽帧，`find_grid` 用"最大的近正方形深色面板"自动定位棋盘（`server/blocks.py:75-91,101-142`）；分数用 `muse-spark-1.3` 读裁剪图（`server/blocks.py:20-40`）；`moves()` 把连续的稳定棋盘配对成 `{before, placed, after, points}`（`server/blocks.py:173-205`）。

**合成循环**（`server/brain.py:281-319`）

1. `usable` 去掉 suspect/deleted 行；`episodes` 把每次清零（`AC`，或 `C` 且显示 `0`）重新编号为一个 test（`server/brain.py:81-97`）。
2. `split` 按 test 号用 `random.Random(1)` 洗牌，取 `floor(n*0.3)`（至少 1）个 test 为 held-out；test 数少于 3 时不留 held-out（`server/brain.py:100-105`）。
3. `find_rules(train[:10])`：系统 prompt 要求只用证据，规则标 `seen`（附 `evidence_seq`）或 `guessed`，返回 6–14 条（`server/brain.py:116-129`）。走 Meta。
4. `write_copy(rules, train[:10])`：要求输出单文件 `globalThis.Calc = {reset, press, render}`（`server/brain.py:132-139,151-153`）。`fast=True`，即先 Gemini Flash-Lite 再 Meta（`server/brain.py:33,58`）。
5. `check_code` 做静态预筛：必须含 `globalThis.Calc`，且不匹配 `BANNED` 正则（`require|import|process|fetch|eval|Function|…`，`server/brain.py:39-40,142-148`）。
6. `score(code, lines, train_ids)` 与 `score(code, lines, held_ids)` 分别在沙箱里跑（`server/brain.py:297`），每个版本无论好坏都落盘为 `copies/calc_vN.js` 并追加到 `scores.json`（`server/brain.py:270-278`）。
7. 只有 train 分数严格提高才成为 `best`；否则 `stale+1`，下一轮仍从 `best["code"]` 出发（即"回滚"，`server/brain.py:298-306,313`）。
8. `fix_copy` 的输入是：规则、**全部 train 行**、当前代码、train 上最多 20 条 mismatch（expected vs got）（`server/brain.py:156-160,313`）。
9. 终止条件：train=100 且 held 为 100 或不存在；或连续 4 轮无提升；或到第 7 轮；或已用时超过 34 s（`server/brain.py:307-311`）。

**服务与前端**：`POST /brain/run` 在线程里跑 `run_loop`，事件经 `loop.call_soon_threadsafe` 扇出为 SSE `brain` 事件（`server/app.py:160-167,332-352`）；大屏按键 W/R/T/M/N 分别触发 watch、run、pick_test、modernize、新会话（`web/screen.html:347-356`）。`/twin` 重定向到 `docs/play.html`（`server/app.py:470-473`），后者从 `/scores` 挑 held-out 最高（再比 train）的版本，经 `/copies/<file>` 取源码并以 Blob URL 注入 `<script>`，取不到就用固定的 `calc_best.js`（`docs/play.html:146-169`）。

**Fetch.ai 层**：一个 `Bureau` 里 4 个 uAgent（`agent/coordinator.py:236-242,293`），只有 coordinator 开 mailbox 和 Chat Protocol；阶段间用 `Work/Result/Progress` 三个模型传 JSON 字符串（`agent/messages.py:5-21`）。`workflow` 依次请求 explorer、builder、verifier，builder 的请求体只含 `train_lines`（`agent/coordinator.py:131-139`）。

## 实现时间线

| PT 时间 | commit | 作者/工具 | 新增或调整 | 规模 |
|---|---|---|---|---|
| **阶段 0：骨架与分工（10:47）** | | | | |
| 10:47 | `a24c7c3` | Shri（GitHub 网页） | LICENSE + .gitignore | +241 |
| 10:47 | `261c019` | Shri | 28 个带负责人标注的 stub、`traces/sample.jsonl`、`.env.example` | +47 |
| **阶段 1：采集闭环（11:08–11:33）** | | | | |
| 11:08 | `ef870b1` `aed09ec` | Shri | `trace.py`、`reader.py`（Gemini 优先）、`app.py` 的 `/tap` `/snap` `/undo` + SSE、`uv.lock` | +915（其中 lock 555） |
| 11:24–11:33 | `49d95d4` `b58b667` | Shri | 屏幕源：截取 iPhone Mirroring 窗口，启动时检查录屏权限 | +111 |
| **阶段 2：checker 与 brain 并行（11:49–12:28）** | | | | |
| 11:49 | `48a1b5a` | Claude | `check.mjs` vm 沙箱、`server/checker.py`、train/held 划分、fixtures、测试 | +323 |
| 11:57 | `b9d180d` | Claude | `explorer/cal_runner.py` + 测试 | +129 |
| 12:01–12:03 | `cf36897` `dfb0021` | Shri | `brain.py`：规则、复制品、内置沙箱替身、修复循环；随后补 banned 词、held-out 终止、版本号递增 | +316 |
| 12:03–12:06 | `de07933` `d5c3f52` | Shri | `agent/` 全套：coordinator/explorer/builder/verifier/hosted + `tests/test_agents.py`（builder 此时是查表 stub） | +880 |
| 12:07 | `108e3b5` → `82acefd` | Claude → Shri 合并 | checker 的 cal 模式；第一次合并 Claude 分支 | +192 |
| 12:13–12:18 | `3ba1949` `598dd45` `bad6121` | Shri | `/brain/run` 后台运行 + SSE；checker 加 `node --permission` 与仅 PATH 环境 | +67 |
| 12:28 | `b413502` | Shri | `run_cal`（逐字符比较）与 `/brain/pick_test` | +162 |
| **阶段 3：UI、watch 模式、agent 分支大量落地（12:33–13:03）** | | | | |
| 12:33–12:37 | `0651e59` `4e4c707` | Shri | 大屏 `screen.html`：预览、trace、规则、分数条 | +337 |
| 12:37 | `f184b39` | Claude | `check.mjs` 空 realm 沙箱 + 清空 env + 逃逸测试 | +72 |
| 12:17 写 / 12:41 提交 | `6cc0944`，12:47 `e44238a` | Codebuff（Shri 身份） | `camera.py`、`operator.html`、另一版 `screen.html`、`test_camera_operator.py` | +2,368 |
| 12:16 写 / 12:42 提交 | `bb5a586` | Ali Akca（`codex/server-brain`） | prompt helper，未合并 | +114 |
| 12:44–12:57 | `e959cf2` `e7c94c8` `f8f3e6e` | Shri | watch 模式：变化检测、按键推断、去重、队列化并发读取、服务端开关 | +224 |
| 13:00–13:03 | `1ae88fb` `e3c476a` `562143c` | Shri | 合并 Claude 分支与"PR #4"；弃用 agent 版 `screen.html`，给自己的版本补上测试期望的元素 id | merge |
| **阶段 4：twin/play、Modernize、真 cal brain（13:10–13:48）** | | | | |
| 13:10 | `846af4c` | Shri（`codex/screen-driver`） | `screen_driver.py` | +140 |
| 13:13–13:14 | `70aaab5` `19ac821` `45277dc` | Claude / opencode / freebuff | 依赖声明；第一版 play 页（未合并）；CI | +1,482 / +400 / +50 |
| 13:22 | `a62b3e9` | Shri | `/twin`、`docs/play.html`、`docs/calc_best.js`（= `calc_v7.js`，blob `edeb0f4`）、PWA 图标 | +463 |
| 13:25–13:31 | `aa70928` `284e7cb` | Shri | builder 改为必须调用真 `run_cal`，禁用隐式 stub；`freeze.py`、`smoke.py`；把一次真实运行冻结进 `hosted_agent.py` | +423 |
| 13:32–13:38 | `0662732` `cf25c76` `30740df` `b751f51` | Shri / Ali | GitHub 上连续合并 PR #6、#5、#7、#8 | merge |
| 13:33 | `58090bc` | Shri | `modernize()` + `/brain/modernize` | +105 |
| 13:36 写 / 13:41 提交 | `9adcd02` | opencode | 第二版 play 页（带 trace 导出，未合并） | +519 |
| 13:44 | `91cd4b4` | Shri | reader 改为 Meta 优先（`reasoning_effort="minimal"`） | ±3 |
| 13:45–14:05 | `5229742` `3495471` | Claude | `checker.run()` 与 `check.mjs --job`；修 skipped 计数与加载期挂起 | +357 |
| **阶段 5：README、合流、摄像头健壮性（14:10–14:47）** | | | | |
| 14:10 / 14:42 | `3be4264` `91eec5b` | Codebuff | 摄像头 fail-closed、watchdog、一次重连 | +299 |
| 14:14 | `ec2431b` | Shri | README 全文、5 张 SVG、2 张 PNG | +327 |
| 14:20–14:26 | `9f2debe` `1dad9b2` | Shri | PR #11；本地 main 与 GitHub main 合流 | merge |
| 14:43 | `8cbb2f8` | Codebuff | 第三版 play 页（未合并） | +560 |
| **阶段 6：Block Blast spike（14:53–15:24）** | | | | |
| 14:53–15:00 | `94a96e0` `3a059fa` `70424d6` `57c9326` | Shri | `blocks.py`：读盘、学规则；拒绝背棋盘的复制品；可玩页面 `docs/blocks.html`；从录屏学习 | +542 |
| 13:43–14:31 写 / 14:59 提交 | `56fa4a3`…`c7d7320` | Claude（`claude/replay`） | `replay.py` + 35 个测试，未合并 | 净 +573 |
| 15:10 | `a302961` `fe24e70` | Claude（`freebuff/play-contract`） | `trace_recorder.js` + 测试，未合并 | +284 |
| 15:13–15:24 | `e3b013b` `eb10d08` `596eebd` | Shri | PR #12；合流；README 加 Block Blast 一节 | merge / +38 |
| **阶段 7：为现场演示调优（15:48–16:23）** | | | | |
| 15:48 | `d17e2e6` | Shri | 40 s 时间预算；写代码改用 Flash-Lite；`active_op` 为 null 也参与比较；brain 改回自带打分器；`docs/calc_best.js` 换成 `calc_v23.js` | +222 / −276 |
| 16:23 | `2e97bce` | Shri | `CLEANROOM_TRACE` 从保存的干净会话启动；首次提交 `scores.json`（v1–v44） | +5,902（几乎全是 scores.json） |
| **阶段 8：截止后（17:20–19:29）** | | | | |
| 17:20–17:25 | `b6555ee` `b9274ae` `aaffe39` | Shri | 进程内窗口抓取；闪光改为柔和边缘光；去掉快门声 | +97 |
| 19:29 | `deadd60` | Shri | README 修正模型分工；`SETTLE_FRAMES` 3→2；提交 95 个生成的复制品与 scores.json 增量 | +15,421（生成物） |

**截止线核对**：10:45 之前没有 commit。16:45 之后有 4 个 commit（`b6555ee`、`b9274ae`、`aaffe39`、`deadd60`），其中前三个是体验微调，`deadd60` 主要是把生成物入库并改 README。11 月 7 日之后没有 commit。`scores.json` 里的版本时间戳显示 17:17–18:14 仍在跑 brain（v53–v83）。

**作者时间与提交时间不一致的 commit**：`6cc0944`（12:17→12:41）、`bb5a586`（12:16→12:42）、`9adcd02`（13:36→13:41）、`claude/replay` 的 4 个（13:43–14:31 → 统一 14:59:00，说明被 rebase 到 `1dad9b2` 之上）。

**大块代码落地的判断**：`6cc0944`（+2,368）是 Codebuff 一次性产出，带 trailer，属于当天 agent 生成而非预制；`deadd60`（+15,421）与 `2e97bce`（+5,902）是模型运行产物；`70aaab5`/`77f1380`（各约 +1,480）是 `uv.lock`。没有发现事前写好的代码被导入的迹象。骨架 commit 在开场 42 秒内给出完整目录与"contract v2"字样，说明模块划分和 trace 字段是事前想好的（推断）。

### 结构性调整

- **视觉模型顺序翻转**：`ef870b1` 里 Gemini Flash-Lite 在前、Meta 在后（注释称 Meta 一次读取约 24 s）；`91cd4b4` 给 Meta 加 `reasoning_effort="minimal"` 后改成 Meta 在前。
- **写代码的模型换人**：`cf36897` 起所有 brain 调用都走 Meta；`d17e2e6` 新增 `FAST_BRAINS`，`write_copy`/`fix_copy` 改走 Gemini Flash-Lite，Meta 只保留写规则、选测试、modernize、`cal`。README 直到 `deadd60` 才同步这一点。
- **打分器来回切换**：`cf36897` 的 `score()` 写成"有 `checker.run` 就用，否则用替身"；Claude 在 `5229742` 提供了 `checker.run`；`d17e2e6` 又把这段探测删掉，固定用 brain 自带的 `_score_standin`，理由是共享 checker 不比较 `active_op` 为 null 的情况（`server/brain.py:253-255`）。
- **修复循环的证据范围**：`d17e2e6` 之前 v1 之后会用全部 train 行重新 `find_rules`；之后规则只从前 10 行产生一次，改为把全部 train 行直接塞进 `fix_copy`。同一 commit 把 stale 上限从 2 提到 4、轮数上限从 5 提到 7，失败的修复不再中止循环。
- **agent builder 从 stub 变真**：`de07933` 的 builder 用查表代码充数并标注 stub；`aa70928` 改为 `run_cal` 不可用就直接报错（`agent/builder.py:31-36`），`coordinator` 启动时也拒绝加载 stub 快照（`agent/coordinator.py:104-106`）。
- **被丢弃的工作**：Codebuff 版 `screen.html`（782 行，`e3c476a` 弃用）；三版 play 页；`claude/replay` 整个模块；`codex/server-brain` 的 prompt helper；骨架里的 `explorer/lander_runner.py` 与 `server/replay.py` 始终是 1 行 stub。
- **截图路径**：`49d95d4` 用 `screencapture` 子进程，`b6555ee`（截止后）改为进程内 `CGWindowListCreateImage`，子进程降为回退。

### 功能模块上线顺序

trace/reader/tap 采集（11:08）→ 屏幕镜像源（11:24）→ checker 沙箱（11:49）→ `cal` runner（11:57）→ brain 循环（12:01）→ Fetch.ai agents（12:03）→ `/brain/run` SSE（12:13）→ `run_cal` 与 pick_test（12:28）→ 大屏（12:33）→ camera 与 operator 页（12:41 提交，13:01 入 main）→ watch 模式（12:44）→ screen driver（13:10）→ CI（13:14）→ twin/play 页（13:22）→ 真 cal brain 接入 agents（13:25）→ Modernize（13:33）→ `checker.run`（13:45）→ 摄像头 fail-closed（14:10）→ Block Blast（14:53）→ 40 s 预算与双模型（15:48）→ 保存会话启动（16:23）。

## 工程亮点

### 1. Watch 模式：截屏循环与模型读取解耦，再用规则从"前后两次读数"反推按键
难点在于模型一次读取要 2–3 s，而人按键间隔不到 1 s，并且按键高亮动画会制造假变化。做法是让截屏循环永不等待模型：只做廉价的灰度签名比较，稳定帧入队；读取协程一次取走全部积压帧并发读取，再按原顺序推断（`server/app.py:240-244,274-286`，引入于 `e959cf2`，队列化在 `e7c94c8`）。按键推断优先用纯规则，例如显示多了一位就是那个数字、`active_op` 变了且显示不变就是运算符、expression 行变了就是 `=`（`server/watch.py:45-71`）：

```python
if cur.get("active_op") and cur.get("active_op") != prev.get("active_op") and c == p:
    return cur["active_op"]
if cur.get("expression") and cur.get("expression") != prev.get("expression"):
    return "="
if c.startswith(p) and len(c) == len(p) + 1:
    last = c[-1]
    return last if last in DIGITS | {".", "%"} else None
```

规则判不出时才发一次纯文本问询给 brain，并用正则白名单过滤返回值（`server/watch.py:74-83`）。读数与上一条完全相同时不记行，以此去重（`server/app.py:289-291`）。局限也写在了文件头：屏幕上不产生变化的按键记不到（`server/watch.py:4-5`）。

### 2. 不靠 AI 的 suspect 标记，把视觉误读挡在训练与评分之外
`is_suspect` 只有 10 行（`server/trace.py:12-22`，`ef870b1`），却同时保护了三处：brain 的 `usable()`（`server/brain.py:81-84`）、两个 checker 的过滤（`checker/check.mjs:122,183`）、以及 `cal` runner 把被拒绝的输入标成 suspect（`explorer/cal_runner.py:60`）。配合 `/snap` 重读与 `/undo` 软删除，trace 是"可纠错但不丢序号"的。

### 3. 纵深防御的生成代码沙箱，并且真的写了逃逸测试
外层：`node --permission` 只允许读 checker 目录、复制品和 trace，环境变量只剩 `PATH`（`server/checker.py:47-56`，`bad6121`）。内层：Claude 在 `f184b39` 发现宿主 realm 的函数可经 `.constructor` 拿到宿主 `Function`，于是把上下文建在 `Object.create(null)` 上，`module`/`console` 都在沙箱内部创建，并关闭字符串代码生成（`checker/check.mjs:36-48`）；进程启动即 `scrubEnv()`（`checker/check.mjs:252-254`）。`tests/test_checker_secrets.py:15-24` 列了 5 种逃逸写法（`console.log.constructor`、`this.constructor.constructor`、`process`、`require`、`import()`），并且故意绕过 Python 包装、带着完整环境直接跑 node 来验证内层也不泄漏（`tests/test_checker_secrets.py:42-44`）。每次调用 500 ms 超时，崩溃后该 test 余下各行全部判错（`checker/check.mjs:25,147`）。

### 4. Modernize 的等价判定比较的是"错得一样"，而不是分数一样
重写后的代码与旧代码各自在全部观测行上打分，然后比较两边 mismatch 的 `(seq, got)` 集合是否完全相同（`server/brain.py:357-360`，`58090bc`）：

```python
same_misses = sorted((m["seq"], json.dumps(m["got"], sort_keys=True)) for m in before.get("mismatches", []))
new_misses = sorted((m["seq"], json.dumps(m["got"], sort_keys=True)) for m in after.get("mismatches", []))
identical = not after.get("error") and same_misses == new_misses
kept = identical or (after["match_pct"] > before["match_pct"] and not after.get("error"))
```

这等于把"旧实现的 bug 也是行为的一部分"落实成了可执行的判据：两边都通过的行输出等于期望值，两边都失败的行输出的错误值也必须一致。

### 5. Block Blast：用 held-out 抓到"背答案"，然后把它变成自动拒绝规则
`94a96e0` 的第一版复制品 `copies/blocks_v1.js`（2,641 字节）在规则代码之后拼了一张观测棋盘的查找表；`3a059fa`（3 分钟后）加入 `memorizes()`：代码里出现 3 个及以上形如 `"#.#....."` 的 8 字符棋盘字面量就直接判 0 分（`server/blocks.py:217-222,251-252`），并在 prompt 里补上"NO lookup tables"（`server/blocks.py:213-214`）。棋盘读取完全不用模型，只是 64 个格子的 HSV 中位数阈值（`server/blocks.py:156-161`）；`moves()` 用集合包含关系从拖拽预览帧中挑出真正的落子帧（`server/blocks.py:188-204`）。

### 6. Fetch.ai 编排里把"builder 看不到 held-out"做成结构约束
explorer 把 30 个日期按固定的 `HELD_DATES` 分成 21 行 train 与 9 行 held-out（`agent/explorer.py:15-16,57-67`）；coordinator 发给 builder 的请求体只有 `train_lines`（`agent/coordinator.py:133-134`）；verifier 自己调 checker，并且先断言 held-out 的 test id 不与 train 重叠、checker 确实评了每一行（`agent/verifier.py:8-12`）。此外每阶段有超时与一次重试（`agent/coordinator.py:117-129`），成功结果按 `(job_id, stage)` 缓存以保证重投递幂等（`agent/coordinator.py:255-257,276-278`），聊天命令走白名单解析与每发送者每分钟 10 条的限流（`agent/coordinator.py:36-59`）。

### 7. 摄像头 fail-closed：宁可报错也不提供过期帧
`capture.read()` 可能永久阻塞，所以读线程是可抛弃的，由 watchdog 线程判断"2 秒没有新帧"，递增 generation 让旧线程自然退出，重连一次，失败就清空帧使 `latest()` 抛 `CameraError`（`server/camera.py:116-136,146-172,179-186`，`3be4264`、`91eec5b`）。全黑帧也算死流（`server/camera.py:28-35`）。这对本项目是正确性问题：过期帧会被读成一条看似合法的 trace 行。

## 验证与评测机制

**有三套打分语义并存**，读分数时必须先确认是哪一套：

| 打分器 | 复制品契约 | 比较方式 | 谁在用 |
|---|---|---|---|
| `check.mjs` 文件模式（`checker/check.mjs:118-160`） | `module.exports = createCalculator()` 返回 `{press, state}` | display/expression 去掉逗号与空白后比较；trace 中为 null 的字段跳过（`checker/check.mjs:30-34,80`） | `python -m server.checker`、CI、`test_camera_operator` |
| `check.mjs --job`（`checker/check.mjs:179-249`） | `globalThis.Calc`/`globalThis.Cal` | 严格字符串相等；null 字段跳过 | `server.checker.run`，实际调用方只剩 agent 的 verifier（`agent/compat.py:60-62`） |
| brain 内置 `_SCORER`（`server/brain.py:173-234`） | `globalThis.Calc`/`globalThis.Cal` | 严格相等，且 `active_op` 为 null 也比较（`server/brain.py:197`） | `run_loop`、`modernize`、`run_cal`，即 `scores.json` 里的全部数字 |

**train / held-out 的划分也有三种**：

- brain：按 test（一次清零到下一次清零）70/30 随机划分，种子固定为 1，少于 3 个 test 时没有 held-out（`server/brain.py:100-105`）。
- `server/checker.py`：每第三个 test 留作 held-out（`server/checker.py:112-119`）。5 个 test 时 held-out 就是 test 3。
- agents：硬编码的 9 个日期（`agent/explorer.py:15-16`）。

**held-out 对合成器是否真的不可见**：在 prompt 层面是的。`run_loop` 里进入 LLM 的只有 `train[:10]`、`train` 和 train 上的 mismatch（`server/brain.py:288,291,313`）；`run_cal` 文档写明只收 train（`server/brain.py:451-453`）。但 held-out 分数参与了两处选择：循环的终止条件（`server/brain.py:307`）和"最佳版本"的挑选（`server/brain.py:333`、`docs/play.html:153-154`），因此它是验证集而不是一次性的测试集。另外计算器 trace 很小时 held-out 只有一个 test。

**提交的结果文件能支持什么**（`copies/scores.json`，83 条 calc 记录、12 条 cal 记录，时间戳为本机时间）：

- 计算器：train 分母为 15、held-out 分母为 4 的那条 trace（共 19 行，与 `README.md:71` 的"19 usable presses"一致）上，最好成绩是 v7、v23、v51 的 93.33%（14/15）/ 75%（3/4）。README 的 "v1 66.7% → v2 73.3% → v4 93.3%" 与 v1、v2 吻合，但 v4 记录的是 86.67%，93.33% 首次出现在 12:11 的 v7（数值对得上，版本号对不上）。
- v16（12:50）train 100% 但 held-out 12.5%，是过拟合被 held-out 抓到的实例。
- v68（17:37）train 100%，held-out 为空（test 少于 3 个，未划分）。
- v77–v83（18:14）held-out 100% 但 train 只有 20%–45%。
- 没有任何一条 calc 记录同时达到 train 100% 且 held-out 100%。
- `cal`：12 条记录里 6 次到达 train 100%（v1、v3、v4、v8、v10、v12），`held_pct` 恒为空，因为 held-out 由 verifier agent 另算。`agent/hosted_agent.py:17` 起冻结的快照记录 v2 38.1% → v3 100%、独立 held-out 9/9，`recorded_at` 为 21:28:44 UTC，与 `scores.json` 里 cal v3 的 13:28:44 分秒一致，两份独立产物互相印证。
- Block Blast：仓库里没有 trace 也没有分数文件，README 的 50% / 60% 无法复核。

**测试与 CI**：`tests/` 下 64 个测试函数（checker 6、cal 模式 8、`run()` 20、逃逸 1 个含 5 个子用例、cal runner 6、agents 14、camera/operator 9），另有 `agent/test_runtime.py` 6 个。`tests/test_camera_operator.py:456` 用假摄像头和确定性 reader 驱动真实 FastAPI 应用，再用真实 checker 对 `calc_good.js` 打分，并用 `calc_bad.js` 做负对照（`:495`）。CI（`.github/workflows/checker.yml`）在 Ubuntu 跑 3 个 checker 测试模块，在 macOS 跑 camera/operator 测试，均固定 Node 24；`tests/test_checker_run.py`、`tests/test_agents.py`、`tests/test_cal_runner.py` 不在 CI 里。

**不需要密钥即可从仓库复现的数字**（按代码阅读判断，本次未运行）：`calc_good.js` 对 `sample.jsonl` 100%（5/5）、`calc_bad.js` 80%（4/5）。其余所有数字都依赖未提交的 trace 或在线模型。

## 赞助商工具的真实用法

- **Meta Model API（`muse-spark-1.3`）**：通过 OpenAI Python SDK 指向 `https://api.meta.ai/v1`，密钥环境变量 `MODEL_API_KEY`，统一带 `reasoning_effort="minimal"`（`server/reader.py:18`、`server/brain.py:29`）。实际承担：屏幕读数（多模态，`server/reader.py:68-71`）、写规则（`find_rules`）、选下一个测试（`pick_test`）、Modernize 重写（`server/brain.py:353`）、`cal` 的规则与写码修码（`server/brain.py:429-438`，未设 `fast`）、watch 模式兜底的按键问询（`server/watch.py:80`）、Block Blast 读分数（`server/blocks.py:34-35`）与规则/复制品。代码注释记录了调参依据：默认推理强度下写一个复制品要 4.5 分钟，minimal 约 13 秒（`server/brain.py:27`）。
- **Google Gemini（`gemini-flash-lite-latest`）**：同样走 OpenAI 兼容端点 `https://generativelanguage.googleapis.com/v1beta/openai/`，`reasoning_effort="low"`（`server/brain.py:30-31`）。`d17e2e6` 之后是计算器现场循环里**写代码和修代码的首选模型**（`server/brain.py:33,153,160`），在其它调用里是 Meta 的后备。`scores.json` 里的计算器复制品自 15:39 起多数由它生成（推断，依据是 `fast=True` 的调用顺序，文件里未保存每个版本的模型名）。
- **Fetch.ai（uAgents 0.26.1 / Agentverse / ASI:One）**：`Bureau` + 4 个 `Agent`，coordinator 开 `mailbox=True`、`publish_agent_details=True` 并挂载 `chat_protocol_spec`（`agent/coordinator.py:237-241,282-288`）；`ctx.send_and_receive` 做阶段间请求应答（`agent/coordinator.py:121-124`）。`agent/hosted_agent.py` 是给 Agentverse 托管编辑器粘贴用的只读快照 agent。仓库自己的文档对验证范围很克制：`agent/VERIFICATION.md:3` 写明记录的是本地 uAgent 往返而非 ASI:One 网页对话，`:32` 写明托管 agent 仍需部署，`:36` 写明 ASI:One 转录"pending"。而顶层 README 写的是"Fetch.ai, real ASI:One chat … about 50 s end to end"（`README.md:75`），转录文件被 gitignore，无法从仓库核实。
- **Subquadratic（SubQ）**：只有一个可选调用点。`agent/explorer.py:19-48` 在三个 `SUBQ_*` 环境变量齐全时请它提议 20 个日期，任何异常都静默退回固定日期表。没有证据表明它在当天被实际启用；README 的模型清单里也没有它（`README.md:319`）。
- **MongoDB**：全仓库无引用。

## 与宣称不符 / 捷径 / 薄弱处

1. **"31 of 31 lines；train 与 held-out 均 100%"不是 LLM 重建结果**。这组数字在所有 ref 中只出现在未合并分支 `opencode/explorer-play` 的 commit `9adcd02` 的说明里。该 commit 的 `docs/calc_best.js` 是 104 行的手写实现，文件头明说它"mirrors the phone model … tests/test_camera_operator.py: class Calculator"（blob `8e4b992`，与 `19ac821` 相同）；所谓 trace 是在这个实现自己的网页上按 31 次键录下来的，然后再用同一个实现去对。这是自洽性检查（录制器输出的格式与 checker 兼容），不是"看手机重建后在没见过的测试上得 100%"。其中的 train/held-out 来自 `server/checker.py:112-119` 的"每第三个 test"规则（held-out 即 test 3），不存在任何学习过程。31 行的 trace 文件没有提交。
2. **提交的数据里，自动合成的计算器从未同时达到 train 100% 与 held-out 100%**（见第 6 节）。README 自己的表述是 93.3% / 75%（`README.md:71`），与数据一致；夸大发生在画廊文案这一层。
3. **held-out 集很小且被用于选择**：19 行的 trace 上 held-out 只有 4 行；`best_calc_version` 先按 held-out 排序。以最终提交的 `scores.json` 计，twin 页会选中 v83（held-out 100%、train 45%），而不是 train 93.33% / held-out 75% 的版本（推断，依据 `docs/play.html:153-154` 的比较逻辑）。
4. **现场循环用的不是加固过的沙箱**。`d17e2e6` 之后 `run_loop` 固定走 `_score_standin`，它用 `vm.createContext({})` 并把宿主数组 `rows` 直接挂进上下文（`server/brain.py:186-188`），正是 `f184b39` 在 `check.mjs` 里修掉的那类宿主 realm 暴露；`server/blocks.py:271` 同样如此。外层的 `node --permission -e` 与仅 PATH 环境仍在（`server/brain.py:239-241`），所以密钥大概率仍拿不到，但 README "Security" 一节描述的是 `check.mjs` 的那套（推断，未做实际逃逸验证）。`BANNED` 正则只是关键词过滤，字符串拼接即可绕过。
5. **一个测试与代码已不一致**：`tests/test_checker_run.py:203-208` 断言 `brain.score()` 的返回里有 `mode == "calc"`，而 `_SCORER` 的输出没有 `mode` 字段（`server/brain.py:208-209`）。按阅读判断该测试在 `d17e2e6` 之后会失败（未运行）；它不在 CI 里。README 的"62 passing"写于 `ec2431b`（14:14），早于这次改动。
6. **演示从保存的会话启动**：`2e97bce` 加入 `CLEANROOM_TRACE`，commit message 写明"start from a clean saved session"和"drop copies trained on a noisy live session"（`server/app.py:75-76`）。这是合理的演示保险，但意味着现场的分数爬升可以不依赖当场采集。
7. **"Meta 是眼睛和大脑"的口径**：截止前的 README 称 Meta 写每个复制品；实际从 15:48 起现场循环的代码由 Gemini Flash-Lite 写。`deadd60`（19:29）才改正文，但同一份 README 的第 149 行仍留着"Gemini Flash-Lite is wired in as a fallback only"。
8. **"Built … after 10:45 AM: everything"基本成立**，但骨架里的负责人标注与"contract v2 / see plan"表明设计是事前完成的；这在规则允许范围内。"We used Claude Code and Codex"漏掉了有 trailer 证据的 Codebuff 以及 `opencode/` 分支。
9. **Block Blast 完成度低**：只重建了 `step(board, placed)`（落子、消行、计分），方块生成由页面随机（`docs/blocks.html:90-91`）；`docs/blocks_copy.js` 是把 `blocks_v1.js` 的查找表部分去掉后的版本，两者前 20 行逐字相同，是否人工删改无法确定（推断为人工）；计分里的 `+15` 与 `totalLines*50 + totalLines*80` 是模型的猜测，README 也承认公式未学会。`server/blocks.py:13` 的棋盘坐标针对 652×1440 的镜像窗口硬编码，`learn()` 没有接入服务端路由，只能从 Python 调用。
10. **`cal` 是模型很可能背过的目标**：1752 年 9 月在 train 里（`agent/explorer.py:63` 强制要求），held-out 的 1700/1751 年日期需要儒略历规则（例如 1700 年 2 月有 29 天），而 train 里的 1800、2100 年 2 月恰恰指向格里历规则，9/9 通过更像是先验知识起作用（推断）。README 对此有声明（`README.md:300`）。README 列的 held-out 日期含"Mar 2025"，不在 `HELD_DATES` 里，出处不明。
11. **未接线的模块**：`server/screen_driver.py` 合并了但没有任何调用方，也没有测试；`server/replay.py` 与 `explorer/lander_runner.py` 是 stub；`agent` 的 `rebuild today-run` 与 owner 命令只返回"NEED from …"（`agent/coordinator.py:192-194`、`agent/compat.py:95-98`）。
12. **小的安全与卫生问题**：未发现密钥入库，`.env` 自首个 commit 起被忽略。`/copies/{name}` 与 `/brain/run` 的文件名都有正则约束（`server/app.py:338,411`）。服务端无鉴权，依赖只绑定 127.0.0.1。代码注释里的测试时刻（`server/reader.py:3` 的"tested 13:55"）晚于引入它的 commit `91cd4b4`（13:44），属笔误级不一致。

## 可借鉴的做法

1. **用带负责人标注的 stub 骨架开场**。一个 47 行的 commit 就把目录、文件归属和样例数据定死，之后多种编码工具、11 条分支并行，合并时需要人工取舍的地方很少（见仓库概况）。
2. **把一份极小的样例数据当作跨 agent 契约**。5 行 `sample.jsonl` 比任何接口文档都管用：每个分支都拿它做格式基准和冒烟测试输入。
3. **依赖未就绪时写"探测 + 替身 + 明示缺口"**。`hasattr(checker, "run")`、`compat.function()`、`need("…")` 让各模块可以先跑起来，又不会悄悄停留在假实现上；`aa70928` 进一步把 stub 结果标记并拒绝冻结发布。
4. **给每个评测器配一个故意写错的对照样本**。`calc_bad.js` 必须得 80% 并指出具体行，`cal_hang.js` 必须在限定时间内返回，这样"100%"才有信息量。
5. **把 held-out 暴露出来的作弊立刻固化成规则**。Block Blast 从发现背棋盘到加入 `memorizes()` 只隔 3 分钟，一个正则就够。
6. **让慢模型只做需要推理的那一步**。先用 `reasoning_effort="minimal"` 把 4.5 分钟压到 13 秒，再把高频的写码/修码换给 3 秒级的小模型，并用墙钟预算（40 s）而不是轮数来约束现场循环。
