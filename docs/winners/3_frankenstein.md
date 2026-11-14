# Frankenstein（第 3 名）代码考古报告

仓库：`KarthikSubramanian07/Frankenstein`，分析对象为本地克隆的全部 refs（`main`、`site/agent-ready`、一个 dependabot 分支、tag `v0-foundation`）。所有时间为太平洋时间（PT，UTC-8）。只读分析，未执行仓库内任何代码；统计数字由 `git` 只读命令和对已提交 JSON/JSONL 的离线解析得出。

---

## 一句话定位

一条"匹配式反编译（matching decompilation）"流水线：团队自己用固定版本的 devkitARM GCC 把开源的 GBADoom 编译成 ROM/ELF，按符号切成 568 个匿名函数的反汇编；Meta 的 Muse Spark / Muse Wonder 以工具调用循环为每个函数写 C，一个"裁判"（referee）在同一编译器、同一 flags 下编译候选并逐指令比对字节（重定位处比对匿名符号而非地址），只有 100% 相同才算数；通过的函数被"拼接"回原 ROM 并校验 SHA-1。到 16:08 PT 冻结时共 235/568 个函数（占代码字节 8.39%）通过（`crew/exports/union/UNION.json`，commit `b805d42`）。

它**不是**从一个源码已丢失的卡带出发：函数边界、数据符号、重定位信息都来自团队自己那次带符号的构建（`lab/split.py:120-131`、`lab/referee/core.py:144-161`）；它是用"有答案的开源游戏"模拟"源码丢失"的场景，以便每个答案都可被验证。

---

## 仓库概况

**提交**：全 refs 共 467 个（`git rev-list --all --count`）。其中 2 个 merge（PR #5 `228d47f`、PR #12 `ea2fbaf`），4 个 dependabot。

| 作者 | 提交数 | 负责范围（来自 `README.md` 架构表与提交前缀） |
|---|---|---|
| Karthik Subramanian | 189（186 + 3 个经 GitHub 提交） | Lane B `crew/`（Digger/Checker/Snap/库/并行调度）、`site/`、`tools/`、CI、基础骨架 |
| eddyz（Eddy Zhao） | 123 | Lane A `lab/`（构建/切分/裁判/lint/rebuild/patch、ASI:One agents、memory probe、影片） |
| enzo-emami | 101 | Lane D `creature/`（mGBA tap、bridge、手机播放页）；其中 66/99 个非空提交只改 `.md`，94 个是"单文件提交" |
| Aidenn8 / Aiden Huang | 47 + 3 | Lane C `stage/`（事件流驱动的现场展示页） |
| dependabot[bot] | 4 | 依赖升级 |

**时间分布**（作者时间；467 个提交里只有 23 个作者时间≠提交时间，差值为秒级）：

| 日期 | 提交数 |
|---|---|
| 11-07（比赛日） | 442 |
| 11-08 | 18 |
| 11-09 | 4（全部在未合并的 `site/agent-ready` 分支） |
| 11-10 | 2 |
| 11-13 | 1（dependabot 分支） |

比赛日每小时：10 时 7｜11 时 44｜12 时 118｜13 时 89｜14 时 92｜15 时 56｜16 时 36。17:00 之后到午夜为 **0**。16:45 之后有 7 个（见时间线）。

**规模**：`HEAD` 共 3,441 个文件，其中 `lab/out/` 2,080 个、`crew/exports/` 822 个，即约 84% 是生成物/数据（反汇编、ctx 头、裁判目标 JSON、运行导出）。按字节：`lab` 19.5 MB（3 个 1.4 MB 的 `.gba` + 反汇编）、`crew` 7.7 MB（多为导出事件流）。

去掉生成物、锁文件、二进制后的自写文本行数（逐文件 `wc -l` 汇总）：

| 目录 | 行数 | 主要语言 |
|---|---|---|
| `crew/` | 11,645 | Python 10,414 行（56 个文件，含 19 个测试文件） |
| `lab/` | 约 6,000（另有 6,920 行 JSON 数据） | Python 4,373、TSX 331（影片） |
| `stage/` | 4,578 | TypeScript 2,419、mjs 787、CSS 699 |
| `creature/` | 5,043 | JS 1,213、Python 1,060、mjs 400、md 1,078 |
| `site/` | 2,565 | HTML/CSS/JS |
| `contracts/` | 2,965 | JSON schema 2,034、Python 635 |
| `tools/` | 1,649 | Python 1,232 |
| `docs/` | 3,600 | Markdown（含赛前写好的"kit"） |

**分支**：`main`（HEAD `ea2fbaf`，11-10）；`site/agent-ready`（`cfa335c`，11-09，4 个提交，未并入 main）；`dependabot/npm_and_yarn/lab/film/...`（`b6aee00`，11-13）。tag `v0-foundation` 指向 `7662551`（10:57:59）。

**编码代理的证据**：
- Claude Code：`CLAUDE.md` 标题为"context for every Claude Code session in this repo"；`.claude/settings.json` 配了 `UserPromptSubmit` hook 调 `tools/hackclock.py` 把当前赛程阶段注入每次提示；`docs/LANE_0_BOOTSTRAP.md`、`docs/LANE_A_LAB.md` 等每个文件都写着"Paste everything below the line into Claude Code as your first message"。
- Cursor：17 个提交带 `Co-authored-by: Cursor <cursoragent@cursor.com>`，全部是 Karthik 在 14:39–15:58 的提交（如 `6d01e86`、`43c8b9a`、`07b8190`）；`lab/HANDOFFS.md:71` 里 Lane A 还提醒这违反了 `CLAUDE.md` 的"No AI co-author trailers"规则。
- Codex：`creature/NATIVE_SESSION_HANDOFF.md:3,8` 记录 Enzo 在 Windows 上用"native Codex task"；`creature/MURMUR.md:7` 提到"Claude, Codex and Grok registration completed"。
- 团队规则明确禁止 AI 署名 trailer（`CLAUDE.md` "Team rules"），所以 trailer 数量远低估了代理的使用量。Enzo 的 94 个"一文件一提交、消息末尾带 ` - 路径`"的模式像是经 API/连接器逐文件提交（推断）。
- 代理间通信：`docs/murmur/`（Murmur v0.2.3，经 `refs/murmur/*` 传消息，`10db35a` 13:49 引入）加 git 内的 `HANDOFFS.md`/`STATUS.md`。

---

## 架构与数据流

四条"lane"只通过 `contracts/`（JSON schema、两个 HTTP API、追加写的 `runs/<run_id>/events.jsonl`）耦合（`README.md` Architecture 一节，`contracts/CONTRACTS.md`）。

```
            (仅 Lane A 机器，gitignore)                       (已提交，GPL)
 GBADoom@7763f5f ──build_target.sh──► target.elf/.o ──split.py──► lab/out/manifest.json
  + 11 处私有改动   (去掉 -flto=8,           │                     lab/out/asm/fn_*.s   (匿名反汇编)
  = "variant"       连编两次比 SHA-1)        │                     lab/out/ctx/fn_*.h   (只列引用到的 id)
                                             └─export_targets.py─► lab/out/target/fn_*.json (规范化指令+重定位键)
                                                                   lab/out/target.gba, link_info.json

 crew.run ── order_functions ──► 带锁队列 ──► N 个 Digger 线程（ThreadPoolExecutor）
     │   (SubQ Snap triage 排序/预算)            │  system prompt + asm + ctx + idioms/cases/邻居
     │                                           ▼
     │                               Muse Spark ⇄ referee_check 工具 ──HTTP :7101──► lab.referee
     │                               (失败后 Snap 决定 keep / escalate→Muse Wonder / abandon)   │ lint → gcc -E → lint → gcc -c
     │                                           │                                              │ objdump -dr → 逐指令比对
     │                                           ▼                                              ▼
     │                               Checker: 重新编译复核 claim → 规则审查 → Snap + Gemini 审查   MATCH / PARTIAL(+first_diff, 对齐 diff)
     ▼
 runs/<id>/recovered/fn_*.c ──crew.export──► crew/exports/<id>/ ──crew.union──► crew/exports/union/{recovered/,UNION.json}
     │                                                                              │
     ▼                                                                              ▼
 events.jsonl ──► stage(:7201/:7202 回放/直播)        lab.referee rebuild（object-splice）→ SHA-1 == 原 ROM ?
              ──► MongoDB Atlas 镜像                  lab.referee patch（ld 就地链接一个改过的函数）→ god_200.gba
              ──► creature bridge / 手机播放页
```

### 1. ROM 怎么被切开（Lane A）

