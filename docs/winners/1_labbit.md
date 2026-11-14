# Labbit（第 1 名）代码考古报告

仓库：`nayeonshin/aie-code-summit-2026-hackathon`，HEAD = `180425e`。所有时间为 2026-11-07 太平洋时间（PT）。
方法：只读 `git` 命令 + 静态阅读；没有执行、构建或安装仓库里的任何东西，所以凡是“会不会跑通”的判断都标了（推断）。

## 一句话定位

一个跑在浏览器里的 MuJoCo（WASM）机器人仿真工作台加数据集流水线：先有 LEAP 四指手的 14 种“手部动作”20 秒轨迹生成器（本地 Python 版 + 浏览器版双实现），后加了“五指手桌面操作”（抓放/推/叠/倒珠子）与 SO-101 机械臂倒杯，Muse Wonder 只负责提“有界参数方案”，SubQ 只做了 2 次手部截图分类；“10 万条 20 秒轨迹”是目标而不是成果，仓库能佐证的已发布量是 490 条（其中 20 秒的只有 200 条）。

## 仓库概况

- **提交**：23 个，全部在 11-07 13:24–18:09；其中 13 个非合并提交（含 1 个空的初始化提交）、10 个合并提交。所有提交 author date == committer date，没有 rebase/amend 改时间的痕迹。
- **贡献者分工**（`git log --all --no-merges --numstat` 统计）：
  - `Masmedeam`：10 个非合并提交 + 6 个经 GitHub 网页产生的合并提交。+13,622/−278 行；去掉 lockfile、生成的 JSON 快照后是 **+5,363/−277**。手部仿真、Cloudflare Worker、桌面操作、抓取标定、Grid、紧凑回放、数据发布、文档全是他。
  - `arminforoughi`：3 个非合并提交 + 2 个合并提交。+826/−111；去掉 Apache LICENSE 后 **+625/−111**。只做 SO-101 机械臂倒杯及其评审修复。
  - `Nayeon`（仓库 owner）：只有 2 个合并提交（`87073c8` PR #2、`0abefec` PR #1），没有写代码的提交。
- **规模（HEAD，101 个文件）**：

| 类别 | 行数 | 字节 | 说明 |
|---|---:|---:|---|
| `src/*.ts(x)` | 1,826 | 149,552 | 自写；行很长（平均 82 字符/行，`src/main.tsx` 有 3 行超过 400 字符） |
| `scripts/*` | 1,247 | 78,932 | 自写，检查脚本 + 数据打包 |
| `backend/*.py` | 532 | 27,075 | 自写，本地原生 MuJoCo |
| `cloudflare/*` | 245 | 23,999 | 自写，Worker + Durable Object |
| `tests/*.py` + `tests/browser/*` | 423 + 389 | 45,694 | 自写 |
| README + `docs/*.md` | 695 | 60,460 | 自写 |
| `config/*.json` | 4,394 | 122,097 | 其中 `tabletop-recordings.json`（3,864 行）、`tabletop-plan.json`、`data-catalog.json` 是脚本/模型生成的快照 |
| `package-lock.json` | 3,340 | 100,032 | 生成 |
| `docs/media/*.gif` ×4 | — | 1,588,564 | 录屏生成 |
| `models/so101/LICENSE` | 201 | 11,357 | 上游 Apache-2.0 原文 |

  机器人模型本体（LEAP、SO-101 的 MJCF/网格）和所有轨迹数据都不在 git 里：`.gitignore` 排除了 `data/`、`models/*/assets/`、`public/model/`、`public/so101/`，由 `scripts/fetch_model.py:20`、`scripts/fetch_so101.py:12-14` 按固定 commit 从上游拉取。
- **分支**：`main`、`feat/labbit-simulation-lab`（PR #1）、`feat/tabletop-manipulation-lab`（PR #2，叠在 #1 上）。PR #3–#6 的分支（`feat/so101-cup-pour`、`feat/labbit-published-replay`、`docs/readme-labbit-dataset`、`docs/labbit-science-branding`）已删，只在合并提交标题里留名。
- **编码代理证据**：
  - `arminforoughi` 的 4 个提交带 `Co-Authored-By: Claude Opus 5.5`（`ee22dbb`、`46a7e08`、`12cf1bd`、`9d990bd`）。
  - `Masmedeam` 的提交没有任何 trailer，但他的脚本把临时目录建在 `tmpdir()/opencode` 下，变量名叫 `approved`（`scripts/check_first_launch.mjs:8`、`scripts/render_tabletop_previews.mjs:10`、`scripts/check_dev_recording_proxy.mjs:20`，最早见于 `dd4faeb`）。这像是 OpenCode 代理的沙箱可写目录（推断）。用的哪个模型无法确定。
  - 仓库里没有 `AGENTS.md`、`CLAUDE.md`、`.github/`、任何代理配置文件；分支名也没有 `claude/`、`codex/` 前缀。

## 架构与数据流

