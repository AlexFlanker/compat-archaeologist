# Child1（a8nova/child-1）代码考古报告

> 分析对象：仓库 `a8nova_child-1`，唯一提交 `259f517`。全程只读（`git` 只读命令 + 读文件），未执行仓库内任何代码。
> 重要前提：整个仓库只有 **1 个提交**，git 无法给出时间线。本报告第 4 节的“构建顺序”全部来自代码内部证据，统一标注为（推断）。

## 一句话定位

一个“自我改进的编码代理流水线”：LLM worker 在无网络的 Docker 沙箱里给 llama.cpp 的 Hexagon NPU 后端（`ggml/src/ggml-hexagon/`，基线提交 `19cce69`）写单点优化补丁；一个**不含 LLM 的纯代码验证门**在 VM 上编译补丁，通过 Google Device Run 在真实 Galaxy S26 上与基线做配对 A/B 交替测速，按 10 道检查判定 pass/fail；失败记录触发 Supervisor 提出新版“pack”（提示词+技能+工具+路由），再由代码裁判在留出（held-out）模型上让新旧 pack 等预算赛跑决定采纳与否；三个 Fetch.ai uAgents 代理把这一切暴露到 ASI:One 对话里（`README.md:5-10`, `child1/run.py:1-16`, `child1/verify.py:1`）。

**仓库里没有任何一条已验证的加速结果**（无 `gains.jsonl`、`decisions.jsonl`、`verdict.json`、`data/measurements.json`）；唯一入库的实测数字是基线画像 `pack/next/context/profile.md`。

## 仓库概况

| 项 | 值 | 证据 |
|---|---|---|
| 提交数 | 1（`259f517`），无 merge、无其他分支（仅 `main` / `origin/main`） | `git log --all`, `git for-each-ref` |
| 作者 / 提交者 | `a8nova`，author date = committer date = 2026-11-07 16:22:10 -0800（距 16:45 截止约 23 分钟） | `git log --format='%ad %cd'` |
| 编码代理痕迹 | 提交 trailer：`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` + `Claude-Session: https://claude.ai/code/session_01HqWy7SNHZTFfgtPoxkQz1K`（Claude Code 云端会话）。无 `claude/`、`codex/` 分支前缀 | `git log --format=%B` |
| 规模 | 77 文件，+13,786 行 | `git show --stat` |
| 语言 | Python 38 文件 12,003 行；Markdown 21 文件 573 行；Shell 8 文件 244 行；HTML 1 文件 610 行；JSON 168 行；YAML 34 行；C 补丁 107 行 | `git ls-files` + `wc -l` |
| 目录分布 | `child1/` 16 文件 5,287 行；`tests/` 9 文件 3,754 行（占 27%）；`agents/` 9 文件 1,735 行；`console/` 3 文件 1,366 行；`pack/next` 12 文件 636 行；`pack/v0` 11 文件 304 行；`scripts/` 10 文件 488 行；`container/` 3 文件 53 行 | 同上 |
| vendored / 生成 / 数据 | 无 vendored 代码、无模型、无二进制、无运行日志、无状态文件。`.gitignore` 排除了 `*.gguf`、`*.tgz`、`bundles/`、`*.log`、`manuals/`、`devices.json`（`.gitignore:1-12`） | |
| 依赖 | `uagents>=0.25.5`、`openai`、`python-dotenv`（`requirements.txt:1-3`）。`openai` 在代码里**没有任何 import**（`git grep "import openai\|from openai"` 无结果）；所有 LLM 调用用标准库 `urllib`（`child1/llm.py:197-201`） | |
| 仓库外依赖 | llama.cpp@`19cce69`、Qualcomm Hexagon SDK 6.7.0.0 / HEXAGON_Tools 21.0.04、Android NDK r27d、GGUF 权重、Google Device Run（`README.md:97-101`, `scripts/vm_setup_slots.sh:13-14,27`） | |

单人项目，无法做“贡献者分工”拆分。但代码里有“多个构建者并行、按书面契约对接”的痕迹，见第 4 节。

## 架构与数据流

```
 ASI:One 用户
    │ Agent Chat Protocol (uAgents mailbox)
    ▼
 agents/child1_agent.py ──问基线──► agents/benchmarks_agent.py (data/measurements.json, 仓库中缺失)
    │   │  └─发补丁/查 job──────► agents/verifier_agent.py ──► child1.verify.verify()
    │   │ 写 $C1_HOME/requests/*.json (start / rollback)
    │   ▼ 读 status.json / gains.jsonl / decisions.jsonl / runs/*/verdict.json
 ┌──────────────────────── child1/run.py  Loop.pipeline (常驻) ────────────────────────┐
 │ launch ─► sysjudge.run_attempt                                                       │
 │            ├─ worker.run_worker : LLM(llm.py 路由) ⇄ docker 沙箱工具 ─► patch.diff    │
 │            └─ verify.verify                                                         │
 │                 prepare : scope → build(build.py, flock 槽位) → settings → changed  │
 │                 measure : batch.Batcher ─► phone.run_batch ─► gcloud device-run     │
 │                           crash → npu → hash → gain/near_miss → confirm → guards    │
 │ settle : pass → state.advance_base(CAS)+gains.jsonl ; fail → failures.jsonl          │
 │ K 次真实失败 ─► supervisor.propose (vN+1, 仅改 1 个文件)                              │
 │              ─► sysjudge.compare (held-out 模型, 新旧 pack 等预算) ─► decisions.jsonl │
 └──────────────────────────────────────────────────────────────────────────────────────┘
 console/server.py：只读面板（127.0.0.1），唯一写操作是 STOP 文件
```

模块职责（均为提交 `259f517` 引入）：