- **构建**：`lab/build_target.sh:33-57` 在固定 digest 的 `devkitpro/devkitarm` Docker 镜像里构建 `lab/secrets/gbadoom`，先 `sed` 去掉 Makefile 的 `-flto=8`（`:40`），连续干净构建两次并比较 SHA-1（`:49-56`）。工具链版本记录在 `lab/TOOLCHAIN.md`：devkitARM r68、GCC 16.1.0、binutils 2.46.0、上游 `doomhack/GBADoom@7763f5f`。去 LTO 的理由写在 `DECISIONS.md:21`：LTO 目标文件里是编译器 IR，链接期跨文件内联，逐函数匹配不可能。
- **切分**：`lab/dump_target.sh` 用 `nm -S`/`objdump -d` 导出符号和反汇编；`lab/split.py:124-125` 把每个函数符号改名为 `fn_<地址>`、数据符号改名为 `data_<地址>`；`:94-98` 把反汇编里所有 `<符号>` 替换成匿名 id；`:101-116` 给落在已知符号范围内的 literal-pool `.word` 加 `@ data_XXXXXXXX+0x..` 注释（`cf92b6c` 12:35 加入）；`:63-75` 把非 `source/*.c` 的函数标为 `library`（工具链、libtimidity、C++ 层、手写汇编），不计入分母；`:170-175` 按大小分层、固定种子 7 抽 3/10 作为 `heldout`；`:220-224` 做一次"原名泄漏检查"。
- **结果**：`lab/out/manifest.json` 共 795 个函数，其中 568 个 `game`（534 Thumb + 34 ARM，共 141,774 字节，170 个 heldout）；游戏函数大小中位数 112 字节，最大 7,112 字节（离线统计）。
- **ctx 头极简**：`lab/split.py:204-217` 生成的 `ctx/<fn>.h` 只有 `<stdint.h>` 等三个系统头和一串注释（"function fn_X (N bytes)"/"global data_X (N bytes); used at offsets ..."），**不含任何类型、结构体或原名**（实例：`lab/out/ctx/fn_080054C8.h`）。赛前计划里写的是"GBA 寄存器定义、类型、extern 声明"（`docs/LANE_A_LAB.md` Step 2），实际做得更"盲"。
- **目标导出**：`lab/export_targets.py:27-36` 把每个函数的规范化指令列表（`off/bytes/text/key`）写成 `lab/out/target/<fn>.json` 并提交，带原名泄漏检查（`:31-33`）。这样任何队友的机器不需要答案源码就能裁判（`lab/referee/core.py:144-148`）。

### 2. 目标函数如何挑选并分给 Digger

- `crew/run.py:115-123` `select()`：按 `--fns` 指定，或按 split（train/heldout/all）、`--max-size` 过滤，再 `order_functions`（`:42-47`）排序："叶子函数优先、易的优先、小的优先"，难度可被 SubQ Snap 的整程序 triage 分数覆盖（`:204-217`，`crew/snap.py:184`）。
- 并行：`crew/run.py:308` 用 `ThreadPoolExecutor(max_workers=self.args.diggers)`（默认 6；导出的 `run.started` 事件显示 sweep1 用 8、sweep2 用 10、sweep3 用 12）。
- **冲突避免**很朴素：所有 worker 共享一个 `queue`，在 `qlock` 下 `queue.pop(idx)`（`crew/run.py:284-295`），一个函数在一次 run 里只会被一个 Digger 领走；优先级依次是"玩家正在看的函数（Snap director）→ callee 已全部恢复的函数 → triage 顺序"。`fn.claimed` 只是事件，不是锁。
- **跨 run** 没有协调：15:00 后同时跑着 `doom_sweep3`、`doom_play01`、`doom_par*`、`doom_keepA/B`（`crew/STATUS.md:9`），重复劳动靠事后 `crew/union.py` 去重——同一函数取 mtime 最新的那份（`crew/union.py:38-43`）并逐个让裁判重新验证（`:56-60`）。
- **人和编码代理之间**的冲突避免：每人只在自己 lane 目录提交；`DECISIONS.md` 用 `.gitattributes:2` 的 `merge=union` 让并发追加自动合并（`2dde1a4` 12:01，起因是"上午冲突了四次"，`DECISIONS.md:109`）；`CLAUDE.md` 的"Coordination protocol"要求每 10 分钟 `git pull --rebase --autostash`、读别的 lane 的 `HANDOFFS.md` "Requests to <lane>"并在自己 lane 回复（`cd42bab` 12:33）。

### 3. 给 Muse 的提示词与上下文

- 调用方式：`crew/llm.py:57-95`，纯标准库 `urllib` 调 OpenAI 兼容的 `POST {META_BASE_URL}/chat/completions`（`:72`），默认 `https://api.meta.ai/v1`、模型 `muse-spark-1.3`、升级模型 `muse-wonder-1.0`（`crew/config.py:31-33`），请求体带 `reasoning_effort` 和 `tools`（`crew/llm.py:63-66`）；429/5xx 指数退避重试 5 次（`:71-88`）。
- system prompt `crew/prompts.py:5-30`，核心几句（原文）：

```text
You are a Digger on a matching-decompilation crew. You rewrite ONE compiled Game Boy Advance
function (ARM7TDMI, Thumb mode) as C that, compiled with the project's exact GCC flags, produces IDENTICAL bytes.
A compiler referee decides. Nothing counts unless it says MATCH.
...
- Refer to callees and globals ONLY by their fn_/data_ ids from the context header ...
- No inline assembly, no raw bytes (.byte/.word/.inst), no #pragma, no __attribute__, no register-asm bindings.
```
  提示词里**没有出现 Doom/GBADoom 字样**；system prompt 和工具列表字节稳定以命中 prompt cache（`crew/prompts.py:1-2`）。
- 4 个工具（`crew/prompts.py:32-56`）：`referee_check(src, claim?)`、`submit_claim(text)`、`search_idioms(query)`、`get_neighbors()`。
- user 消息（`crew/prompts.py:59-82`）：目标 id/地址/大小/模式/难度；完整反汇编（"the only view of the original you get"）；ctx 头；可选的 Cartographer 类型片段、已恢复邻居的 C（最多 3 个）、相似函数的已验证解（case memory，只取 train 集，`crew/cases.py:5`）、idiom 库条目。大函数（≥150 字节）还会附上外部工具 m2c 的机器草稿（`crew/digger.py:111-122`，`crew/draft.py:25-26` 以固定 commit 克隆运行，不 vendoring）；非评测 run 可带"上次最好的尝试"热启动（`crew/digger.py:103-109`，`crew/run.py:398-429`）。
- 预算与升级：尝试次数 `max(4, min(12, round(4 + difficulty*8)))`（`crew/digger.py:40-41`）；输出 token 上限随函数大小放大（`:143-144`）；易函数先用 medium effort（`:44-49`）；两次失败后每次失败都问 Snap `decide_next`，`escalate` 则换 Muse Wonder，`abandon` 且置信 ≥0.6 则停（`:245-255`）；三次无进步触发一次"think deeper"，再无进步就放弃去做别的（`:271-279`）。

### 4. 裁判（referee）

- 编译：候选 C 写进 `lab/out/tmp/<uuid>/cand.c`，在名为 `frank-lab` 的常驻容器里 `docker exec`（`lab/referee/core.py:283-293`），命令是 `arm-none-eabi-gcc <flags> -fmax-errors=20 -fno-diagnostics-show-caret -include lab/out/ctx/<fn>.h`（`:124`）。Thumb flags 来自 `lab/games/doom.json:14`：`-O3 -mcpu=arm7tdmi -mtune=arm7tdmi -fgcse-after-reload -fallow-store-data-races -ffast-math -fno-inline-functions-called-once -DGBA -mthumb -mthumb-interwork -std=gnu23`。
- 顺序：原文 lint → `gcc -E` → 对宏展开后的文本再 lint → `gcc -c` → `objdump -dr` 和 `objdump -t`（`:121-141`）。
- **字节比对**（`:196-217`）：按指令逐条比较。没有重定位的指令直接比 `bytes`；有重定位的比"键"：
  - 调用类重定位 → `("call", 被调 id)`（`:179-181`）；
  - 同一目标文件内的 `bl` 没有重定位、字节取决于布局，也归一成 `("call", id)`（`:170-176`，`db5ed4f` 的修复）；
  - `R_ARM_ABS32` → `(类型, 符号 id, 偏移)`，段相对的会用符号表解析回具体符号（`:182-193`）；
  - `__aeabi_idiv` 等运行时助手按名字比（`:258-272`）。
  `MATCH` 要求零差异且指令条数相等（`:205`）；否则 `PARTIAL`，返回 `match_pct`、`first_diff`（偏移、期望/实际字节与指令文本）和最多 64 条 diff（`:208-211`）。目标侧文本经 `_anonymize` 处理，原名不会出现在结果里（`:163-165`）。