```
                 config/objectives.json（14 个动作 + 配额，单一事实源）
                    │                               │
        backend/objectives.py              src/objectives.ts（同一个 Mulberry32 洗牌）
                    │                               │
   ┌── 本地原生 ────┴──────┐        ┌── 浏览器 WASM ──┴───────────────────────┐
   │ backend/simulation.py │        │ src/wasm-engine.ts  BrowserSimulation   │
   │ backend/generate.py   │        │ src/physics.worker.ts（live + batch）   │
   │  → Parquet/zstd 分片  │        │ src/cloud-runtime.ts → gzip JSON 分片   │
   │ backend/app.py        │        └──────────────┬──────────────────────────┘
   │  FastAPI + WebSocket  │                       │ PUT /api/runs/:id/shards/:first
   └───────────┬───────────┘        cloudflare/worker.ts → Coordinator(DO) → R2
               │                           │  /api/plans, /api/tabletop/plans → Muse
               └── /api/annotate ──────────┴─ /api/annotate → SubQ
   
   桌面操作（默认界面）：
   Muse 方案(24 锚点) → createCollection → 1,000 个 Scenario（src/tabletop-scenarios.ts）
        → tabletop.worker.ts：先查已发布录像（tabletop-recordings.ts，HF 固定 revision，
          经 cloudflare/tabletop-recordings.ts 同源代理 + SHA-256 校验），查不到再现场仿真
        → simulateTabletop（tabletop-physics.ts，五指手）/ simulateSo101Pour（so101-pour.ts）
        → TabletopRenderer（Three.js，单视图或 Grid 共享画布）
   离线：scripts/check_tabletop.mjs --export → prepare_data.py → compact_tabletop.py → HF
```

模块职责：

- **手部动作控制器**（两份逐行对应的实现）：`backend/simulation.py:45-72` 与 `src/wasm-engine.ts:77-99`。14 个动作都是“每根手指一个 curl 标量 + 展开量”的解析函数，再映射到 16 个关节目标并夹到 `actuator_ctrlrange`；0.6 秒 smoothstep 起步。`recovery` 动作在 6 s 和 12 s 给某一关节加 0.2 s、0.015 的广义力脉冲（`backend/simulation.py:80-81`、`src/wasm-engine.ts:105`）。物理步长 2 ms，30 Hz 采样，20 秒 = 600 帧。
- **回合记录与指标**：`backend/simulation.py:109-135`、`src/wasm-engine.ts:112-138`。记录 `qpos/qvel/ctrl/actuator_force/external_force/contacts/time`，算 `valid`（有限、无 MuJoCo warning、关节越限 < 0.1 rad）和 `objective_pass`（valid 且 1 秒后的跟踪 RMSE ≤ 0.08 rad）。
- **本地批量生成**：`backend/generate.py:29-87`，`ProcessPoolExecutor` 多进程，每 100 条一个 Parquet/zstd 分片，manifest 原子写，配置指纹不符拒绝续跑，已提交分片逐个校验 SHA-256。
- **云端批量生成**：物理不在云上跑。浏览器开第二个 Web Worker 每次算 10 条（`src/cloud-runtime.ts:96`），gzip 后 PUT 给 Worker；`cloudflare/worker.ts:107-135` 校验后写 R2 并更新 manifest。
- **桌面操作物理**：`src/tabletop-physics.ts:28-138`。运行时用字符串替换改 LEAP 的 MJCF，12 秒、4 ms 步长、`implicitfast`。
- **SO-101 倒杯**：`src/so101-pour.ts:103-318`，16.9 秒、2 ms 步长，17 个阶段的时间线在 `src/tabletop-scenarios.ts:19-25`。
- **回放**：手部回放存的是 `qpos`，回放时对每帧做 `mj_forward` 重建几何（`backend/app.py:183-189`、`src/wasm-engine.ts:45-52`）；桌面回放存的是每个 geom 的位置和 3×3 旋转矩阵，不需要 MuJoCo。
- **前端**：`src/main.tsx:262-268` 用 URL hash 切两个工作区，默认 `tabletop`，旧的手部界面在 `/#hands`。手部界面根据 `/api/health` 的 `runtime` 字段决定走本地 WebSocket 还是浏览器 WASM（`src/main.tsx:71-88`），`CloudRuntime` 伪装成一个 WebSocket 接口（`src/cloud-runtime.ts:17-18,57-58`）。

## 实现时间线