- **状态层 `child1/state.py`**：`$C1_HOME` 下的全部落盘约定。原子写（`mkstemp`→`fsync`→`os.replace`→目录 `fsync`，`state.py:44-59`）、带锁 JSONL 追加并修补被撕裂的末行（`state.py:86-100`）、pack 版本目录与 `CURRENT` 指针（`state.py:162-222`）、内容哈希（`state.py:225-235`）、每模型“已验证基线”的 compare-and-swap（`state.py:250-261`）。
- **主循环 `child1/run.py`**：`Loop.pipeline` 维持 `C1_WORKERS` 个尝试在飞，任一完成即结算（`run.py:447-511`）；`settle` 以 `outcome.json` 作为“恰好一次”的终点标记（`run.py:298-336`）；`brief()` 把同模型历史尝试与 `ideas.jsonl` 写进下一次 worker 的任务说明（`run.py:220-257`）；`improve()`/`propose()`/`judge()` 负责自我改进（`run.py:573-641`）；`recover()` 负责崩溃恢复（`run.py:514-542`）；`FakeTools` 让整套流程可离线跑（`run.py:678-766`）。
- **裁判 `child1/sysjudge.py`**：`run_attempt`（worker→verify 的唯一管线与唯一结果分类处，`sysjudge.py:196-224`）、`classify_verdict`（pass/fail/infra，`sysjudge.py:178-193`）、`compare`/`_race`/`_lane`/`score`/`decide`（pack 赛跑，`sysjudge.py:267-403`）。
- **worker `child1/worker.py`**：代理循环跑在宿主机，工具跑在容器（`worker.py:1-5`）。`Sandbox.run_args` 给出锁死的 `docker run` 参数（`worker.py:41-53`），`export_patch`+`validate_patch` 在宿主机逐 hunk 校验后才写出 `patch.diff`（`worker.py:94-160`），`FallbackLLM` 做提供方降级（`worker.py:210-263`）。
- **验证门 `child1/verify.py` + `build.py` + `phone.py` + `batch.py`**：见“验证与评测机制”。
- **LLM 层 `child1/llm.py`**：按 pack 的 `routing.yaml` 路由到 Meta / Vertex 上的 Claude / Gemini 三个提供方，全部无状态重放原生条目（`llm.py:1-11, 229-384`），外加提供方健康文件（`llm.py:402-521`）。
- **Supervisor `child1/supervisor.py`**：把 vN 复制成 vN+1 并应用 LLM 给出的**恰好一处**修改，所有限制写在代码里（`supervisor.py:16-18, 73-124, 146-182`）。
- **辅助**：`websearch.py`（宿主机代查网页 + 外泄过滤）、`partners.py`（Muse Spark / SubQ Snap 咨询性调用）、`timing.py` + `dma_timing.patch`（DMA 等待 vs 计算的诊断画像）、`models.py`（train / held_out / exam / spare 模型清单及 sha256，`models.py:36-52`）。
- **Fetch.ai 侧 `agents/`**：三个代理 + `chatkit.py`（脱敏、解析、限流、对等调用）+ `cards.py`（ASI:One 交互卡片）。
- **`console/`**：标准库 HTTP 服务 + 单页 HTML，读 `$C1_HOME`。

模块依赖层次（由 import 得出）：`state`、`llm`、`models`、`build`、`phone` 是叶子；`verify` 依赖 `build, phone`（`verify.py:13`）；`batch` 依赖 `phone, state`（`batch.py:30`）；`worker` 依赖 `llm, websearch`（`worker.py:14-15`）；`supervisor` 依赖 `llm`（`supervisor.py:12`）；`sysjudge` 只静态依赖 `state, models`，其余全部**延迟导入**（`sysjudge.py:58,63,77,95`，注释“Imported late, so one missing part is an infra error, not a crash”，`sysjudge.py:43`）；`run` 依赖 `llm, models, state, sysjudge`（`run.py:34-36`）。

## 实现时间线

### git 能证明的全部

| PT 时间 | commit | 作者 | 内容 | 规模 |
|---|---|---|---|---|
| 2026-11-07 16:22:10 | `259f517` | a8nova（Co-Authored-By: Claude Opus 5.5） | 全部 77 个文件一次性入库 | +13,786 |

**单个 squash 提交意味着：无法从 git 证明有多少代码是在活动期间（约 10:45–16:45 PT）写的。** `README.md:93` 写“the full git history starts on 7 November 2026”，字面属实，但一个提交不构成过程证据。能看到的正反迹象如下，不做超出证据的推测：

- 仓库内所有带日期的字符串都是 2026-11-07：`README.md:12`；`agents/child1_agent.py:537`（示例 `20261107-1`）；`tests/test_worker.py:170`（`20261107T203532-v0-LFM3`，按 run id 的 UTC 格式即 12:35:32 PT，时间不是整数，形似真实 run id，pack 为 `v0`）；`console/server.py:57`（docstring 示例 `20261107T183012`，即 10:30:12 PT，比公布的约 10:45 开场早约 15 分钟——它只是 docstring 里的示例，无法证明是真实运行）；`console/fake_state.py:132` 与 `tests/test_batch.py:439,479`、`tests/test_chat.py:247` 是整点的合成值。
- 代码注释多处引用“之前的运行/之前的实现”，说明入库版本经过了多轮真机反馈迭代（清单见下方“结构性调整”）。这些迭代发生在何时，仓库不记录。
- 仓库外的前置环境确实存在且不在本次提交内：VM 上的 `$HOME/llama.cpp`（“that tree carries uncommitted instrumentation”，`scripts/vm_setup_slots.sh:3-4`；`tests/test_worker.py:319` 还专门断言沙箱源码里没有 `c1_wait` 字样）、Hexagon 工具链 `$HOME/tc`、一份本地的 Qualcomm 手册镜像目录 `research/qualcomm`（`scripts/vm_upload_manuals.sh:4-11`）、预构建的手机端 bundle `child-1/bundles/2d01452d96d0.tgz`（`child1/phone.py:18`）。这些是何时准备的，无法确定。
- 体量：单人 + 编码代理在约 5.6 小时内产出 13.8k 行（其中 3.75k 行测试）。能否做到，仓库本身无法回答。

### 按内部证据重建的构建顺序（全部为推断）

下表没有时间列，因为没有任何时间证据；“规模”是**最终**文件大小，不是当时大小。