- **near-miss 反馈**：`match_pct` 是位置式的，一处早期寄存器漂移会让后面全算错。于是 `crew/referee.py:65-71` 在 PARTIAL 时调用 `crew/align.py` 给出"对齐视图"：`structure_pct`（忽略寄存器名后对齐的比例）、`exact_pct`、寄存器映射表、分歧 hunk 的左右对照和一句提示（`crew/align.py:47-91`）；Digger 的工具返回里带 `aligned`、前 16 条 diff、`attempts_left`（`crew/digger.py:256-284`）。对 ≥90% 结构或 ≥75% 字节的 near-miss 还会跑自写的 permuter（`crew/digger.py:226-240`）。
- 速度：`DECISIONS.md:71` 记录单次检查 0.1–0.2 秒。

### 5. 匹配的 C 如何回到完整 ROM、SHA-1 如何验证

- `lab/referee/romlink.py:58-93` `rebuild()`：**从已提交的原 ROM 字节出发**（`rom = bytearray(self.original)`，`:59`），对目录里每个 `fn_*.c` 重新 `check_items`（必须 MATCH，否则计入 `rejected`，`:66-69`），然后把候选编译出的指令字节写到该函数在 ROM 中的偏移（`:70-76`）；**重定位位置跳过不写**，保留原 ROM 里链接好的地址（`:73-74`）；最后 `sha1(rom) == sha1(original)`（`:79-84`），方法字段写的是 `"object-splice"`（`:85`）。
- 这意味着"SHA-1 相同"是"每个函数都逐指令 MATCH + 其余全部取自原 ROM"的直接推论：它验证的是偏移映射、字节序处理（`_insn_bytes`，`:184-189`）和裁判自身的一致性，而不是"用恢复出的 C 重新链接出整个 ROM"。赛前计划写的是把 C 放回源码树跑正常 Makefile（`DECISIONS.md:23`，`method: "source-tree"`），实际实现换成了拼接（`DECISIONS.md:96`，`2e66194`）。
- `patch()`（`:96-123`、`:144-181`）才是真正的"编译 + 链接"：把改过的函数用 `ld` 链接到原地址，未定义符号用 `.thumb_set`/`.set` 生成的桩解析到真实地址（避免 ld 插入 Thumb↔ARM veneer，`:153-164`），要求不新增 `.data/.bss`、不超过原函数字节数（WAD 紧跟在 ROM 后面，`:109-113`），再列出所有字节变化的函数（`changed_functions`，`:125-134`）。`god_200` 就是这样产生的。
- 冻结时的证据：`lab/demo/union_rebuild.json`（`identical: true`，`recovered: 235`，`from_original: 333`，`pct_agent_code: 8.39`，`rom_sha1 == original_sha1 == d936259b…`，"verified_by: Lane A, Eddy laptop, 16:11"，commit `d79d877`）。

### 6. 其他交付物

- **Stage**（`stage/`，Vite + TypeScript）：`stage/server/index.mjs` 用 HTTP :7201 提供 run 文件、WS :7202 tail `runs/live/events.jsonl` 或以 1–20x 回放已完成 run；`crew/run.py:236-242` 用 `symlink` + `os.replace` 原子切换 `runs/live`。首版 11:43（`b6ae285`、`855bc8e`）。
- **Creature**（`creature/`）：mGBA Lua tap（`creature/tap/oam_tap.lua`）→ 本地 bridge（`creature/bridge/server.py`）→ crew 的 director（`crew/director.py`，Snap 根据"正在运行的函数"心跳决定优先恢复谁）；手机/浏览器播放页用 npm 包 `@thenick775/mgba-wasm`（`creature/phone/THIRD_PARTY.md`，未提交模拟器二进制）。12:01–12:05 首批提交。
- **Site**（`site/`）：静态页，Cloudflare Pages 自动部署（`.github/workflows/pages.yml`，`1f91418` 11:53）；`site/judges.html`（`42923c3` 13:54）逐条对应评审标准。
- **影片**（`lab/film/`）：Remotion（React+TS）60 秒片，所有数字来自 `lab/film/src/data.ts`（`7f58c05` 15:31，+4,535 行，其中大部分是 `package-lock.json`）。
- **ASI:One agents**（`lab/agents/`）：`frankenstein-referee`（`716ef1b` 12:01）和 `frankenstein-excavator`（`0689105` 12:46）。
- **`tools/`**：`frank.py`（`make up/status/down/preflight`，`d8f46a7` 12:29）、`counts.py`（官方统计口径）、`hackclock.py`（赛前写好的赛程时钟）。
- **Pokémon Red 探针**（`lab/pokered/`，13:22–13:32）：用 pret/pokered 源码 + RGBDS 做逐例程汇编匹配的裁判，只做了自检，没有盲恢复（`lab/pokered/README.md` "Nothing here has been recovered blind yet"）。
- 仓库里**没有独立的 dashboard**；团队规则明确"Never call the UI a dashboard"（`DECISIONS.md:54`）。

---

## 实现时间线

### 阶段表（PT，11-07）