| PT 时间 | 提交 | 作者 | 内容 | 规模 |
|---|---|---|---|---|
| **阶段 0：git 之外的开发（10:45? – 13:24）** | | | | |
| — | — | — | 没有任何提交。见下方“13:32 那次大提交从哪来” | — |
| **阶段 1：一次性落库** | | | | |
| 13:24 | `525f19a` | Masmedeam | 空提交（tree 是 git 的空树 `4b825dc`） | 0 文件 |
| 13:32 | `33bb8c5` | Masmedeam | 手部仿真全套：Python 后端 5 个模块、浏览器 WASM 引擎、Cloudflare Worker + Durable Object、Muse/SubQ 调用、4 个 pytest 文件、1 个 Playwright 文件、272 行 README | 43 文件 +5,578；去掉 lockfile 是 2,238 行 |
| **阶段 2：转向桌面操作（PR #2 叠在 PR #1 上）** | | | | |
| 14:13 | `3b1cf6e` | Masmedeam | 新增桌面工作区（`tabletop-physics/renderer/scenarios/worker/tsx`）：五指手、100 个种子场景、4 类任务；同时改掉第一轮评审的问题 | 28 文件 +693/−41 |
| 14:47:04 | （无提交） | — | 真实调用 Muse Wonder 生成桌面方案（`config/tabletop-plan.json:4` 的 `created_at` 为 22:47:04Z） | — |
| 15:10 | `dd4faeb` | Masmedeam | `src/grasp.ts` 指尖 IK 标定；Muse 方案展开成 1,000 场景；`data-explorer`；`prepare_data.py` 打包发 Hugging Face；数据卡 | 25 文件 +1,163/−50 |
| 15:33 | `f4146b8` | Masmedeam | Grid 多视图（`tabletop-grid.tsx`）；导出指纹校验；“发布阻塞项”修复 | 21 文件 +373/−76 |
| 15:46:42 | `87073c8` | Nayeon | 合并 PR #2 到 `feat/labbit-simulation-lab` | 合并 |
| 15:47:08 | `0abefec` | Nayeon | 合并 PR #1 到 `main`（26 秒后） | 合并 |
| **阶段 3：两条并行分支（截止前）** | | | | |
| 16:00 | `ee22dbb` | arminforoughi | SO-101 机械臂倒杯：`so101-pour.ts` 315 行、`fetch_so101.py`、25 个种子场景 | 13 文件 +666/−35（含 201 行 LICENSE） |
| 16:03 | `46a7e08` | arminforoughi | 把 tabletop 分支合进自己的分支 | 合并 |
| 16:19 | `3c4c58d` | Masmedeam | 紧凑回放：`compact_tabletop.py`、`tabletop-recordings.ts`、Worker 同源代理、4 个 GIF、样式下拉框 | 34 文件 +5,289/−38；去掉两个生成的 JSON 是 882 行 |
| 16:20 | `132b959` | arminforoughi | 合并 main | 合并 |
| 16:24 | `12cf1bd` | arminforoughi | 第一轮评审修复（机械臂导出、腕部跟踪误差、方案身份、网格完整性检查） | 11 文件 +100/−45 |
| **—— 16:45 提交截止，此刻 `main` = `0abefec` ——** | | | | |
| **阶段 4：截止后的修复与合并** | | | | |
| 16:46 | `ee08183` | Masmedeam | PR #4 评审修复（可取消下载、不可变文件名、开发代理白名单） | 15 文件 +301/−40 |
| 16:47 | `9d990bd` | arminforoughi | 第二轮评审修复（目录拆分、许可证随数据发布、Grid 改 4 个 worker） | 5 文件 +60/−31 |
| 17:01 | `2145e2c` | Masmedeam | 复审修复：回放不再被废弃的物理初始化阻塞 | 5 文件 +74/−15 |
| 17:04 | `36520d7` | Masmedeam | README 愿景与“生成容量”段落 | 2 文件 +32/−5 |
| 17:09–17:12 | `bbfd6ff` `184d458` `f8a98fd` `bebde0b` `26856f6` | Masmedeam（GitHub 网页） | 合并 PR #3（SO-101）、PR #4（回放）、PR #5（README），中间两次“把 main 合进分支”解决冲突 | 合并 |
| 18:07 | `b4e0f21` | Masmedeam | 域名换成 `labbit.science`，`tests/test_branding.py` | 11 文件 +119/−13 |
| 18:09 | `180425e` | Masmedeam | 合并 PR #6 | 合并 |

10:45 之前没有提交；11-07 之后没有提交。截止后有 5 个非合并提交和 6 个合并提交。SO-101 和紧凑回放的主体代码在截止前已提交到各自分支，但进入 `main` 是 17:09–17:11。

### 13:32 那次大提交从哪来

结论：是在本地（没进 git）以“hand-studio”为名开发、部署、跑过数据、改过两次名之后，一次性提交的；仓库无法证明这些代码全部写于 10:45 之后，也没有证据表明写于活动之前。证据：

- 首个内容提交的 README 已经写着 4 次完成的数据运行（其中两次标为“legacy pilot”、5 秒时长）、一个已上线的 Worker 地址、一个生产 run ID、“~134s cloud smoke-test”和原生基准“9.47 秒 100 条”（`33bb8c5:README.md:36,38,96`）。
- 改名痕迹有三层：Worker 和 R2 桶仍叫 `hand-studio`（`wrangler.jsonc:3,10`），sessionStorage 依次兼容 `labbit-admin`、`labit-admin`、`hand-studio-admin`（`src/cloud-runtime.ts:4`，`33bb8c5` 时就已如此）。
- 代码里留着更早的结构：`backend/objectives.py:19` 的注释说“matches browser schedule.ts”，仓库里从未有过这个文件；`backend/subq.py:32-43` 手写了 9 个动作的判别描述，而配置里是 14 个；`pilot90` 恰好是 9×10 条（推断：早期只有 9 个动作）。
- 能把时间钉在活动当天的只有：lockfile 解析到 `@cloudflare/workers-types@5.20261107.1`（`33bb8c5:package-lock.json:385-387`，版本号带当天日期，说明依赖安装不早于 11-07）、`compatibility_date: 2026-11-07`、README 自述“Verified inventory, 7 November 2026”。
- 从 10:45 到 13:32 有 2 小时 47 分。这段时间里要完成双运行时实现、云端部署、4 次数据运行、两次改名，是否全部发生在这段时间内无法确定。