| 阶段（推断） | 涉及文件 | 最终规模 | 推断依据 |
|---|---|---|---|
| P0 仓库外前置 | llama.cpp Hexagon 构建环境、Device Run bucket、手机 bundle、手册镜像 | 不在仓库 | `vm_setup_slots.sh:3-4,13-14`；`phone.py:18`；`vm_upload_manuals.sh:4-11` |
| A 第一个代理：NPU Benchmarks | `agents/benchdata.py`、`benchmarks_agent.py`、`tests/test_benchdata.py`、`tests/chat_client.py`、`scripts/deploy.sh` | 69+63+19+36+43 | 它是唯一**不使用** `chatkit` 的代理：自带 `reply()`（`benchmarks_agent.py:30-35`），没有脱敏、限流；测试是裸 `assert` 脚本而非 unittest（`tests/test_benchdata.py:1-19`）。`deploy.sh:4` 的端口顺序 8001→8002→8003 也以它为首 |
| B “契约”下并行搭骨架：循环 / 验证门 / worker 三组 | 循环组 `state.py, run.py, sysjudge.py, tests/test_loop.py`；验证门组 `build.py, phone.py, verify.py, tests/test_verify.py`；worker 组 `llm.py, worker.py, supervisor.py, pack/v0, container/, tests/test_worker.py` | 约 298+815+403 / 146+687+471 / 591+439+182+304+53 | ① 多处提到一份不在仓库里的“contract”：`state.py:3`、`run.py:679`、`sysjudge.py:43`、`verify.py:1`、`build.py:97`、`models.py:1`。② `tests/test_loop.py:654`：“The **other builders'** code with only the outside world faked”。③ 常量重复定义而非共享：`BASE_COMMIT` 在 `state.py:23` 与 `build.py:13`；`EMPTY_MD5` 在 `verify.py:16`、`phone.py:22`、`sysjudge.py:31`；`C1_HOME` 解析在 `build.py:25-26`、`verify.py:256`、`worker.py:165`、`llm.py:405-406`、`partners.py:56-57` 各写一遍。④ 风格分裂：只有验证门的 4 个文件用 `from __future__ import annotations` 和类型标注（`git grep` 结果：`batch.py, build.py, phone.py, verify.py`）。⑤ 各测试文件的运行说明互不相同（`test_loop.py:1`、`test_worker.py:3`、`test_chat.py:3`）。⑥ `pack/v0/routing.yaml:2-16` 三个角色全是 Meta，说明最初只接了 Meta 一家 |
| C 另两个代理 + 共享聊天库 | `agents/chatkit.py, cards.py, verifier_agent.py, child1_agent.py, tests/test_chat.py, agents/readme/*` | 402+116+376+599+700+110 | `verifier_agent.py:83` 注释“there is one phone”、`agents/readme/npu_verifier.md:9-14` 只列 **6** 道检查并写“beats A-versus-A noise”，与最终的 10 道检查、双手机、配对噪声不一致——这两处是较早设计的化石。`verifier_agent.py:123-124,159` 用 `find_spec("child1.verify")` 探测引擎是否已部署，说明代理与引擎是分开交付的 |
| D 真机反馈后的验证门加固 | `verify.py`、`phone.py` 内的 `changed`/`crash`/`guards`/`confirm`、交替顺序、放置判定 | 同上文件内 | 见“结构性调整”1–4 |
| E 多提供方与多 worker 模型 | `llm.py` 的 Vertex/Gemini 分支与 `models:` 列表语法、`run.RaceTools`、`websearch.py` | 182（websearch） | `llm.py:115-116`“A role may name one model …, or several”；`tests/test_worker.py:95` `test_single_model_pack_still_routes`；v0 单模型 vs next 列表 |
| F 吞吐改造：共享手机会话 + 连续流水线 | `batch.py`、`phone.run_batch`、`run.pipeline`、`ideas.jsonl`、`tests/test_batch.py` | 175+489 | `sysjudge.py:47`“Verifies **no longer** hold the phone”；`run.py:9-10`“…it runs inline, **as before**. A "cycle" is **now** one wave” |
| G 诊断画像 → 人写的 `pack/next` | `dma_timing.patch`、`timing.py`、`build.build_timing`、`pack/next/*`、`scripts/vm_upload_manuals.sh`、`scripts/make_human_pack.py` | 107+184+636+22+92 | `profile.md:14-22` 的表格字段（冷/热两轮、按 `n_prefetch` 分组）正是 `timing.py:83-105,161-163` 的输出形状；`timing.py` 是独立 CLI，随后同一补丁被并入批次（`verify.py:263-280`、`phone.py:107-119`） |
| H 运维韧性 | 提供方健康/降级、Gemini 截断 nudge、Vertex token 刷新、重启后重连手机会话、near-miss 与确认拆分、`watchdog.sh`、`tests/test_providers.py` | 338（测试） | `loop.sh:27`“Gemini timed out at 600 s still reading”；`llm.py:271-272`；`llm.py:380`；`verify.py:230-231`“A confirmation submitted **before this split existed** …is finished as the one session it was”（代码在系统带着在飞状态时被改） |
| I 伙伴模型 + 控制台 + 实验脚本 + README | `partners.py`、`tests/test_partners.py`、`console/*`、`scripts/remeasure.py, stack.py` | 531+397+1366+57+110 | `partners.py` 依赖 `ideas.jsonl` 与 profile delta（`partners.py:158-165, 231-242`）；`console/server.py:470` 读取 `partners.jsonl`；二者只能在 F、G 之后 |

D–I 之间只有部分先后可以确定（如“确认拆分”晚于“确认”、“批次内画像”晚于“批次”、“重连批次”晚于“批次”）；其余顺序不定。

**结构性调整（由注释与残留物推断）**

1. **噪声估计从“A 对 A”改为“配对差的稳健离散度”**：`verify.py:159-161` 写明“Comparing A with A across rounds mixes speed states, which made noise read up to 16%, so it is reported but not used”；但 `pack/v0/context/goal.md:11` 与 `agents/readme/npu_verifier.md:14` 仍说“beat the A-vs-A noise”。
2. **运行顺序从 ABAB 改为 AB/BA 反平衡**：`phone.py:67-71`“Plain ABAB would alias with a speed state that flips every run”。
3. **检查从 6 道扩到 10 道**：新增 `changed`（`verify.py:345-350`）、`crash`（`verify.py:372-374`）、`confirm`（`verify.py:415-441`）、`guards`（`verify.py:442-444`）。
4. **确认测量从 1 个 12 轮会话改为 3 个并发会话**（`verify.py:19-21, 227-251`），并加入 near-miss 规则（`verify.py:22-24, 214-217`）。`agents/child1_agent.py:136` 还在找一个仓库里没有任何代码写出的 `confirm_verdict.json`——更早一版“确认结果单独成文件”的残留。
5. **手机占用模型从“每次验证独占手机”改为批次共享会话**：`sysjudge.RealTools._phone` 信号量保留但放宽到 64（`sysjudge.py:47-49`）；`verifier_agent.py:83-84` 仍是单线程池。
6. **主循环从“按周期整批”改为连续流水线 + 后台赛跑线程**（`run.py:3-10, 422-445`）。
7. **worker LLM 从单模型变为列表轮换**，并为裁判赛跑固定分配规则（`llm.py:162-164`；`run.py:81-100`）。
8. **诊断画像从独立会话（`timing.py`）并入验证批次的尾部**（`phone.py:92-95`“Those run after DONE, so they cannot heat the phone before a timed run”）。
9. 没有发现“建了又删”的模块（单提交也看不到删除）；`console/server.py:412-418` 的 `humanize` 里有 pack 中不存在的工具名（`list_dir`、`replace`、`build`、`compile`、`submit`），可能是泛化写法或旧工具名残留，无法判定。