| 时间 | 提交 | 作者 | 增加/重构了什么 | 规模 |
|---|---|---|---|---|
| **P0 地基（按赛前 kit 生成）** | | | | |
| 10:45:48 | `a5ebe9d` | Karthik | Initial commit（LICENSE、README） | 2 文件 +22 |
| 10:57:59（5 个提交同一秒） | `df22105` `10bacb5` `4ef7e14` `1f7a7ee` `7662551` | Karthik | 根工具；**赛前 kit 文档**（10 个文件）；contracts + 13 个 schema + 确定性 fixtures + 校验器 + 测试；四个 lane 骨架；README + DECISIONS。打 tag `v0-foundation` | +74 / +1,696 / +5,913（30 文件，多为生成的 fixture）/ +53 / +126 |
| 11:05–11:10 | `d3f8a6d` `2aae1c5` | Karthik | `tools/hackclock.py`、playbook；记录 Subquadratic 新现金奖，恢复 Cartographer | +270 |
| **P1 真值与骨架（11:15–11:56）** | | | | |
| 11:15 | `b01bf21` | eddyz | GBADoom 去 LTO 可复现构建（T1） | 3 文件 +59 |
| 11:18 | `46ab829` | eddyz | 真 manifest、匿名 asm、ctx、viz_map（当时 569 个游戏函数）；`lab/split.py` | **1,145 文件 +82,290**（生成的反汇编） |
| 11:24–11:28 | `3400870` `30976d9` `02f5329` `60870ba` | eddyz | referee check/context/serve/mock + lint；L009 禁止能读到答案的 include；`setup_referee.sh` | +478 等 |
| 11:38:53（4 个同秒） | `d748fb8` `11fd078` `75f952c` `c5876c0` | Karthik | `crew/bench/`：20 个自写 GBA 风格函数的小基准 + 自带裁判 | +428 / +4,367 / +249 / +290 |
| 11:39–11:44 | `46ea8e3` `1223ae2` `26e1dfe` `d0f2cf8` | Karthik | **Digger 循环、Checker、idiom 库、Archivist、调度器**；SubQ Cartographer；SubQ Snap 客户端；Snap 决策接入、jobs API | +1,261 / +909 / +485 / +1,302 −855 |
| 11:40 | `db5ed4f` | eddyz | **目标切换为私有 variant**（11 处函数体改动，id 全部重生成）；导出匿名目标 JSON；同文件 `bl` 与运行时助手的比对修复 | 1,389 文件 +27,886 −5,206 |
| 11:43 | `b6ae285` `855bc8e` `72768db` | Aidenn8 | Stage 事件服务器 + Split/Versus/Title 场景 + 截图 | +1,484 / +1,411 |
| 11:49 | `2e66194` | eddyz | **rebuild（object-splice + SHA-1）与 patch（ld 就地链接）**；提交 `target.gba`、`link_info.json` | 13 文件 +504 |
| 11:53–11:56 | `eedd3c1` `1f91418` `feee7a3` `aba493e` | Karthik | 站点 + Pages 部署；crew 离线测试套件；CI | +642 / +1,373 |
| **P2 首次真实运行与四 lane 联调（12:00–12:50）** | | | | |
| 12:01–12:05 | `c972a99`…`a65c280`（约 25 个单文件提交） | enzo | mGBA tap、手机播放页、bridge、overlay、OBS 流程 | 各 1 文件 |
| 12:01 | `716ef1b` | eddyz | ASI:One Referee agent（Chat Protocol + mailbox，6 种意图） | +285 |
| 12:01–12:05（运行） / 12:17（发布） | `f214a62` | Karthik | **第一次真实 Doom run `doom_r01`：28/30**（≤120 字节的最小函数），发布到 `crew/exports/` | 55 文件 +1,664 |
| 12:11–12:27 | `1bc1d53` `5d99fb7` `0f5a981` `9ad28b3` | Karthik | Gemini 第二意见；habit 采纳/淘汰机制；**claim-first**；MongoDB Atlas 镜像 | +233 / +762 −619 / +81 / +86 |
| 12:29 | `d8f46a7` | Karthik | `tools/frank.py`：`make up/status/down/preflight` | +916 |
| 12:33 | `cd42bab` | eddyz | 以 git 为通道的协作协议写入 `CLAUDE.md` | +52 |
| 12:38–12:47 | `e84e353` `8b37939` `11f8e98` `cb923c8` | Karthik / eddyz | 堵住能经编译日志打印 `.env` 的 include 绕过；宏展开后二次 lint；容器无网络；jobs API 限流限额 | +79 / +186 / +409 |
| 12:43 | `0f69e5c` | eddyz | 记录：用 crew 的 28 个恢复函数 rebuild，SHA-1 相同（**首次用代理写的代码达成 SHA-1 一致**） | 文档 |
| 12:46 | `0689105` | eddyz | 第二个 agent Excavator（先问 Referee agent 再汇报） | +222 |
| **P3 实验、自审与转向（12:50–14:10）** | | | | |
| 13:06 / 13:15 / 13:28 | `5cd24ea` `90190e5` `e8d9bb1` | eddyz | memory probe 三轮：0/20；换提示词仍 0/20 能编译；给真头文件+3 轮报错后 3/20 | |
| 13:09 | `52232b9` | eddyz | 多游戏管线（`FRANK_GAME`），Voxelburg 能构建/切分/自检 | +238 |
| 13:13–13:19 | `46f467e`…`2dfa405` | Aidenn8 | Stage 重做为极简风格；**淘汰 Hi-score 场景** | −459 等 |
| 13:16 | `5eda990` | eddyz | **claims audit**：把所有对外说法对照导出数据逐条核对，给出替换句 | +98 |
| 13:13 / 13:28 / 13:55 | `2f78923` `74997cf` `40dc55a` | Karthik | solved-before case memory；**对齐 diff 反馈**；保存每次完整尝试 + 热启动 | +167 / +142 / +48 |
| 13:22–13:32 | `63c0cc9` `832b585` `b100b93` | eddyz | Pokémon Red 探针（逐例程汇编裁判、切片） | +1,795 / +5,693（切片 JSON） |
| 13:43 | `b2f7337` | eddyz | 跨游戏迁移实验（Doom 库用于 Voxelburg：4/20 vs 4/20） | 38 文件 +3,088 |
| 13:49 | `10db35a` | eddyz | Murmur 固定到 v0.2.3 并把代理说明拷进仓库 | +262 |
| 14:00 | `1075572` | Aidenn8 | Stage 收敛为"一屏 + 结尾卡片" | +232 |
| **P4 放量（14:10–15:10）** | | | | |
| 14:13–14:30（运行） | — | Karthik | `doom_sweep1`：186 个 ≤120 字节函数，8 个 Digger，**67 个匹配**，$6.02（`crew/exports/doom_sweep1/metrics.json`） | |
| 14:20 | `f47d5b7` | Karthik | **`crew/union.py`：并集 112/568**，一次 rebuild SHA-1 相同 | 115 文件 +2,568 |
| 14:27–14:32 | `0cc27ed` `c5f29ee` `53bab38` | Karthik | m2c 草稿；**auto-claim + salvage（捞回 7 个丢失的匹配）**；stall 规则 | +223 / +377 / +14 |
| 约 14:20–15:08 | — | — | **Meta API 返回 HTTP 402（月度额度用尽）**，sweep2（1/146）、relay3（0/15）被账单中断（`DECISIONS.md:156`） | |
| 14:37 | `3d029f4` | Karthik | **自写 permuter**（`crew/permuter.py` 1,686 行）；`permute01` 把 fn_0800A1A0 从 97.7% 推到 MATCH | 13 文件 +2,407 |
| 14:39 | `9e95401` | Karthik | 并集 166/568，Lane A 在第二台机器复核（`e58c526`） | 58 文件 +1,347 |
| 14:52–15:00 | `5efc630` `43c8b9a` `e24b366` `60af358` | Karthik / eddyz | `tools/counts.py` 单一统计口径；Checker 放行 0x0400… MMIO → 170；Lane A 审计发现误删文件和"ROM 地址漏洞"，随即修复 | |
| 15:01–15:07 | `b6392f1` `644c47a` | eddyz | **god_200**：在恢复出的 god-mode 函数里改一行（生命值 200）；浏览器里验证 200% vs 100% | +79 / +46 |
| 15:03 | `d04afdf` | Karthik | 导出全部已完成 run，使统计可从仓库复现 | **419 文件 +23,605** |
| 15:08 | `5641ba0` | eddyz | 恢复函数在 arm64 / WebAssembly 上与原 GBA 机器码的行为等价测试 | 10 文件 +468 |
| **P5 冲数字与影片（15:08–16:12）** | | | | |
| 15:02–16:06（运行） | — | Karthik | `doom_sweep3`：262 个函数，12 个 Digger，56 个匹配，$27.36，15 次错误 claim | |
| 15:09→15:58 | `600a0e1` `c79b18d` `ca4a817` `65acbb4` `4c80082` `775b2db` `07b8190` | Karthik | 并集 173→175→179→219→222→225→231 | |
| 15:31 | `7f58c05` | eddyz | Remotion 一分钟影片 | 14 文件 +4,535 |
| 15:43 | `fef8714` | eddyz | `lab/freeze_numbers.py`：一次性把冻结数字写进所有对外文件，rebuild 不一致则拒绝 | +84 |
| **16:08** | `b805d42` | Karthik | **最终冻结：235/568（41.4%），11,900/141,774 字节（8.39%）** | 65 文件 +7,476 |
| 16:11 | `d79d877` | eddyz | Lane A 第二台机器复核：rebuild identical | |
| **P6 影片与路演材料（16:12–16:56）** | | | | |
| 16:10–16:38 | `fd1e821`…`65e3147` | eddyz | 影片 v3/v4、旁白脚本 | |
| 16:38 | `f80ceff` | Karthik | `demo-live --redo N`（16:45 前最后一个提交） | +18 |
| 16:48–16:56（**16:45 之后的 7 个提交**） | `77eb66a` `a636a9e` `7605b7a` `60cc54f` `3411b82` `e128d7f` `55ebba2` | eddyz / Karthik / Aidenn / enzo | 最终配音影片源；路演包；README 重写与许可证行修正；删除网站链接；Creature 的"choose/scan/play"演示流（+435 行，16:56） | |

**赛后**：

| 时间 | 提交 | 内容 |
|---|---|---|
| 11-08 19:19–19:58（18 个） | `0b90d63`…`3fd5590` | CLOSE.json 近似匹配档导出（文件内 `generated_at` 是 11-07 16:09 PT）；影片依赖安全补丁；恢复 README 网站链接；删除未用资源（`39afe6b`，83 文件）；**安全加固**：jobs API/referee/bridge/Stage 拒绝跨站与 DNS rebinding 请求（`083f10b` `41bea39` `b4fec5d`，新增 `crew/httpguard.py`）；CI action 固定到 commit SHA；删死代码；Dependabot 配置及 3 个依赖 PR（#7 #8 #9）；bench referee `/rebuild` 路径限制（#10） |
| 11-09 03:37–03:38（4 个） | `1cf6567` `3fbb82f` `548b5e7` `cfa335c` | 仅在 `site/agent-ready` 分支：Pages Worker 给代理返回 Markdown、`llms.txt`、About/Contact/Privacy、JSON-LD（未合入 main） |
| 11-10 04:53 / 05:34 | `e87cf7b` `ea2fbaf` | WCAG 2.2 AA 无障碍修改（PR #12） |
| 11-13 18:34 | `b6aee00` | dependabot 分支 |

赛后对核心流水线的改动很小：`git diff --shortstat f80ceff HEAD -- crew lab stage creature tools contracts` 为 133 文件 +2,477 −1,751，其中绝大部分是锁文件与删除资源；`crew/exports/union/recovered/` 在 `b805d42` 之后没有任何变化。

### 16:45 PT 时项目处于什么状态

- 匹配函数数：**235**（自 16:08 的 `b805d42` 起不再变）。
- SHA-1 一致：**已达成**。机制在 11:49 就绪（`2e66194`），用代理代码首次验证在 12:43（28 个函数，`0f69e5c`），冻结版本 235 个函数在 16:11 复核（`lab/demo/union_rebuild.json`，`d79d877`）。
- god-mode 200% 演示：15:01 生成补丁（`b6392f1`），15:07 浏览器验证（`644c47a`），15:39 提交 `lab/out/god_200.gba`（`dcac800`）。
- 16:45 之后只新增了文档/影片源/README 和 Creature 的一个演示流；匹配结果、裁判、Digger 无变化。