### 结构性调整

- **默认界面换了主角**：手部动作实验台（`33bb8c5`）在 41 分钟后被桌面操作取代为默认页，旧界面降级到 `/#hands`（`3b1cf6e`，`src/main.tsx:263`；`scripts/smoke_cloud.mjs:13` 同步改成访问 `/#hands`）。
- **抓取方式重写**：`3b1cf6e` 用写死的腕部偏移和绕 X 轴半圈的姿态，结果“手背朝着物体抓”（`docs/first-release.md:27`）；`dd4faeb` 改为用 MuJoCo 运动学做指尖 IK 标定，`src/tabletop-physics.ts:112-114` 的注释记录了这次改动的原因。
- **数据存储三次变化**：R2 上的 gzip JSON 分片（手部，`33bb8c5`）→ Hugging Face 上每条一个自包含 JSON（`dd4faeb`）→ 网格按内容哈希去重的紧凑格式（`3c4c58d`）→ 轨迹文件也改为按 SHA-256 命名（`ee08183`，`scripts/compact_tabletop.py:60-62`）。
- **回放优先级反转**：先现场仿真（`3b1cf6e`）→ 先找已发布录像、找不到才仿真（`3c4c58d`，`src/tabletop.worker.ts:8-19`）。
- **Grid**：`f4146b8` 用 Grid 替掉原来的“Hand studies”标签页，单个顺序 worker；`9d990bd` 改成最多 4 个 worker（`src/tabletop-grid.tsx:20-23`）。
- **机械臂场景的归属**：`ee22dbb` 把 25 个机械臂场景直接塞进 `scenarios`/`createCollection`；`12cf1bd` 拆出来改成 `withArm()` 追加，保证 Muse 方案的指纹不变（`src/tabletop-scenarios.ts:34-36,63-64`）。
- **写了又丢的内容**：`36520d7` 加的“愿景 + 生成容量”README 段落在合并 `bebde0b` 时被冲突解决丢弃，HEAD 的 README 里已经没有（`36520d7` 有“372 / 1,000”，`bebde0b` 及之后为 0 处）。
- **合并损伤**：见“与宣称不符”第 1 条。

### 功能模块上线顺序

1. 手部 14 动作控制器 + 原生批量生成 + FastAPI 实时流（`33bb8c5`）
2. 浏览器 WASM 引擎 + Cloudflare Worker/DO/R2 + Muse 手部参数方案 + SubQ 截图分类（`33bb8c5`）
3. 桌面五指手、4 类任务、100 个种子场景（`3b1cf6e`）
4. Muse 桌面方案 → 1,000 场景；指尖 IK 抓取标定；Data & AI 溯源面板；HF 数据打包（`dd4faeb`）
5. Grid 多视图（`f4146b8`）
6. SO-101 机械臂倒杯（`ee22dbb`）
7. 紧凑格式 + 已发布录像回放 + 同源校验代理 + GIF（`3c4c58d`）
8. 可取消的下载/初始化（`ee08183`、`2145e2c`）
9. 自定义域名（`b4e0f21`）

## 工程亮点

### 1. 一份配置驱动三处运行时，服务器能独立复算“第 N 条该是什么动作”

`config/objectives.json` 定义 14 个动作和配额。配额用最大余数法分配，再用 Mulberry32 做种子洗牌；Python、浏览器、Worker 三处实现同一个算法（`backend/objectives.py:8-30`、`src/objectives.ts:4-28`，Worker 直接 import 后者）。难点在于 Python 没有 32 位整数溢出语义，所以手动加了掩码：

```python
# backend/objectives.py:22-26
state = (state + 0x6D2B79F5) & 0xffffffff
t = ((state ^ (state >> 15)) * (state | 1)) & 0xffffffff
t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xffffffff)) & 0xffffffff
return ((t ^ (t >> 14)) & 0xffffffff) / 4294967296
```

收益：Worker 收到分片时自己重算调度表，逐条核对 `row.recipe !== objectives[first + i]`（`cloudflare/worker.ts:120,126`），客户端没法谎报动作类型。引入于 `33bb8c5`。注意只有调度是跨运行时一致的，参数采样不是（Python 用 NumPy 的 RNG，`backend/simulation.py:35`），README 自己也说明了这一点。

### 2. “浏览器当算力、Durable Object 当提交协调器”

Cloudflare Worker 跑不了 MuJoCo，于是让浏览器算，Worker 只做检查点。几处细节：