**功能模块上线顺序（推断）**：NPU Benchmarks 代理 → 状态/循环/裁判骨架（带 FakeTools）+ 验证门（6 检查）+ worker 沙箱与 pack/v0（Meta 单模型）→ Verifier / child-1 代理与卡片 → 验证门加固（反平衡、配对噪声、changed/crash/guards/confirm）→ Vertex Claude + Gemini + web_search → 批次会话与连续流水线、ideas 台账 → DMA 画像、手册、disassemble、pack/next → 健康/降级/重连/near-miss → partners、console、remeasure/stack 脚本、README。

### 两代 pack 的逐文件对比

| 文件 | v0 → next | 学到/改了什么 |
|---|---|---|
| `routing.yaml` | 改 | worker 从单一 `meta/muse-wonder-1.0` 变为列表 `[meta/muse-wonder-1.0, gemini/gemini-4-argon]` 并加 `thinking_level: high`；supervisor 从 `meta/muse-wonder-1.0` 换成 `vertex_anthropic/claude-opus-5-5`（`pack/v0/routing.yaml:2-11` vs `pack/next/routing.yaml:3-13`）；`fast` 不变（`muse-spark-1.3`） |
| `context/hardware.md` | 8 行 → 42 行，重写 | v0 是 6 条经验口诀；next 改为从 V81 HVX/core/HMX 手册摘要的事实，并纠正了 v0 的说法：VTCM 不被缓存，“`:nt` hints and L2FETCH do nothing for data already in VTCM”（`pack/next/context/hardware.md:27-28`，对比 `pack/v0/context/hardware.md:5,7`）；新增“移动 qf32→sf 转换会改舍入、改输出哈希、导致验证失败”（`hardware.md:21-22`） |
| `context/profile.md` | **新增** 34 行 | 真机画像：LFM3-1.7B Q4_0 约 41 tok/s（持续）/ 50 tok/s（冷）；每 token 约 445 个 HTP op；matmul 占 NPU 时间约 84%；`hvx_mv_2d_tiled` 线程时间 65.9%–69.5% 花在 `dma_queue_pop` 等待，29.6%–33.2% 在 `vec_dot_32x1`；结论“a faster `vec_dot` alone mostly turns into more waiting”（`profile.md:5-6, 19-20, 30-31`） |
| `context/worker_system.md` | +13 行 | 新增 Tools 小节：先查手册、动手前先 `disassemble`、“a patch the compiler already optimized builds a byte-identical library and fails”（`worker_system.md:21-32`）——直接对应验证门的 `changed` 检查 |
| `skills/method.md` | +4 行 | “Before step 4, disassemble…The measured profile says most matmul time is DMA wait, so a change to math alone needs an argument”（`method.md:11-13`） |
| `tools/tools.json` | 32 → 136 行 | 新增 `disassemble` 工具；`read_file`/`grep` 描述加上 `/manuals`。文件格式从手排版变成 `indent=1` 的机器序列化且无结尾换行，形似由脚本重写（推断） |
| `tools/sandbox_tools.py` | 134 → 275 行 | 新增 `disassemble`：用真实编译命令加 `-flto` 编全部 HTP 文件并按真实链接参数链接出 `libggml-htp-v81.so`，按源码树哈希缓存，再 `hexagon-llvm-objdump`（`sandbox_tools.py:26-30, 161-178, 206-257`）；`resolve` 允许只读访问 `/manuals`（`:37-47`）；grep 行截断（`:65-66`） |
| `goal.md`、`code-map.md`、`supervisor_system.md`、`skills/dma-vtcm.md`、`skills/hvx-kernels.md` | 相同 | — |

**`pack/next` 是人工（操作者）产物，不是代理自己生成的**，证据有三：

1. `scripts/make_human_pack.py:2-6` 的 docstring：“Create the next pack version from CURRENT plus the **human-written** changes in pack/next”；它生成的 `CHANGE.md` 写“Created by a human operator, not by the supervisor. It has not been raced or adopted.”（`make_human_pack.py:79-82`）。
2. 结构上不可能是 Supervisor 的提案：Supervisor 每次只能改**一个**文件（`supervisor.py:120-124`），且不得改 worker 模型列表（`supervisor.py:175-176`）；而 v0→next 改了 6 个文件、新增 1 个文件，并改了 worker 模型列表。
3. 脚本用 `git merge-file` 把 v0→next 的差异三方合并到线上 `CURRENT` 上，以保留 Supervisor 此前可能做过的修改（`make_human_pack.py:65-70`），且“Never changes CURRENT, decisions.jsonl or pending.json”（`:5-6`）——人工 pack 也要经赛跑才上线。

仓库里**不存在任何 Supervisor 生成的 pack**（`v1…` 只会存在于 VM 的 `$C1_HOME/pack/`）。新装系统启动时播种的是 `pack/v0`（`state.py:24, 200-222`）。

## 工程亮点

### 1. 针对“同一份代码有两个速度态”的配对测速统计

- **是什么**：手机上同一代码会在约 41 和约 50 tok/s 两个状态间跳（`pack/v0/context/goal.md:10`）。对策是三层：(a) 每轮 A、B 紧邻运行，且按轮 AB/BA 反平衡（`phone.py:67-71`）；(b) 增益取“每对 (B−A)/A 百分比”的中位数，噪声取配对差的 MAD 稳健 σ 的 2 倍标准误，并设 0.5% 下限；(c) 丢弃每个会话的冷启动首轮。
- **为什么难**：非配对比较会把速度态差异（约 20%）当成增益或噪声；ABAB 固定顺序会与“每次运行翻转一次”的状态混叠。
- **证据**（`child1/verify.py:145-153`）：