### "自动化的逐函数提交"并不存在

任务假设里的"matched function X"式自动提交在这个仓库里没有。Digger 把结果写到 gitignore 的 `runs/<id>/`，由人（或其编码代理）批量 `crew.export` / `crew.union` 后提交：

- 触碰 `crew/exports/` 的提交共 21 个；新增 `recovered/*.c` 的提交 19 个；更新 `UNION.json` 的提交 11 个。
- `crew/exports/` 下共有 655 个 `recovered/fn_*.c`（249 个不同 id = 235 个 Doom 函数 + 14 个 bench 函数）。
- 另外 162/463 个有文件变更的提交只改 Markdown（状态、交接、文案）。

### 匹配数增长的时间序列

**(a) git 里发布的并集**（`git log -- crew/exports/union/UNION.json`）：

| PT | commit | 函数数 | 代码字节占比 |
|---|---|---|---|
| 14:20 | `f47d5b7` | 112 | 3.11% |
| 14:39 | `9e95401` | 166 | 4.62% |
| 14:53 | `43c8b9a` | 170 | 4.78% |
| 15:09 | `600a0e1` | 173 | 4.88% |
| 15:13 | `c79b18d` | 175 | 5.01% |
| 15:31 | `ca4a817` | 179 | 5.34% |
| 15:45 | `65acbb4` | 219 | 7.14% |
| 15:48 | `4c80082` | 222 | 7.32% |
| 15:50 | `775b2db` | 225 | 7.54% |
| 15:58 | `07b8190` | 231 | 8.02% |
| 16:08 | `b805d42` | 235 | 8.39% |

**(b) 按事件流里每个并集函数第一次 `fn.matched` 的时间**（解析 `crew/exports/*/events.jsonl`；235 个里 228 个可追溯，其余 7 个来自未导出的 `runs/doom_par*`、`runs/salvage13` 等）：

| 15 分钟桶 | 新增 | 累计 | 对应 run |
|---|---|---|---|
| 12:00 | 55 | 55 | `doom_r01` + 首轮 heldout 实验 |
| 12:15–12:30 | 6 | 61 | |
| 13:00–13:45 | 24 | 85 | 更难函数实验、hud、ASI 任务 |
| 14:00 | 16 | 101 | 首轮实验重跑 |
| 14:15 | 64 | 165 | `doom_sweep1` |
| 14:30–15:15 | 12 | 177 | salvage、permuter；Meta API 402 中断期 |
| 15:30 | 36 | 213 | `doom_sweep3`（换新 key 后） |
| 15:45–16:00 | 15 | 228 | |

两处平台期都有外因：12:30–14:00 在做对照实验（同一批函数反复跑），14:20–15:08 是 Meta API 额度用尽。

**并集的大小分布**：235 个函数大小中位数 40 字节（约 20 条 Thumb 指令），≤64 字节 164 个，≤120 字节 223 个，>200 字节仅 1 个，最大 228 字节；来源最多的是 `doom_sweep1`（67）、`doom_sweep3`（55）、`doom_r04b`（30）、`doom_r01`（27）；按 split 是 train 162 / heldout 73。

**尝试量**：导出事件流中 `attempt.submitted` 共 2,344 次（`muse-spark-1.3` 1,421、`muse-wonder-1.0` 921、`permuter` 2），`verdict` 2,803 条，`claim.made` 465 条；36 个已完成 run 的 Muse 花费合计约 $87.21（各 `metrics.json` 的 `cost_usd` 之和）。

### 结构性调整

- **目标从"未改动的 GBADoom"换成"私有 variant"**（11:18 `46ab829` → 11:40 `db5ed4f`）：所有 `fn_` id 重生成；`lab/out/asm` 与 `ctx` 里至今残留 183 个不在 manifest 中的旧 id 文件（751 个文件 vs 568 个游戏函数，离线统计）。
- **rebuild 方案**：计划的"放回源码树跑 Makefile"（`DECISIONS.md:23`）→ 实际的 object-splice（`2e66194`）。
- **variant 的力度**：kit 里要求"重命名一切、调整结构体字段顺序、拆合 helper"（`docs/LANE_A_LAB.md`），赛前审计认定重命名无意义、改结构体会破坏 WAD 读入（`DECISIONS.md:27`），最终只有 11 处函数体改动，在裁判的比对下只改变了 36 个函数中的 4 个（`DECISIONS.md:92`）。
- **三个 ASI agent → 两个**（Curator 没做，`lab/CLAIMS_AUDIT.md` U28）。
- **"修一个原作者没修的 bug"的结局**被放弃（著名的 ouch-face bug 上游已修，`DECISIONS.md:29`）→ 先做手写的 static-face 补丁（`3241612` 12:36）→ 最后换成"在代理恢复出的函数里改一行"的 god_200（`b6392f1` 15:01）。
- **脸部函数**（`fn_0801B298`，1,164 字节）是原定的主角，没恢复出来：Spark 2 次尝试到 0.7%，Wonder 20 分钟没产出尝试（`DECISIONS.md:146`）；Stage 随后删掉了"face announcement"（`d46eedf` 15:06）。
- **Stage**：五个"游戏化"场景 → 淘汰 Hi-score（`34045fb` 13:15）→ 一屏 + 结尾卡（`1075572` 14:00）→ 原始机器日志风格（`ee8e52b` 14:25）；judgment rail（`e041e79` 13:00 加入）在 11-08 被作为死代码删除（`ee10f7e`）。
- **Snap router**（自然语言→函数）实测 hud precision@10 = 1/10、weapons 4/10，降级为"提示"（`DECISIONS.md:106`）。
- **Pokémon Red**：Lane A 以规则和方法论理由建议不做（`DECISIONS.md:129`），Enzo 坚持要有界探针；做了裁判与切片但没有盲恢复、没有上台。
- **claim 机制**：最初只能在 MATCH 之后 claim（错误 claim 结构上不可能）→ 12:26 `0f5a981` 改为可在看到裁决前押注。
- **直连 → 仅经 git 协作**（`DECISIONS.md:72`，11:28）：每人本地跑自己的裁判，不再共享 LAN 地址。

### 功能模块上线顺序

contracts/fixtures（10:57）→ 可复现构建（11:15）→ 切分/manifest/asm（11:18）→ referee + lint（11:24）→ bench（11:38）→ Digger/Checker/库（11:39）→ Snap/Cartographer（11:40）→ variant + 导出目标（11:40）→ Stage（11:43）→ rebuild/patch（11:49）→ 站点（11:53）→ CI/测试（11:56）→ ASI Referee agent（12:01）→ Creature 各件（12:01–12:05）→ 首次真实 run（12:01–12:05）→ Gemini（12:11）→ habit 评判（12:16）→ claim-first（12:26）→ Atlas（12:27）→ `make up`（12:29）→ Excavator（12:46）→ memory probe 结果（13:06）→ case memory（13:13）→ 对齐 diff（13:28）→ 热启动（13:55）→ union（14:20）→ m2c 草稿（14:27）→ salvage（14:30）→ permuter（14:37）→ counts.py（14:52）→ god_200（15:01）→ 等价性测试（15:08）→ 影片（15:31）→ freeze 脚本（15:43）。

---

## 工程亮点

### 1. 重定位感知的逐函数裁判，且"任何机器都能裁判而不需要答案"

- **是什么**：比较的不是原始字节，而是规范化后的指令序列——普通指令比字节，重定位处比 `(类型, 匿名符号 id, 偏移)`。目标侧提前导出成 `lab/out/target/fn_*.json` 并提交。
- **为什么难/巧**：单独编译一个函数时，调用和全局地址都是未解析的重定位，原始字节必然与链接后的 ROM 不同；同一目标文件内的 `bl` 连重定位都没有，字节取决于函数布局。不处理这两点，任何调用了同文件静态函数的候选永远无法匹配（`DECISIONS.md:91`）。导出匿名目标后，答案源码只需留在一台机器上，其他三人照样能跑真裁判。
- **证据**（`lab/referee/core.py:167-181`，`db5ed4f` 11:40）：

```python
reloc = item.get("reloc")
if not reloc:
    # A bl to a function in the same object is resolved by the assembler with no relocation, so its bytes
    # depend on layout. Compare it as "calls <id>", the same key a relocated call gets below.
    call = LOCAL_CALL_RE.match(item["text"])
    if call:
        ident = call.group(1) if own_ids else self.ids.get(call.group(1), call.group(1))
        return {**item, "key": ("call", ident, None)}
    return item
rtype, sym = reloc
if rtype in CALL_RELOCS:
    base = sym.partition("+")[0]
    return {**item, "key": ("call", base if own_ids else self.ids.get(base, base), None)}
```