- Durable Object 用一条 promise 链把所有写请求串行化（`cloudflare/worker.ts:76-84`），manifest 更新和 AI 预算扣减不会并发。
- 分片上传幂等：同一起始序号、同一 SHA-256 的重复上传返回 200，不同内容返回 409；只接受 `first === m.attempted` 的下一个分片（`cloudflare/worker.ts:113-116`）。
- 请求体边读边计数，超限即 `reader.cancel()`；gzip 解压后再限 16 MiB（`cloudflare/worker.ts:15-22,117`）。
- 第一轮评审后补上：只有 `running` 状态接收新分片；`pause` 不会覆盖别的标签页发出的 `cancel`（`cloudflare/worker.ts:115,140-141`）；客户端上传失败时先读最新状态，发现已被取消就静默退出（`src/cloud-runtime.ts:102-106`）。这些在 `3b1cf6e`。
- 续跑前比对 `mujoco_version/model_sha256/recipe_version/controller_version/rng` 五个溯源字段，不一致拒绝（`src/cloud-runtime.ts:92-94`）。

`scripts/check_cloud.mjs` 用假的 R2 和假的 Worker 把上述竞态都测了一遍，不联网、不花钱。

### 3. 运行时改 MJCF 造出“五指手 + 桌面世界”

`src/tabletop-physics.ts:36-55`（`3b1cf6e`）没有另建模型文件，而是对上游 LEAP 的 XML 做字符串手术：

```ts
// src/tabletop-physics.ts:36-39（节选）
const ring = assets.xml.split('<worldbody>')[1]?.split('<!-- ring -->')[1];
const littleFinger = ring.replace(/rf_/g, 'lf_')
  .replace('pos="-0.00709 -0.0678 -0.0187"', 'pos="-0.00709 -0.1132 -0.0187"');
const fiveFingerXml = assets.xml.replace('<body name="th_mp"', littleFinger + '<body name="th_mp"')
  .replace('</actuator>', '<position name="lf_mcp_act" .../>...</actuator>');
```

复制无名指、改前缀、平移，再补 4 个执行器，得到 20 自由度的手。然后把手掌改成 mocap 体、把手的所有 geom 设成不碰撞（第 43 行）、注入桌面、杯子（16 块盒子围成杯壁，第 23-26 行）、36 颗小球当“水”、一个 `weld` 约束当“辅助抓取”。聪明之处是上游模型文件保持原样、许可证清晰；代价是依赖上游 XML 里的注释 `<!-- ring -->` 和一个写死的坐标字符串，上游一改就断（第 37 行有显式报错）。

### 4. 抓取姿态用 MuJoCo 自己的运动学做数值 IK 标定

`src/grasp.ts:8-45`（`dd4faeb`）。对参与抓取的每根手指：把指尖 geom 的目标放在物体表面外 1 cm 处，用有限差分求 3×4 雅可比，解阻尼最小二乘 `(JJᵀ + λI)x = e`，每步关节变化限幅 0.15 rad 并夹到执行器范围，最多 70 次迭代、收敛阈值 1.5 mm（第 31-39 行）。小物体只用食指和拇指，其余手指收拢；杯子从侧面用食指、中指对拇指。

配套的验收写成了断言（`scripts/check_tabletop.mjs:62-68`）：持握期间“物体方向·掌心法向 > 0.08”（否则就是手背朝物体），“物体中心到抓取中心 < 1 cm”。这两条正是针对上一版的缺陷写的回归。

### 5. SO-101 倒杯：在浏览器里做关节空间规划

`src/so101-pour.ts`（`ee22dbb`，Claude Opus 5.5 合著）。值得看的几处：

- `Planner.solve`（第 70-91 行）：4 个臂关节上的阻尼最小二乘，误差向量是“手内某点的位置 3 维 + 手的俯仰 1 维”，腕部滚转固定。无约束求解时在给定初值之外再撒 36 组初值（第 74 行）；沿直线插值时传 `maxJump = .3`，只接受离上一解足够近的解，防止肘部翻转（第 217 行）。
- 夹爪闭合量不是写死的：对活动爪的网格顶点做变换，二分 20 次找到“爪面刚好贴到杯壁”的关节角（第 139-152 行）。
- 抓取俯仰从 0° 试到 30°，取第一个“抓取位、低位待命、高位待命”都可达的（第 164-171 行）。
- 倾倒瞄准：迭代 3 次求“倾斜后杯口最低点”在手坐标系里的位置，把它对准接收杯上方（第 188-199 行）。
- 焊接约束在夹爪闭合的那一刻才计算相对位姿（`relPose`，第 272-280 行，手写四元数 `conj(q1)*q2`），所以杯子被“焊”在爪子实际所在的位置，而不是理想位置。
- 手臂由模型自带的位置执行器驱动，并记录实测与指令的最大偏差、实际达到的倾角（第 293-295 行）。

注释多次说明这是在移植一个叫 RAX 的外部项目的 `rax_subq.pour` 序列（第 1-3、52、154 行）。那份 Python 代码不在本仓库里，写于何时无法确定。

### 6. 紧凑回放：内容寻址去重 + 逐字节可验证的发布链

`scripts/compact_tabletop.py`（`3c4c58d`，`ee08183` 加固）：