```python
def _gain_stats(diffs, a, b, sessions=1):
    gain = statistics.median(diffs)
    med = statistics.median(a)
    split = abs(statistics.median(a[0::2]) - statistics.median(a[1::2])) / med * 100
    sigma = 1.4826 * statistics.median(abs(d - gain) for d in diffs)
    noise = max(NOISE_FLOOR_PCT, 2 * sigma / math.sqrt(len(diffs)))
```

  通过条件是 `gain_pct > noise_pct`（`verify.py:412`）。首测 6 轮（`sysjudge.py:46`），丢首轮后 5 对。测试 `test_speed_states_cannot_fake_a_gain`、`test_consistent_paired_gain_passes_across_speed_states`（`tests/test_verify.py:131-146`）专门覆盖这一点。提交 `259f517`。

### 2. “候选→确认”两段式，确认拆到多台手机并只合并配对差

- **是什么**：首测通过只算候选；再做 `CONFIRM_ROUNDS=12` 轮确认，拆成 `CONFIRM_SPLIT=3` 个并发会话（各 4 轮，丢首轮后共 9 对），尽量落在不同机身上，然后**只把会话内的配对差**汇总（`verify.py:165-177, 227-251`）。首测只差一点的补丁（增益为正且 > 0.4×噪声、且 guards 通过）走 near-miss 通道，由确认数据**单独**裁决（`verify.py:402-413`）。
- **为什么巧**：跨会话/跨机身的绝对速度差永远不进入任何一个差值；确认会话之间哈希也必须一致（`verify.py:433-436`）。
- 调度侧保证同一补丁的 `s0/s1/s2` 分散到不同设备（`batch.py:121-122`），且确认最多占一半会话槽以免饿死首测（`batch.py:44-45, 112-113`）。提交 `259f517`。

### 3. 验证门“失败即关闭”，并把“没证据”与“补丁不好”严格分开

- **是什么**：`_Gate` 按序记录检查，遇错即停，任何异常走 `fail_closed`（`verify.py:288-308`）。其上 `sysjudge.classify_verdict` 用**白名单**把结果分成 pass / fail / infra：只有 `scope, settings, gain, changed, crash, guards, confirm` 算补丁的错（`sysjudge.py:34`）；构建失败只有在 `git apply`/`ninja` 报编译错且不含磁盘/内存类字样时才算证据（`sysjudge.py:155-160`）；`npu` 失败只有在速度已测到时才算真 CPU 回退（`sysjudge.py:169-170`）；`hash` 失败只有在 A 侧哈希稳定时才算（`sysjudge.py:171-174`）；pass 必须有有限数值、正增益且所有检查为真（`sysjudge.py:186-193`）。
- **为什么重要**：infra 不计入“K 次失败触发改 pack”（`run.py:178-182`），赛跑里 infra 的时间不向 pack 计费（`sysjudge.py:295-300`）——否则 API 欠费、手机掉线都会被当成 pack 变差的证据。
- 具体检查中有两个少见的：**`changed`** 比较补丁前后 `.so` 的字节，完全相同就判“编译器已经做了或代码根本不跑”（`verify.py:345-350`）；**`npu` 放置证明**解析 `GGML_SCHED_DEBUG=2` 的调度器日志，要求全层 offload、无被拒 op、无未识别行，唯一允许留在 CPU 的节点是 `token_embd.weight` 的 `GET_ROWS`（`phone.py:289-300, 339-352`）。提交 `259f517`。

### 4. 批次化手机会话：一次会话、一份 A、多个补丁，结果仍是“单补丁形状”

- **是什么**：`Batcher.pair()` 返回一个与 `phone.run_pair` 同签名的可调用对象，`verify` 完全不用改（`batch.py:68-89`；`verify.py:451-458`）。同 `(pool, model, A 库路径, 轮数, 确认 lane)` 的请求合并进一个 Device Run 会话（`batch.py:74`）；每个 B 都有自己紧邻的 A 运行，补丁顺序逐轮轮转（`phone.py:74-85`）。
- **发车条件**：满 `C1_BATCH_MAX`，或同池同模型已无补丁还在预检阶段，或最老请求等了 `C1_BATCH_WAIT_S`（`batch.py:96-99`）。
- **隔离**：训练共享池 `train`，每场裁判赛跑自成一池，held-out 运行不与训练混在同一会话（`sysjudge.py:66-74`）。
- **手机端脚本的防护**：崩溃的补丁被列入 `DEAD` 不再运行，休眠 15 s 让 NPU 恢复，基线失败则重试一次（`phone.py:179-193`）；每个变体在设备上重算 `.so` 的 md5 与构建产物核对（`phone.py:136, 450-453`）；诊断画像运行排在 `DONE` 之后（`phone.py:194-197`）。提交 `259f517`。

### 5. 崩溃安全与“重启后接回已提交的手机会话”

- **是什么**：所有决定性状态都在文件里；`settle` 幂等（`run.py:301-302, 311-312, 319`）；基线前移是 CAS，落败者标 `superseded` 并在新基线上免 worker 重验一次（`run.py:313-317, 401-420`）；提案在裁决写入前一直留在 `pending.json`（`run.py:573-581, 620-621`）。
- **更进一步**：预检结束写 `prephone.json`（`verify.py:355-356`），会话提交后写 `phone_batch.json` / `phone/session.txt`（`phone.py:424, 592-597`）；重启后 `resumable()` 识别这些文件（`run.py:544-552`），`phone.reattach` 直接 `gcloud … sessions wait` 那个已提交的会话并取回结果（`phone.py:481-496, 631-644`），不重编译、不重跑手机。
- **配套**：`scripts/loop.sh:9-15` 直接 `SIGKILL` 循环并清理孤儿 `ninja`、`sessions wait` 和 `c1-*` 容器；`scripts/watchdog.sh:3-5` 由 cron 拉起。测试用 `SimulatedCrash(BaseException)` 在各个点模拟被杀（`tests/test_loop.py:24-25, 411-531`；`tests/test_batch.py:433-489`）。提交 `259f517`。

### 6. 让 pack 赛跑“公平”的一组约束