### 2. "假匹配"lint：原文一遍、宏展开后再一遍，外加沙箱

- **是什么**：`lab/referee/lint.py:9-25` 的规则 L001–L011（内联汇编、`.byte/.word`、`#pragma/__attribute__`、register-asm、computed goto、硬编码 RAM/ROM 地址、行数/字符数填充、把 asm 抄进注释、非系统头 include、非白名单预处理指令、`__builtin_arm_*`）。`lint_expanded`（`:76-90`）对 `gcc -E` 的输出只取 linemarker 归属于候选文件的行再查一遍。
- **为什么难**：字节相同不等于"恢复了源码"——模型可以用内联汇编或 `.word` 直接吐字节，或用 token 拼接/`_Pragma`/三字符组/行拼接绕过文本规则。更现实的威胁是 include：容器把整个仓库挂载到 `/work`，Lane A 机器上 `lab/secrets/` 就在里面，`#include "lab/secrets/gbadoom/source/x.c"` 可以直接把答案编进来；ASI:One 上的陌生人还能用 include 把 `.env` 经编译日志打印出来。
- **证据**：L009 在裁判上线 1 分钟后加入（`30976d9` 11:25、`02f5329` 11:26）；`e84e353`（12:38）堵住经编译日志泄漏 `.env`；`8b37939`（12:41）加宏展开后二次 lint 和 token-pasting/linemarker/C23 attribute/ARM intrinsic/padding 绕过；`lint.py:142-146` 自测列了 11 种绕过写法；`scrub_log`（`core.py:275-280`）一旦日志提到候选及其头文件以外的路径就整段扣下；`lab/setup_referee.sh:17-19` 容器 `--network none --read-only --cap-drop ALL --memory 2g --pids-limit 256`，并用空文件覆盖 `/work/.env`（`11f8e98` 12:47）。

### 3. Checker：不信 Digger，三层把关，并且让"说谎"可被观测

- **是什么**：(a) 每次尝试经 Checker 的 `judge`（按源码哈希缓存，`crew/checker.py:39-52`）；(b) 每个 claim 用**一次全新的、不走缓存的**裁判调用复核（`verify_claim`，`:54-64`）；(c) 字节 MATCH 后再做假匹配审查：确定性规则（volatile 诱导、绝对地址强转、>2 个 goto、行数远超目标、强转链，`:69-81`）+ SubQ Snap 与 Gemini 并行打分（`:84-117`）。
- **巧在哪里**：`claim` 参数（`crew/prompts.py:40-42`）允许 Digger 在看到裁决前押注"这次一定对"，押对了省一轮往返，押错了被计数——把"代理过度自信"变成一个可度量的事件，而不是靠事后看日志。
- **证据**：`crew/digger.py:193-213`（claim-first 分支），`0f5a981` 12:26。可复现统计（`tools/counts.py`，仅读 `crew/exports`）：36 个已完成 run 共 39 次错误 claim、32 次假匹配被拒；我离线复算得到相同数字。32 次拒绝的原因分布：volatile 诱导 16、绝对地址强转 14、Gemini 1、Snap 1。

### 4. 把"位置式 match_pct"换成对齐 diff，并回收丢失的成果

- **是什么**：`crew/align.py:47-91` 用 `difflib.SequenceMatcher` 在"抹掉寄存器名的指令形状"上对齐，给出 `structure_pct`、寄存器映射（"target r4 -> yours r5 (x3)"）和左右对照 hunk；分支目标改成相对函数起点的偏移再比（`:36-44`，`0a2f9c7`）。
- **为什么重要**：他们从 `doom_hud01` 的数据里诊断出"一处早期寄存器差异让 60–70% 正确的结构显示为 2–18%"，加上对齐视图后 `fn_0801AFF0` 的最好成绩从 4.5% 到 81.8%（`DECISIONS.md:146`）。同样重要的是他们随后做了 A/B：对齐开/关在 20 个 heldout 函数上是 7/20 vs 7/20，如实写"no measured change"（`DECISIONS.md:151`）。
- **配套的"回收"工程**：保存每次完整尝试到 `runs/<id>/attempts/`（`crew/digger.py:184-189`，`40dc55a`）；热启动把 `fn_0801ABC0` 从 90% 推到 MATCH（`DECISIONS.md:146`）；`crew/salvage.py` 扫描所有事件流，把"裁判说过 MATCH 但模型没 claim 就继续改"的 7 个函数重新过完整 Checker 后捞回，并在 Digger 里加 auto-claim（`crew/digger.py:304-310`，`c5f29ee` 14:30）。

### 5. object-splice rebuild + ld 就地 patch，支撑"改一行 → 200% 生命值"

- **是什么**：见上文数据流第 5 点。`patch` 用 `.thumb_set` 类型化符号桩让 `ld` 生成直接 `bl` 而不是 veneer（`lab/referee/romlink.py:153-164`），并强制"只变一个函数、不增 .data/.bss、不超原长度"。
- **证据**：`lab/demo/god_200/fn_080054C8.c` 与并集里的 `crew/exports/union/recovered/fn_080054C8.c`（来自 `doom_sweep1`）只差一行：`p->f108 = p->p758->v;` → `p->f108 = 200;`；`lab/demo/god_200/report.json` 记录 `changed_functions: ["fn_080054C8"]`、`unchanged: 567`、`patched_bytes: 68`/`original_bytes: 72`；`delta.json` 给出 ROM 偏移 `0x54cc` 处 68 字节的前后内容。`lab/demo/iddqd.md` 还专门写明：读按键序列的函数 `fn_08005828` **没有**被恢复，不能说"god mode 的每一行都是代理写的"。

### 6. 数字治理：并集、单一口径、冻结脚本、内部"说法审计"

- **是什么**：`crew/union.py` 把所有 run 的已接受函数合并并逐个重新裁判（`:56-60`）；`tools/counts.py` 只读仓库内 `crew/exports`，任何机器输出相同数字（`:17-37`）；`lab/freeze_numbers.py:21-30` 先跑 `counts.py` 再跑一次 rebuild，"rebuild 不 identical 或函数数对不上就拒绝"，然后用正则把数字写进所有对外文件；影片的每个数字集中在 `lab/film/src/data.ts` 并注明来源文件。
- **为什么值得学**：四个人、多个代理、一个每 10 分钟就变的数字，极易出现 README、站点、影片、口播各说各的。`lab/CLAIMS_AUDIT.md`（`5eda990` 13:16，之后 15:22 再审）把 README/站点/pitch deck 里 32 条"无依据或错误"的说法逐条列出证据和替换句——例如指出"当时没有任何真实 run 抓到过错误 claim""Gemini 在已导出的 run 里一次都没被调用""Snap 关掉反而略便宜"。这份审计是一个 lane 的代理对其他 lane 的对外说法做的，随后那些机制（claim-first、Gemini、Atlas）才被真正跑进数据里。

### 7. 自写的 C 源码 permuter（做了，但如实报告它几乎没用）

- **是什么**：`crew/permuter.py`（1,686 行，纯标准库，`3d029f4` 14:37）：自带 C 词法/轻量解析，做"严格语义保持"的随机改写（交换可交换操作数、镜像比较、提升/内联临时量、`++`/`+=1`、相邻独立语句互换、for↔while、声明顺序等，文件头 `:1-19`），每个变体交给真裁判打分。文件头声明"inspired by decomp-permuter's design… No code was copied from it"。
- **结果**：21 个 ≥90% 的 near-miss 里只匹配 1 个（`fn_0800A1A0`），60–90% 的 17 个里 0 个；结论写在 `DECISIONS.md:154`："GCC 16 -O3 canonicalizes almost all exact rewrites"，剩余差异多是操作数顺序、错的 callee、字符串字面量，而非寄存器分配。15:31 的提交标题直接写"permuter closed zero near-misses"（`ca4a817`）。

---

## 验证与评测机制