- 每条自包含轨迹里都嵌着手的网格。转换时把网格抽出来，gzip（`mtime=0` 保证确定性）后以 SHA-256 命名存一份，轨迹里只留哈希（第 38-68 行）。并发写同一个网格是安全的，因为文件名就是内容。
- 写索引前对每一条做“还原后与原文件逐值相等”的校验（第 110-115 行），不相等直接抛错。
- `--pin` 步骤要求本地索引与已上传到 Hugging Face 指定 commit 的索引字节相同，才更新仓库里的快照（第 128-148 行）。
- 浏览器端：manifest 必须指向 40 位 commit SHA（不能是 `main`），每个文件校验长度和 SHA-256，解压限 64 MiB，每帧每个向量都检查形状和有限性（`src/tabletop-recordings.ts:13-28,30-45,90-97`）。校验失败时报错并提供 Retry，不会悄悄改成现场仿真。
- 为绕开 Hugging Face 的 CORS，Worker 提供同源只读代理，但只放行快照里列出的文件，回源后再校验一次哈希才写入边缘缓存，且不转发浏览器的任何凭据（`cloudflare/tabletop-recordings.ts:8-11,15,26-29`）。

可复算的数字：`config/tabletop-recordings.json` 里 100 条轨迹的 `bytes` 之和为 128,504,673，10 个网格之和为 4,181,476，合计 132,686,149，与文件内 `bytes` 字段一致；对比 `standalone_bytes` 1,077,069,342，缩小 87.7%。

### 7. Grid：一块画布、分块渲染、零拷贝传帧

`f4146b8`。25 个视图共用一个 `WebGLRenderer`，每个视图用 `setViewport`/`setScissor` 画到对应 DOM 格子的矩形里（`src/tabletop-renderer.ts:79-86`），避开浏览器对 WebGL 上下文数量的限制。Worker 把每条轨迹降到 10 Hz，打包成两个 `Float32Array` 并以 transferable 方式发回主线程（`src/tabletop.worker.ts:43-47`）；主线程每帧直接从扁平数组里按下标取数（`src/tabletop-grid.tsx:46-50`）。Worker 内只缓存 6 条完整轨迹（`src/tabletop.worker.ts:40-41`）。

## 验证与评测机制

**测试资产（都在仓库里，但我没有运行）：**

- pytest 8 个文件、27 个测试函数（含参数化）：配额分配、种子可复现、分片续跑/取消/损坏检测（`tests/test_generate.py`）、SubQ 请求契约（用 monkeypatch 假冒 HTTP，`tests/test_api.py:36-57`）、紧凑转换的无损性与篡改检测、发布指纹、品牌域名。
- Node 检查脚本 11 个（`scripts/check_*.mjs`），另有 `smoke_cloud.mjs`（真实云端冒烟，可选真实 Muse 调用）和 `check_subq.py`（加 `--send` 才真实调用 SubQ）：用 esbuild 现打包 TS 再在 Node 里跑真实的 MuJoCo WASM。`check_wasm.mjs:28-45` 对 14 个动作各跑一条 20 秒并断言 `valid` 和 `objective_pass`；`check_tabletop.mjs` 跑桌面场景并断言帧数、有限性、物体确实移动、倒珠子有留存。
- Playwright 5 个 spec、16 个 `test()` 声明（其中一个在 4 个阶段上循环，`tests/browser/recordings.spec.ts:103-104`，共 19 个用例）。AI 请求全部被 mock。
- 机械臂的验收阈值写在断言里：36 颗珠子至少 30 颗进接收杯、两个杯子都立着、杯子放回原位误差 < 1 cm、持握期间杯子相对爪子滑动 < 1 cm（`scripts/check_tabletop.mjs:55-60`）。

**文档里自报的结果**（`docs/dataset-pilot.md:30-31`）：pytest 41 通过、Playwright 19 通过、WebKit 10 通过。没有 CI 配置，没有提交任何测试日志，这些数字无法从仓库复现。

**“裁判”是什么：** 手部数据的 `objective_pass` 只是跟踪误差阈值，README 自己写明“is presently a tracking proxy”。桌面数据没有成功/失败判定，只记录 `goalDistance` 和留存珠子数。Worker 不重算物理，`valid` 等标志由客户端上报，Worker 只查类型和不变量（`cloudflare/worker.ts:123-126`）。

**已提交的结果物：**

- `config/tabletop-plan.json`：一次真实的 Muse Wonder 返回，含 `usage`（输入 231、输出 3,816、其中推理 1,135 token）。
- `config/data-catalog.json`：数据集目录 + 2 条 SubQ 原始返回。
- `config/tabletop-recordings.json`：100 条已发布桌面轨迹的清单（id 0–99，每条 361 帧；任务分布 倒 33 / 推 29 / 抓放 21 / 叠 17）。
- 4 个 GIF + `docs/media/previews.json`（记录每个 GIF 对应的轨迹哈希和帧号）。

轨迹本体不在仓库里（在 Hugging Face 和 R2 上），我没有联网核对。

## 赞助商工具的真实用法

**Meta Muse（真实调用，两处，都在 `cloudflare/worker.ts`）**