- 新旧 pack 的第 n 次尝试拿到同一个 worker LLM：`RaceTools` 按尝试目录名 `a{n}` 写 `assignment.json`（`run.py:81-100`），车道编号 `a{k*lanes+lane}` 保证两边索引一致（`sysjudge.py:267-270, 293`）。
- 赛跑中关闭提供方降级，否则“某家 API 挂了”会变成两个 pack 之间的模型差异（`run.py:67-71`；`worker.py:247-248`）。
- `web_search` 工具由宿主机定义，pack 不能自带（`worker.py:278-282`）；Supervisor 不得改 worker 模型列表（`supervisor.py:175-176`）。
- 判定是词典序：先比“到首个已验证增益的分钟数”（没有增益按满预算计，`sysjudge.py:312-319`），超过 10% 才算快/慢；打平再比每次尝试胜率，差 0.05 以上才采纳（`sysjudge.py:25-26, 327-342`）；新 pack 零增益直接拒（`:332-333`）；内容哈希相同直接拒（`:370-371`）；赛跑期间基线被动过则拒（`:398-399`）；模型集合与 TRAIN/EXAM 有交集则拒（`:373-376`）。
- 信息隔离：held-out 运行放 `judge/<id>/` 不进 `runs/`（`sysjudge.py:379-381`）；Supervisor 只拿到本 pack 的真实失败和一行不含分数的裁决（`run.py:593-606`）；`ideas.jsonl` 只有训练读写（`run.py:367-368`）。采纳后若新 pack 累计 K 次失败且无增益，会先与前一版赛一场“回滚赛”（`run.py:194-205, 630-637`）。提交 `259f517`。

### 7. 沙箱边界与宿主机代查网页的外泄过滤

- **容器**：`--network none --cap-drop ALL --security-opt no-new-privileges --pids-limit 1024 --memory 8g --cpus 4`，工具链与 pack 工具只读挂载（`worker.py:45-53`）；镜像里只有 `git archive` 出来的基线源码、生成头文件和改写过路径的 `compile_db.json`（`container/build.sh:10-13`；`container/Dockerfile:8-15`）。
- **唯一出口**：`patch.diff`，由宿主机用逐 hunk 解析器校验路径范围后才写出（`worker.py:94-139`）；验证门里还有第二个独立实现的解析器再查一遍，并拒绝符号链接/子模块/二进制、非 C/C++ 后缀（`verify.py:45-124`）；另有锁定设置检查，补丁行不得触碰 `opt_*` 默认值、`getenv/setenv`、`GGML_HEXAGON_*`、功耗/DCVS（`verify.py:36-42, 127-134`）。
- **web_search**：沙箱没有网络，查询由宿主机经 Gemini grounding 代发；发出前检查密钥形态、run/session id、内部路径和名称、**held-out/exam 模型名**、代码形态，以及与当前补丁改动行的 4-gram 重合（`websearch.py:38-43, 72-98`）；结果用 `<untrusted_web_results>` 包裹并防止模型伪造闭合标签（`websearch.py:145-152`）。测试 `test_refuses_what_must_not_leave` 列了 18 个用例（`tests/test_worker.py:164-192`）。提交 `259f517`。

### 附：不改协议的片上画像（诊断用，不属于判定链路）

`child1/dma_timing.patch` 在 `hvx_mv_2d_tiled` 的 `dma_queue_pop` 与 `vec_dot_32x1` 两侧取 `hex_get_cycles()`，按线程累加，再由 `c1_timing_collect` **覆盖该 op 的 8 个 PMU 字段**（wait, math, total, tiles, first_wait, stalled, n_prefetch, threads），于是宿主侧已有的 `GGML_HEXAGON_PROFILE=2 -v` 输出通道就把数据带了出来（`dma_timing.patch:40-61, 76-93`；`timing.py:8-10`）。与 worker 补丁同改 `matmul-ops.c` 时用 `git apply --3way` 合并（`build.py:68-71, 136-138`）。画像结果只进训练 brief，任何检查都不读它（`verify.py:370-371`；`run.py:125-136`）。

## 验证与评测机制

**10 道检查的实际顺序**（`verify.py:311-448`）：

| # | 检查 | 机制 | 位置 |
|---|---|---|---|
| 1 | `scope` | diff 只碰 `ggml/src/ggml-hexagon/` 下 `.c/.h/.cpp/.hpp/.inc` | `verify.py:110-124` |
| 2 | `build` | 在 flock 保护的槽位里 `git reset --hard 19cce69` → 依次 apply 已采纳补丁 + 本补丁 → `ninja htp-v81 ggml-hexagon`，15 分钟超时 | `build.py:29-81, 96-108` |
| 3 | `settings` | `phone.SETTINGS == verify.LOCKED`（两份独立拷贝）且补丁行不命中 `LOCKED_LINE` | `verify.py:30-42, 127-134` |
| 4 | `changed` | B 的 `.so` 与按同一管线构建并按内容缓存的 A 字节不同 | `verify.py:341-350`；`build.py:111-125` |
| 5 | `crash` | B 崩溃而配对的 A 全部正常 | `phone.py:282-286`；`verify.py:372-374` |
| 6 | `npu` | 结果完整、速度为正、调度器日志证明全在 HTP | `verify.py:377-390`；`phone.py:339-352` |
| 7 | `hash` | 所有 A、B 运行输出文本的 md5 相同且非空串哈希 | `verify.py:392-398` |
| 8 | `gain`（或 `near_miss`） | 配对中位增益 > 噪声 | `verify.py:400-413` |
| 9 | `confirm` | 12 轮、3 会话、汇总配对差后仍 > 噪声 | `verify.py:415-441` |
| 10 | `guards` | prefill tok/s 与 TTFT 的劣化不超过各自噪声；VmHWM 峰值增长 ≤ 2% | `verify.py:190-211` |

**测量设置**：`llama-completion -dev HTP0 -ngl 99 -c 4096 -t 8 --temp 0 --seed 42 -n 148`，单一固定提示词（`phone.py:25-34, 97-98`）；guard 指标来自把提示词重复 40 遍的 1-token 运行（`phone.py:126, 171-173`）；内存取 `/proc/<pid>/status` 的 `VmHWM`，每 0.2 s 轮询（`phone.py:157-163`）。

**热与方差控制的实际情况**：每次计时运行前记录 `dumpsys thermalservice`，解析成 `temp_c`（优先 NPU/cDSP 传感器，其次 skin，再次 CPU，`phone.py:154, 202-220`），但**没有任何检查读取温度**——它只是证据（控制台逐轮展示，`console/server.py:247`）。方差靠的是配对、反平衡、丢冷启动轮、0.5% 噪声下限、二次确认；除崩溃后 `sleep 15` 外没有冷却等待。