| 机制 | 位置 | 说明 |
|---|---|---|
| 裁判（oracle） | `lab/referee/core.py` | 唯一的真值；`self_check`（`:90-108`）用隐藏原始源码自检（T2：12 个函数 MATCH，改一行得 PARTIAL，`DECISIONS.md:71`），需要 `lab/secrets/`，外部无法复现 |
| Lab 测试 | `lab/tests/`（7 个文件，57 个 `test_` 函数） | lint 加固、ARM attribute 例外、agents、pokered、score_names；裁判测试需 Docker + 答案，CI 不跑 |
| Crew 测试 | `crew/tests/`（150 个 `test_` 函数） | 全离线，用 `crew/tests/fakes.py` 假 LLM/假裁判；含 `test_security.py` |
| Bench | `crew/bench/`（16 个测试） | 20 个自写函数的小型真实编译器基准；CI 里只把不依赖具体 codegen 的子集作为门禁（`.github/workflows/ci.yml` 注释说明 apt 的 GCC 版本不同） |
| Contracts | `contracts/validate.py`、`contracts/tests/`（8 个） | fixture 确定性（CI 里 `make_fixtures.py` 后 `git diff --exit-code`）与 schema 校验 |
| Stage | `stage/test/*.test.mjs`（15 个用例） | reducer、judgment、road、server |
| 对照实验 | `crew/EXPERIMENTS.md` | heldout 上库开/关、Snap 开/关、对齐开/关、m2c 草稿开/关 |
| memory probe | `lab/memory_probe.py`、`lab/out/memory_probe.json` | 见下节 |
| 行为等价 | `lab/demo/equivalence/` | 6 个恢复函数编译到 arm64 与 wasm，与 Unicorn 逐指令执行的原 GBA 机器码对比各约 100 万输入；唯一的 19 个不一致都含 `INT_MIN`（`abs(INT_MIN)` 是 UB），加 `-fwrapv` 后为 0（`EQUIVALENCE.md`，`results.json`） |

**能从仓库直接复算的数字**（我离线解析已提交文件核对过）：

- `UNION.json`：235/568、11,900/141,774 字节、`reverified_by_referee: true`、`rejected_on_reverify: []`。
- `tools/counts.py` 口径：39 次错误 claim、32 次假匹配被拒、36 个已完成 run（逐个 `metrics.json` 求和一致）。
- `lab/demo/union_rebuild.json`：rebuild 的两个 SHA-1 相同。
- 各 run 的匹配数/花费/尝试数（`crew/exports/*/metrics.json`）。

**不能独立复现的**：SHA-1 一致本身需要 Docker 镜像 + 运行裁判（本次未执行）；裁判自检需要未提交的 variant 源码；memory probe 的逐函数明细在 `lab/secrets/`。

**对照实验的结论都是"没测出增益"**，并如实写进 README 的 Results 表：库开/关 29 vs 29（易）、6 vs 6（难）；Snap 开/关 30 vs 29、6 vs 4（"a weak hint and not a result"，`DECISIONS.md:145`）；跨游戏迁移 4/20 vs 4/20（`lab/TRANSFER.md`）。

---

## 赞助商工具的真实用法

| 赞助商 | 代码里怎么调 | 实际承担的作用 | 数据里的痕迹 |
|---|---|---|---|
| **Meta Model API** | `crew/llm.py:72` `POST {base}/chat/completions`，`base=https://api.meta.ai/v1`；模型 `muse-spark-1.3`、升级 `muse-wonder-1.0`（`crew/config.py:31-33`）；`tools` + `reasoning_effort`；价格表 `crew/config.py:18`（$1.25/$4.25 每百万 token） | 写出每一行候选 C（Digger）；Distiller 提炼 idiom 和猜函数名（`crew/run.py:178-200`）；memory probe | 2,344 次尝试中 Spark 1,421、Wonder 921；合计约 $87；14:20–15:08 触发 HTTP 402 月度限额 |
| **Subquadratic SubQ Snap** | `crew/snap.py:99` `POST {SUBQ_BASE_URL}/systemone`，模型 `subq-snap-1.1`，载荷 `{state, questions}`，每请求最多 128 个问题、最多 4 张图（`:93-95`） | triage（把整程序反汇编放进一个 state 给每个函数打难度，`:184`）、`decide_next`（keep/escalate/abandon，`:298`）、`review`（fakematch/recital/plausibility 三个概率，`:240`）、`route`（自然语言→函数，`:322`）、director、eyes | 事件流中 `snap.decision` 1,623 条；审查 318 次；它的假匹配闸门在 32 次拒绝中只贡献 1 次；router 精度差被降级 |
| **Fetch.ai（uAgents / Agentverse / ASI:One）** | `lab/agents/frankenstein_agent.py:462-468`、`excavator_agent.py:113-116`：`Agent(..., mailbox=True, publish_agent_details=True)` + `Protocol(spec=chat_protocol_spec)` | Referee agent：查进度、贴 C 验证、证明 rebuild、发起恢复等意图；Excavator：调 crew jobs API（`crew/serve.py`，默认最多 3 个并发任务、每滚动小时 $5，`:45-55`）后先问 Referee agent 再回答 | `r_asi_01`–`04` 四个导出 run（1 个匹配）；`DECISIONS.md:175` 记录了 15:41 的公开对话 |
| **MongoDB Atlas** | `crew/library.py:46-58` `pymongo.MongoClient`，每个 idiom 库一个 collection，建 `$text` 索引；`crew/memory.py:37-85` 把每条事件镜像到 `events`、每个 run 的 metrics upsert 到 `runs` | idiom/case 库的存储与事件的可查询副本；无 URI 时回退本地 JSON | 13:05 后的 run 的 `library_backend` 为 `mongodb-atlas:*`，之前（含 `doom_r01`）是 `local-json`；没有用向量检索（`lab/CLAIMS_AUDIT.md` U29）；未使用 MongoDB MCP server |
| **Google Gemini** | `crew/gemini.py:42-44` `POST generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent`，JSON 输出、temperature 0；`site/tools/generate_art.py` 生成站点插图 | 每个已接受 MATCH 的"第二意见"（建议性）；站点插图 | 审查 265 次；32 次拒绝中贡献 1 次 |

---

## 与宣称不符 / 捷径 / 薄弱处

1. **"读取编译后的卡带"实际是读自己那次带符号的构建。** 函数边界与大小来自 ELF 的 `nm -S`（`lab/split.py:120-125`），数据符号边界、同文件 callee 身份、重定位表来自目标文件（`lab/referee/core.py:144-161`），编译器和 flags 完全已知。对一个真正源码丢失的商业卡带，这些都要先靠别的手段得到。团队自己的表述是"chosen because … we can check every answer against hidden source"（`DECISIONS.md:104`）。

2. **被匹配的"原 ROM"是团队自己的非 LTO variant 构建**，不是任何公开发布的 GBADoom ROM：上游用 `-flto=8`（`DECISIONS.md:21`），目标 SHA-1 `d936259b…` 是去 LTO + 11 处私有改动后的产物（`DECISIONS.md:90`）。`lab/CLAIMS_AUDIT.md` U21 自己也指出了"against the original Doom"这种说法不准确。

3. **"重建的 ROM SHA-1 相同"在构造上几乎必然成立。** rebuild 从原 ROM 字节出发，只覆盖已证明逐指令相同的非重定位指令（`lab/referee/romlink.py:59,73-76`）。README 写的"linked into one ROM"偏强；真正经过 `ld` 的只有单函数 `patch`。它仍然是一个有意义的端到端一致性检查（偏移、字节序、裁判没有自相矛盾），但不是"从恢复的源码重新构建出游戏"。

4. **41.4% 的函数 = 8.39% 的代码字节。** 恢复的都是小函数（中位数 40 字节，最大 228 字节），渲染器、状态栏脸部函数（1,164 字节）等大函数全部未恢复。README 的 Results 表同时给了两个数字并说明了这一点；展示页的"235"单看会被高估。

5. **恢复出的 C 是"字节等价的 C"，不是可读的原始源码。** 例如 god-mode 函数里是 `struct Main { char pad0[0x108]; int f108; ... }` 这样的偏移占位结构，每个函数各自声明、互不共享类型（`crew/exports/union/recovered/fn_080054C8.c`）；函数名是模型猜测并标注 inferred。这反过来也是"不是背诵 GBADoom 源码"的证据。

6. **参考源码对代理是否可达（影响任务难度的关键问题）。**
   - Digger 的模型调用拿不到文件系统，只有提示词里的反汇编和 ctx；提示词不提 Doom；`crew/guard.py:12-13` 禁止 crew 进程读 `lab/secrets/`、`crew/bench/answers/`、`viz_map.json`；答案源码只在 Lane A 一台机器上（`DECISIONS.md:90`），而绝大多数 run 在 Lane B 的机器上跑。
   - 候选代码的编译容器挂载了整个仓库，在 Lane A 机器上 `lab/secrets/` 可见，防线只有 lint L009 和日志清洗；最初 1 分钟（11:24–11:25）没有这条规则，12:38、12:41 又补过绕过（`e84e353`、`8b37939`）。没有证据显示有 run 利用了它，但这是纯靠文本规则的防线。
   - 最大的通道是**模型的训练记忆**：GBADoom/prBoom 是公开代码。团队的 memory probe（`lab/out/memory_probe.json`）：只给函数原名让 Muse Spark 默写 20 个状态栏/武器函数，0/20 能通过编译（第一轮 10 个拒答、10 个编译失败）；再给真实声明和 3 轮编译报错后 3/20 完全匹配、15 个部分匹配、平均 21.6%。局限是：probe 只覆盖 `st_stuff.c`、`p_pspr.c` 两个文件的 20 个函数，而被恢复的 235 个是遍布全游戏的小函数；3/20 也说明"记忆 + 头文件"对一部分函数是够的。variant 在裁判比对下只改变了 36 个函数中的 4 个，所以它对防背诵的实际贡献很小（`DECISIONS.md:92`，审计 U15）。
   - 综合：任务难度应理解为"在已知编译器与 flags、已有符号切分的前提下，对一个现代 GCC -O3 构建的小函数做盲匹配"，而不是"从黑盒卡带恢复源码"。