- 端点 `POST https://api.meta.ai/v1/responses`，`Authorization: Bearer MODEL_API_KEY`，`store: false`，用 `text.format = { type: 'json_schema', strict: true }` 约束输出。
- 手部方案 `metaPlan`（第 194-213 行）：模型默认 `muse-wonder-1.0`，环境变量可切到 `muse-spark-1.3`；要求 14–28 个 `{objective, amplitude, speed, phase}`，`max_output_tokens: 2048`。返回后再过一遍 `validateVariants`（第 23-29 行）。这些值只是“锚点”，浏览器再按种子抖动 ±15%/±10%/±0.25 rad（`src/wasm-engine.ts:70-72`）。
- 桌面方案 `tabletopPlan`（第 157-178 行）：固定 `muse-wonder-1.0`，`reasoning: { effort: 'low' }`，`max_output_tokens: 24000`，要求恰好 24 个变体，每个含任务、形状、8 个有界数值和一句理由。24 个锚点再由 `createCollection` 循环展开成 1,000 个场景，尺寸/质量/摩擦各乘 0.96–1.04 的抖动（`src/tabletop-scenarios.ts:74-83`）。
- 触发方式：手部界面的“Meta”按钮（`src/main.tsx:232`）或 `scripts/generate_muse.mjs`；都需要管理员令牌。
- 实际调用证据：`config/tabletop-plan.json`（14:47:04 PT 生成）。README 还称生产手部试跑用了 28 个 Muse 变体，那份方案不在仓库里，无法核对。
- 没有用到 Muse Spark 做审核、SAM、Muse Image，README 把它们列为计划。

**Subquadratic SubQ（真实调用，两处）**

- 端点 `POST https://api.subq.ai/v1/systemone`，模型 `subq-snap-1.1`。请求体是 `state`（说明 + 遥测）、`images`（最多 4 张 base64 PNG）、`questions`（一个 `choice` 题选动作类别，一个 `score` 题给协调性打 0–2 分）。本地版在 `backend/subq.py:44-58`（带 3 次指数退避重试和按请求哈希的磁盘缓存），云端版在 `cloudflare/worker.ts:179-193`（按哈希缓存到 R2）。
- 触发方式：只在旧的手部界面，用户点一次按钮，前端每隔 650 ms 截 4 张 384 px 宽的图连同关节角发出去（`src/main.tsx:154-170`、`src/renderer.ts:95-107`）。
- 实际调用证据：`config/data-catalog.json:87-177` 存了 2 条返回，都判为 `flex`（置信度 0.97 和 0.89），输入 2,120 和 2,338 token。两条都标注“source episode/run association not recorded”。
- 桌面操作和机械臂数据一次 SubQ 都没用过；界面上明确写“SubQ: Not reviewed”（`src/data-explorer.tsx:17`）。

**预算闸门**：Durable Object 里累计“预留金额”，桌面方案每次 0.50 美元、手部方案 0.10、SubQ 0.01，上限取 `AI_BUDGET_USD`（配置为 100），失败也不退（`cloudflare/worker.ts:151-156,162,185,198`）。这是本地记账，不是供应商账单。

**其他赞助商**：Gemini、MongoDB、Fetch.ai 在代码里没有出现。`google-deepmind` 只出现在 LEAP 模型的上游仓库地址里（`models/leap_hand/source.json:2`）。

## 与宣称不符 / 捷径 / 薄弱处