**事后复测脚本**：`scripts/remeasure.py` 把若干已完成 run 的现成 `.so` 放进一个共享会话，用更多轮（默认 12）和同一套 `check_gain`/`check_guards` 重算，结果写到 `$C1_HOME/remeasure/<stamp>/summary.json`，不改任何裁决（`remeasure.py:1-5, 39-53`）。`scripts/stack.py` 把多个补丁 `git apply --3way` 叠成一个合并补丁再单独测（`stack.py:34-54, 95-105`）。两者都写死了模型 `LFM3-1.7B-QAD-Q4_0` 并要求恰好一个缓存的基线构建（`remeasure.py:15, 34-36`；`stack.py:18, 84-88`）。

**测试**：7 个 unittest 文件共 292 个测试函数（`grep -cE '(async )?def test_'`：`test_loop` 65、`test_chat` 63、`test_verify` 59、`test_worker` 40、`test_partners` 28、`test_batch` 21、`test_providers` 16），外加一个裸 assert 脚本 `test_benchdata.py`。手机、编译、LLM、Agentverse 对端全部是假的（`README.md:125-126`）。例外：`tests/test_worker.py:292-293` 的 `Container` 类需要 Docker 和沙箱镜像（即只能在 VM 上跑，含 `test_lockdown` 验证断网、无密钥、工具链只读）；`tests/test_partners.py:373-394` 的 `Smoke` 需 `C1_PARTNER_SMOKE=1` 和真密钥。**我没有运行测试**，通过与否未验证。

**入库的结果物**：无。`.gitignore` 没有排除 `data/`，但 `data/measurements.json` 不在仓库（`README.md:110` 明说“not included”）。可从仓库“复现”的数字只有 `profile.md` 里的文字，以及注释里的 `phone.py:291-292`（“11033 HTP0 nodes, 34 CPU nodes across 17 graphs”）。`tests/test_benchdata.py:8` 的 `40.6 tok/s, 39–42, 30 runs` 是测试夹具，是否等于真实测量无法确认。

**记录在案的具体优化成果**：仓库中**没有**任何“哪个 kernel、提速多少”的记录。能确定的只有目标与环境：SoC 为 SM8850 / Snapdragon 8 Elite Gen 5、Hexagon V81（`goal.md:3`；`hardware.md:1`）；设备 `m1q-36`（Galaxy S26）与 `m2q-36`（S26+）（`loop.sh:21`）；训练模型 LFM3-1.7B Q4_0，默认 held-out 为 `Qwen3-1.7B-Q4_0`（`models.py:37-42`；`loop.sh:28`）；热点是 `hvx_mv_2d_tiled` / `tiled_vec_dot_q4_0_32x1`（`code-map.md:8-9`）。画像自身的结论对“只优化计算”的补丁是悲观的（`profile.md:30-31`），并注明融合路径 `hvx_mm_nx_2d_tiled`（约 34% NPU 时间）尚未测（`profile.md:32-34`）。

## 赞助商工具的真实用法

| 赞助商 | 真实调用 | 证据 |
|---|---|---|
| **Fetch.ai** | 三个 `uagents.Agent(..., mailbox=True, publish_agent_details=True)`，`Protocol(spec=chat_protocol_spec)`，`agent.include(protocol, publish_manifest=True)`；消息用 `ChatMessage/TextContent/EndSessionContent/ChatAcknowledgement`。ASI:One 交互卡片通过 `MetadataContent` 携带 `card_protocol_version="1"`、`requires_card_interaction`、`card_kind`（form/review/detail/carousel/custom）、`card_payload`（≤64 KiB，先脱敏），无效则退回纯文本。代理间用 `TextContent` 里的 JSON 加 `request_id` 做关联。部署脚本用 `uagents_core.identity.Identity.from_seed` 推导地址，避免种子进 argv | `agents/benchmarks_agent.py:20-27,60`；`verifier_agent.py:73-80`；`child1_agent.py:66-73`；`cards.py:8,71-105`；`child1_agent.py:418-426`；`scripts/deploy.sh:28-35` |
| **Meta** | `POST https://api.meta.ai/v1/responses`，`Authorization: Bearer $META_API_KEY`；请求体 `model, input, store:false, include:["reasoning.encrypted_content"], reasoning.effort, max_output_tokens, instructions, tools`。模型：`muse-wonder-1.0`（v0 的 worker 与 supervisor、next 的 worker 之一）、`muse-spark-1.3`（`fast` 角色） | `llm.py:26, 231-257`；`pack/v0/routing.yaml:2-16` |
| **Google DeepMind** | Gemini Interactions API：`POST https://generativelanguage.googleapis.com/v1beta/interactions`，头 `x-goog-api-key`；`gemini-4-argon` 作 worker（仅 `pack/next`），`generation_config.thinking_level: high`。web_search 用 `gemini-3.8-flash` + `tools:[{"type":"google_search"}]`，头 `Api-Revision: 2026-05-20` | `llm.py:27, 351-384`；`pack/next/routing.yaml:4-6`；`websearch.py:16-17, 121-142` |
| **Subquadratic** | `POST https://api.subq.ai/v1/systemone`，`model: "subq-snap-1.1"`，请求体 `{model, state, questions}`，问题类型 `noul`（概率）和 `choice`（带 `criteria`）。接入点一：Supervisor 的失败归类摘要 `failure_digest`（设了 `SUBQ_API_KEY` 才调，代码能确定的类别不问模型）——**已接线**。接入点二：worker 收尾前的“是否重复已失败思路”提示 `snap_similar`——**默认不生效**（见下节） | `partners.py:25-26, 247-268, 289-323, 398-458`；`supervisor.py:137-143, 165` |
| **MongoDB** | 未使用（`git grep -i mongo` 无结果） | |
| 非赞助商 | Anthropic Claude（`claude-opus-5-5`）经 Vertex `rawPredict`，带滚动 `cache_control` 断点，作 `pack/next` 的 Supervisor；Google Cloud Device Run（`gcloud beta device-run sessions submit android-executable … --async` / `sessions wait`）、GCS、GCE | `llm.py:299-346`；`pack/next/routing.yaml:8-13`；`phone.py:382-385, 439-440` |

`.env.example:3` 有 `ASI_ONE_API_KEY`，但代码里没有任何对 ASI:One API 的调用（只出现在脱敏名单 `llm.py:34`）。child-1 代理本身**不含 LLM**，意图识别是正则（`child1_agent.py:82-117`）。

## 与宣称不符 / 捷径 / 薄弱处