7. **版权卫生总体是认真的，但有两点要说清。**
   - 没有提交 WAD（`.gitignore` 忽略 `*.wad`/`*.WAD`，全历史无 WAD 文件）；可玩 ROM 由本地 shareware `doom1.wad` + GbaWadUtil 打包，`tools/package_rom_native.py:25` 校验 WAD 的 SHA-1；`creature/phone/DISTRIBUTION.md` 把"是否可提供下载"列为未批准的开放问题。
   - 但**提交了 3 个不含 WAD 的引擎 ROM**（`lab/out/target.gba` 11:49、`static_face.gba` 13:04、`god_200.gba` 15:39，各 1.4 MB）以及全部游戏函数的反汇编——它们是 GPL 的 GBADoom 派生物，放在 MIT 仓库里，靠 `lab/out/NOTICE.md`、`GPL_NOTICE.md`（`e5298f4` 15:23，由 15:22 的审计提出）声明。`.gitignore` 里对 `*.gba` 有显式例外。
   - `GPL_NOTICE.md` 承诺"判分后在本仓库发布 `variant.patch`"；截至 HEAD（11-10）树中没有这个文件（`git ls-tree` 查无）。README 仍写"Those edits are kept private until after judging"。
   - Pokémon Red 探针在本地用 pret/pokered 构建（含任天堂代码/素材的重建工程），仓库只提交了 id/大小的切片 JSON 与工具，无 ROM；Lane A 自己在 `DECISIONS.md:129` 标了规则风险。

8. **哪些是现成的、哪些是自己写的。**
   - 不是他们的：GBADoom/prBoom/Doom（目标与答案）、devkitARM 工具链、mGBA 与 `@thenick775/mgba-wasm`、Remotion、uAgents、m2c（外部运行，不 vendoring）、Murmur。
   - 没有使用现成的 decomp 工具链：裁判没有用 objdiff/asm-differ（自己解析 `objdump -dr` 文本）；permuter 是按 decomp-permuter 的设计思路重写；`docs/RESEARCH_DECOMP.md`（`a916531`）是调研笔记。
   - **赛前准备**：README 明示 `docs/` 的 planning kit 和 `tools/hackclock.py` 是赛前作品。这个 kit（`10bacb5`，10 个文件 1,696 行）包含完整的契约规范（`docs/01_CONTRACTS.md` 与 `contracts/CONTRACTS.md` 是同一个 blob `49c2a78`）、一个 bootstrap 提示词和四个 lane 的 Claude Code 首条提示词，细到 lint 规则编号、测试编号、每小时的交付点。`DECISIONS.md:5,21` 还提到"pre-hack audit"和对上游 `@7763f5f` Makefile flags 的事先核对。开赛 12 分钟就提交 5,913 行 contracts、33 分钟提交真实 manifest、54 分钟提交 1,261 行的 crew——这与"按预先写好的提示词让代理执行"相符（推断）；仅凭 git 无法判断是否有代码在赛前已写好，时间戳本身没有异常（作者时间与提交时间基本一致）。影片 README 写"reusing the craft from Eddy's Platypus ad"（`lab/film/README.md`），即影片技法来自此前的项目。

9. **"39 次谎言被抓"是机制诱发的指标。** 12:26 之前错误 claim 在结构上不可能（`DECISIONS.md:121`）；claim-first 的提示词明确鼓励"有把握就押注，押对省一轮"（`crew/prompts.py:27-28`）。39 次中 15 次来自 `doom_sweep3` 一个 run。它度量的是"模型在看到裁决前的过度自信"，不是代理主动欺骗。

10. **赞助商"load-bearing"的程度不一。** 团队自己的实验显示 idiom 库、case memory、Snap 都没有可测的匹配率增益；Snap 与 Gemini 的假匹配闸门合计只拦下 2/32；MongoDB 是带本地回退的存储镜像。真正不可替代的是 Muse（写代码）和裁判。这些都被团队如实记录（`crew/EXPERIMENTS.md`、README Results 表），但 README Partners 表的措辞仍偏功能性描述。

11. **Creature lane 多数停留在"本机验证"。** `creature/STATUS.md` 多处写明"No observed emulator swap""Not deployed""physical-phone proof 仍是 gate"；ROM 热替换与"全场手机一起玩"没有在仓库里留下已发生的证据。

12. **16:45 之后仍有提交**（7 个，最晚 16:56，其中 `55ebba2` 给 Creature 加了 435 行演示流）。团队自己的时钟把截止时间定为 17:00（`.hackathon.json`、`CLAUDE.md`），brief 给的是约 16:45；核心成果在 16:12 已冻结。

13. **其他小问题**：`lab/out/asm`、`ctx` 残留 183 个 variant 之前的旧文件；17 个提交带 Cursor trailer，与团队"No AI co-author trailers"规则冲突（`lab/HANDOFFS.md:71` 已自查）；CI 不覆盖 Lab 的裁判测试；跨站/DNS rebinding 防护（`crew/httpguard.py`）是 11-08 才加的，比赛当天本地服务只靠绑定 127.0.0.1；gallery 文案写"Over 235 functions"，仓库冻结值恰为 235（另有 25 个 ≥90% 的 near-miss 记录在 `CLOSE.json`，明确不计入）。

---

## 可借鉴的做法

1. **先造一个便宜、确定、不可贿赂的裁判，再让代理去撞它。** 0.1–0.2 秒一次的编译比对，使"生成—验证"循环可以开到 12 个并行 Digger、2,344 次尝试；所有上层花样（升级模型、库、permuter）都只是提高命中率，正确性完全不依赖它们。裁判在开赛 39 分钟时就绪（`3400870`），比第一个 Digger 还早 15 分钟。

2. **把"可被裁判的目标"导出成不含答案的制品并提交。** `lab/out/target/*.json` 让四台机器各跑一个本地裁判，免去共享服务、内网穿透和单点故障（`DECISIONS.md:72` 的"只经 GitHub 协作"规则因此可行），也让第二台机器独立复核并集成为常规动作（14:21、14:41、15:59、16:11 四次）。

3. **契约先行 + 目录所有权 + 追加式日志，让四个人各带代理在同一个 main 上并行。** 开赛第一步是 schema、fixture 和 mock 裁判（其他 lane 立刻有东西可接）；每人只提交自己的目录；`DECISIONS.md` 用 `merge=union`；跨 lane 请求写在 `HANDOFFS.md` 的固定小节里由对方代理在下一次 pull 后响应。442 个提交、6 小时、只有 1 个 PR merge。

4. **把赛前时间花在"提示词即工单"上。** 每个 lane 一份可直接粘贴的首条提示词，写清交付物、步骤、测试编号、交接时间点和"不要做什么"，再配一份赛前审计的勘误表（`DECISIONS.md` Corrections）覆盖它。代码是当天写的，但需求分析、风险清单（LTO、WAD 结构体布局、已修复的 bug）是提前做完的。

5. **让系统自己审计自己的对外说法，并给数字设单一来源和冻结闸门。** `lab/CLAIMS_AUDIT.md` 逐条对照导出数据；`tools/counts.py` 只读仓库内文件；`freeze_numbers.py` 在 rebuild 不一致时拒绝写入。对照实验没有增益就写"没有增益"，被账单中断的 run 明确排除（`DECISIONS.md:156`）。这类诚实在评审问答里是加分项，也让演示不怕被追问。

6. **从日志里回收价值，而不是只往前跑。** 保存每次完整尝试、给 near-miss 更好的反馈视图（对齐 diff）、扫描事件流捞回"已匹配但没被认领"的函数、用热启动接着上次最好的尝试——这些都是低成本、与模型无关的增益来源；同时对做了但没用的东西（permuter 1/21）及时止损并写明原因。

7. **演示落在"一个可被亲手验证的小改动"上。** 原计划的大场面（恢复整张脸、修原作者没修的 bug）失败后，换成"在代理恢复出的函数里改一行，生命值从 100% 变 200%，且裁判证明只有这一个函数的字节变了"——范围小，但每一环都有文件可查（`lab/demo/god_200/`）。