1. **最终的 `main` 很可能构建不过，默认页面起不来（推断，未运行）。** 合并 `184d458`（17:11，GitHub 网页解决冲突）在 `src/tabletop.worker.ts` 里保留了回放分支的函数体，却采用了机械臂分支的 import 行：文件第 1-3 行没有导入 `TabletopRecordings` 和 `withAbort`，而第 7、16、63 行在用它们。`npm run build` 是 `tsc -b && vite build`（`package.json:8`），类型检查会失败；即使绕过类型检查，worker 初始化时 `TabletopRecordings.open()` 会抛 `ReferenceError`，被第 64 行捕获后界面显示错误。同一次合并还造成：`simulateTabletop` 签名丢了 `signal` 参数而调用处仍传 3 个参数（`src/tabletop-physics.ts:28` 对 `src/tabletop.worker.ts:18`）；`TableEpisode` 类型丢了 `recording` 字段而 `src/data-explorer.tsx:17` 仍在读；`supersede()` 定义了但不再被调用（`src/tabletop.worker.ts:26,59-61`），等于撤销了 `ee08183` 的取消逻辑；`src/tabletop.tsx:10` 导入了 `Dropdown` 却在第 90 行用回原生 `<select>`。合并前的两个分支头（`2145e2c`、`9d990bd`）各自是自洽的。线上演示部署自哪个版本无法确定。
2. **“10 万条 20 秒轨迹”只是目标。** 仓库目录列出的已发布量是 100 条桌面 + 390 条手部（`config/data-catalog.json:46-47`，README:153-160）。390 条里只有 200 条是 20 秒，另外 190 条是 5 秒的旧试跑；桌面轨迹是 12 秒。10 万的依据是两处线性外推：原生手部“100 条 9.47 秒 → 10 万条约 2.6 小时”（README:218，基准数据未提交）；桌面“每条约 3.6 秒 → 10 万条约 100 小时、1.1 TB”，后者只存在于 `36520d7` 的 README，合并时已丢失。代码层面，手部生成器确实接受到 100,000（`backend/generate.py:98`、`cloudflare/worker.ts:90`），桌面方案上限是 5,000（`cloudflare/worker.ts:161`）。
3. **1,000 个桌面场景背后只有 13 组不同的 Muse 参数。** 用 `jq` 对 `config/tabletop-plan.json` 去掉理由后去重，24 个变体只剩 13 个，模型把一段 5 个变体重复了 3 遍（`config/data-catalog.json` 的 rationale 列表可见）。提示词要求四类任务各 6 个，实际是 倒 8 / 推 7 / 抓放 5 / 叠 4。`validateTableVariants`（`src/tabletop-scenarios.ts:66-73`）只查取值范围，不查重复和均衡。
4. **“抓取”和“倒水”都是辅助的。** 手的所有 geom 不参与碰撞（`src/tabletop-physics.ts:43`），物体靠 `weld` 约束跟着一个看不见的 mocap 载体走（第 49、55、107-108 行），手只是摆出姿势跟随；推的任务是一个 mocap 方块在推（第 50、111 行）。机械臂同样去掉了碰撞体并用焊接（`src/so101-pour.ts:117,120`）。“水”是 36 颗刚性小球。这些 README 和数据卡都如实写了，但 gallery 上“机器手仿真”的说法容易让人以为是接触抓取。
5. **桌面导出不含控制量。** 只有每个 geom 的位姿、接触数和几项抓取遥测，没有关节角、执行器指令和力（README:38 自述）。作为策略学习数据用途有限。
6. **“紧凑”格式仍然很大。** 去重的只是网格；轨迹仍是全精度 JSON 的位置加 3×3 旋转矩阵，平均 1.28 MB/条（128,504,673 ÷ 100）。按此外推 10 万条约 128 GB。手部 Parquet 格式是约 154 KB/条（README:156）。
7. **SubQ 的参与度很低。** 全部证据是 2 次手部截图分类，且没记录对应哪条轨迹。manifest 里的 `annotated` 计数初始化为 0 后从不更新（`cloudflare/worker.ts:99`）。
8. **评审过程不在仓库里。** 提交信息和 `docs/first-release.md:14-31` 的 16 行“发现—修复—回归测试”表说明评审是真实发生并被逐条响应的，但评审意见本身在 GitHub PR 上，我没有联网读取。评审者是人还是 AI 无法确定。能确定的是：PR #1/#2 由 Nayeon 合并，PR #3–#6 由 Masmedeam 自己合并；发现里有几条明显来自 Windows 环境（写死的 `.venv/bin/python` 路径、cp1252 编码导致哈希不同、“Windows re-verification requested”），其余多是竞态和状态一致性问题；机械臂分支的两次评审修复提交各距上一次提交约 23 分钟（16:00:59 → 16:24:40 → 16:47:32）。评审是 AI 辅助的（推断）。
9. **SO-101 倒杯移植自仓库外的代码。** 见亮点 5；`rax_subq.pour` 的来源和写作时间无法核实。
10. **文档已经和代码对不上。** README:46 说 Grid 用“one sequential physics worker”，代码是最多 4 个（`src/tabletop-grid.tsx:22`）；README:48 说用了样式下拉框，HEAD 是原生 select；README:42 的“Release status”仍是 PR #4 时的口吻。
11. **小的安全/卫生问题。** `wrangler.jsonc:4` 提交了 Cloudflare `account_id`（不算密钥，但没必要公开）。管理员令牌用 `!==` 比较（`cloudflare/worker.ts:39`），单一共享令牌存在 sessionStorage。全历史扫描没发现提交过密钥。`GET /api/tabletop/plans/latest` 不需要鉴权（第 37 行），只读、影响小。

## 可借鉴的做法

1. **让模型只出“有界参数”，物理和判定留给确定性代码。** JSON Schema 约束输出 → 服务器二次校验范围 → 作为锚点再做种子抖动 → 结果里保留 `planId/model/variant/rationale`。全链路可追溯，模型说错了也只是参数被拒。可以再加一步去重和配比检查，这是他们漏掉的。
2. **每条评审意见配一个不联网、不花钱的回归脚本。** `scripts/check_cloud.mjs` 用假的 R2、假的 Worker、可控的 `Date.now` 复现“两个标签页抢着取消/上传”这类竞态。这种脚本几十行，却让后面三个小时的快速改动有了底。
3. **一份 JSON 配置同时被 Python、浏览器、边缘函数读取**，并把跨语言必须一致的算法（配额、洗牌）写成可逐行对照的两份。服务器因此能独立复算预期值来校验客户端。
4. **发布数据时固定到不可变版本并逐字节校验。** manifest 只接受 commit SHA、文件按内容哈希命名、转换前后做无损比对、校验失败宁可报错也不静默降级。对“演示时到底放的是录像还是现算的”这种问题给出了可查的答案。
5. **第三方模型不进仓库，按固定 commit 拉取并保留许可证。** 运行时对 XML 打补丁来扩展模型，上游文件保持原样。
6. **反面教训：截止前后不要在 GitHub 网页上手工解决多文件冲突。** 两个各自通过测试的分支，合并后丢了两行 import，主干就坏了；合并后至少跑一次类型检查。另外，开发过程尽早进 git，否则“活动期间构建”这件事只能靠 lockfile 版本号这类旁证。