1. **“prove each gain on a real phone”没有入库证据**。仓库里没有一条已验证增益、没有采纳/拒绝记录、没有 verdict、没有测量数据文件。README 自己很克制（“`proof` … if any”，`README.md:47`；“Results are reported only from measurements on file”，`:134`），但读者无法从仓库判断系统是否产出过哪怕一个通过的补丁。
2. **单一 squash 提交**，“活动期间完成”无法由 git 证明（见第 4 节）。
3. **两个伙伴模型用途只接了一半**。`README.md:84` 说 Muse Spark 用于“short tried-idea summaries”，`:86` 说 SubQ Snap 用于“repeat-idea checks”。实际：`partners.summarize_attempt` 与 `merge_idea` 在非测试代码里**没有调用者**（`git grep` 仅见定义，`partners.py:186, 231`）；`run.record_idea` 写 `ideas.jsonl` 时直接用 worker 自己的最后一段文字（`run.py:367-381`）。repeat-idea 提示需要 `assignment.json` 里 `partner_hint: true`（`worker.py:285-290`），而唯一写该文件的 `write_assignment` 不写这个字段（`run.py:67-71`）。只有 Supervisor 的失败摘要是真接上的。控制台却有“What it learned · ✦ Muse Spark”和“Snap repeat-idea checks”面板（`console/index.html:183, 193`），在真实状态下它们只能显示规则回退结果。
4. **“失败变成 pack 的版本化修改”的唯一入库实例是人写的**。`pack/next` 由人工编写（见第 4 节）；Supervisor 是否产出过被采纳的 pack 未知。
5. **“Claude … as a worker in some packs”**（`README.md:87`）：仓库里两个 pack 的 worker 都没有 Claude。
6. **文档与代码的陈旧不一致**：`agents/readme/npu_verifier.md:9-14` 列 6 道检查、写 A-versus-A 噪声，而代码是 10 道检查、配对噪声；`goal.md:11` 同样写 A-vs-A；`child1_agent.py:136` 引用无人写出的 `confirm_verdict.json`；`verifier_agent.py:83` 注释“one phone”。
7. **输出一致性只在一个提示词、148 个 token、`seed 42` 上证明**（`phone.py:25-34`）。README 承认“The gate measures speed and output identity, not code quality”（`README.md:133`）。锁定设置是正则黑名单（`verify.py:36-42`），原则上可以被间接写法绕过。
8. **温度只记录、不参与判定**；没有等待降温的控制（上一节）。
9. **Verifier 代理与主循环走的不是同一条手机路径**：代理直接调用 `verify(...)`，默认 `pair=phone.run_pair`（单补丁单会话、默认设备 `m1q-36`，无批次、无画像）（`verifier_agent.py:195-196`；`verify.py:458`；`phone.py:16`）。检查逻辑相同，调度不同。`verify demo good` 依赖 VM 上已有一个通过的 run，否则回答“no patch”（`verifier_agent.py:131-150, 162-163`）。
10. **补丁在 VM 宿主机上编译而非容器内**（`README.md:130-131` 自述）；自定义补丁限已批准发送者（`verifier_agent.py:127-128, 156-157`）。
11. **新克隆无法直接部署**：`deploy.sh:10` 打包 `data` 目录，但仓库没有 `data/`，在 `set -euo pipefail` 下 `tar` 会失败，需先自建（`README.md:110` 有提示）。
12. **小的工程债**：`loop.sh:19-28` 与 `watchdog.sh:16-25` 是同一段环境变量的复制粘贴；`requirements.txt:2` 的 `openai` 未被使用；`sysjudge.RealTools._phone` 信号量是放宽到 64 的遗留物（`sysjudge.py:47-49`）；`console/server.py:412-418` 含不存在的工具名。
13. **控制台的假数据是明示的**：`--fake` 才生成（`console/server.py:604-608`），`fake_state.py:1` 写“Every number here is invented”，并落一个 `FAKE` 标记文件（`:24`），页面据此显示横幅“FAKE DATA: every number on this page is invented”（`console/index.html:148, 260`）。真实模式下面板内容全部来自 `$C1_HOME` 文件与 `pgrep`（`server.py:174-228`）——这一点做得诚实。
14. 没有发现入库的密钥或凭据；`.env.example` 全为空值，GCP 项目/桶/VM 全走环境变量（`phone.py:15-17`；`llm.py:29`）。对外消息有较激进的脱敏（IP、路径、bucket、序列号、≥32 位十六进制等，`chatkit.py:37-76`）。

## 可借鉴的做法

1. **先写一份接口契约和一套“假工具”，再并行造模块。** `FakeTools`（`run.py:678-766`）用 pack 里的 `fake.json` 决定行为、用虚拟时间计费，使“失败→提案→赛跑→采纳→回滚”全流程在几秒内可测（`tests/test_loop.py:631-643`）；`sysjudge.RealTools` 延迟导入真实模块，缺一个也只是 infra。这是单人带多个编码代理并行推进的可行骨架。
2. **把“裁判”做成没有 LLM 的代码，并让它失败即关闭。** 被评估的代理看不到、改不了裁判；每个异常默认“不通过”或“没数据”，而不是“通过”（`verify.py:304-308`；`sysjudge.py:178-193`）。
3. **在噪声大的真实硬件上，只相信配对差。** 反平衡顺序 + 配对百分比中位数 + MAD 标准误 + 丢冷启动轮 + 独立二次确认，是一套可以直接搬到任何 A/B 性能测量上的配方（`phone.py:67-85`；`verify.py:137-177`）。
4. **严格区分“被测对象的失败”和“基础设施的失败”，并用白名单实现。** 只有前者能作为改进提示词的证据或计入赛跑成绩（`sysjudge.py:33-39`；`run.py:178-182`）。
5. **自我改进的对比要控制变量。** 同一尝试序号用同一模型、赛跑中禁用降级、工具集由宿主机固定、每次只许改一个文件、内容哈希相同直接拒、设采纳边际、在没见过的模型上比（`run.py:81-100`；`supervisor.py:120-124, 175-176`；`sysjudge.py:327-342, 370-376`）。
6. **给代理“看清现实”的工具，而不是更多口诀。** v0→next 的全部改动都是这个方向：真机画像（时间到底花在哪）、厂商手册可 grep、`disassemble` 看编译器实际产物——直接针对“补丁编译后字节不变”和“只优化计算但瓶颈在 DMA 等待”这两类失败（`pack/next/context/profile.md`；`pack/next/tools/sandbox_tools.py:206-257`）。
7. **长耗时外部作业要可重连。** 提交后立刻把会话 id 和清单落盘，重启后去“等同一个会话”而不是重跑（`phone.py:592-597, 481-496`；`run.py:544-565`）。
