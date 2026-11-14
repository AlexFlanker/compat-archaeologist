# Sisyphus（SIsyphus）代码考古报告

仓库：`aadityad12/Sisyphus`，HEAD = `81400f2`（main，2026-11-07 17:59 PT）。全部时间为太平洋时间（PT, UTC-8）。
方法：只读 `git` 命令 + 阅读源码，未执行仓库内任何代码。

## 一句话定位

一个本地运行的"三智能体剪辑流水线 + 用 Git 分支做 A/B 的技能文件自改进回路"：Creator（LLM 写 JSON 剪辑计划 → 固定的 ffmpeg 渲染器出 9:16 竖屏短片）、Reviewer（同一个 LLM 看成片给通过/打回+理由+标签）、Auditor（LLM 把失败聚类，改写 `skills/` 下的 Markdown 技能文件，提交到 `si/<agent>/<n>-<slug>` 分支，在留出素材上与现版本做影子 A/B，赢了 `git merge`，输了打 tag 后删分支）。全部 LLM 调用都走 Meta Model API 的 `muse-wonder-1.0`（`engine/sisyphus_engine/llm.py:14-15`）。回路在代码里是闭合的，但由人点按钮触发、样本极小，且仓库里没有提交任何运行结果。

## 仓库概况

- **提交**：全部 ref 共 160 个提交，其中 38 个 merge、122 个非 merge；main 可达 152 个，8 个不在 main 上（见"未合并分支"）。
- **作者**（`git log --all`）：
  - `smash <smash@LAPTOP-GJLPFUNP>` 85（72 非 merge + 13 merge）。
  - `aadityad12` 31 + `Aaditya Desai` 1（26+1 非 merge，5 merge）。仓库 owner。
  - `Tyler Darisme <a-Fig@users.noreply.github.com>` 20：17 个 GitHub PR merge + 3 个 squash（`ac97364` #1、`5cdbf5e` #3、`4b2555e` #16）。
  - `Harish Thanigaivel` 17（两个邮箱：本机 12、GitHub noreply 5；14 非 merge + 3 merge）。
  - `tthy-working` 6。
  - `smash` 很可能就是 Tyler Darisme 的本机 Git 身份（推断）：Tyler 名下的 squash 提交 `ac97364`、`5cdbf5e` 都带 `Co-authored-by: smash <smash@LAPTOP-GJLPFUNP>`，而 squash 的作者取 PR 发起人；`CLAUDE.md:70` 写的是 "Tyler's rules"。若成立，Tyler 一人占 105/160。
- **按作者的非 merge 增删行**（排除 lock 文件和 svg）：smash +17355/−3792，aadityad12 +3294/−818，Harish +2327/−231，tthy-working +1924/−726，Tyler（squash）+322/−0。
- **语言与体量（HEAD，168 个文件）**：
  - 自写代码：Python 引擎 3316 行（`engine/sisyphus_engine/**`），测试 1723 行（13 个文件 118 个 `def test_`），脚本 310 行，TS/TSX 5404 行，CSS 6021 行，Rust 82 行（`app/src-tauri/src/*.rs`），技能 Markdown 165 行，调研文档 663 行。
  - 生成/模板/资产：三个 lock 文件 7554 行（`Cargo.lock` 4818、`uv.lock` 1512、`package-lock.json` 1224）；Tauri 模板图标 16 个；`brand/` 下 28 个 logo 导出（7.1 MB，svg 每个约 0.8 MB，见 `e64c1e0` 提交说明）；测试夹具 562 行（`render_golden.json`、`whisper_cli_full.json`）。
  - 素材、转录、渲染结果、SQLite 库全部 gitignore（`README.md:32`），仓库里没有任何视频或运行产物。
- **分支**：远端除 main 外实际有 21 个分支（audit-tests、brand-assets、calibrated-styles、clip-lineage、creator-pipeline、editing-styles、fast-transcripts、favicon、footage、names、review-fixes、reviewer、reviewer-reason、showcase、styles-render、styles-ui、transcript-view、ui-cards-feedback、ui-polish、ui-redesign、workers-setting）；另有 4 个只在 merge 提交标题里出现、远端已删的分支：`brand-readme-colors`(#25)、`revise-rejected`(#39)、`revise-chain-fixes`(#41)、`empty-title-card`(#48)。任务描述里说 22 个，我数到的是 21 个加 `origin/HEAD`。
- **编码智能体证据**：
  - `Co-Authored-By: Claude Opus 5.5` 出现在 122 个非 merge 提交中的 111 个（另有 3 个 merge 也带）；空的初始提交 `1e6c1e5` 带 `Claude Sonnet 5.5`。
  - 4 个提交标题前缀 `[kimi k3.1]`（`eb834b1`、`1b9c8f1`、`9b25944`、`a35bd4f`，都在 Feed UI），无 Claude trailer；`91bd5d9` 标题写 "per Kimi's judge walkthrough"。
  - 评审用模型：`CLAUDE.md:77` 规定"每个代码 PR 交付前要过一次 Opus 或 sol review"；11 个提交标题是"Fix what the … review found"类（如 `1b8de85`、`597f9d9`、`68e37b8`、`bcea4c2`、`161be64`、`2d0e159`）。"sol" 是哪个模型我无法从仓库确定。
  - 多智能体协调：`AGENTS.md:7-13` 声明使用 Murmur（`a-Fig/murmur`，跨设备的编码智能体消息通道）；提交说明里出现会话名 exotic-dragonfly、merry-ukulele、hearty-ermine、clear-cloak（`597f9d9`、`638c992`、`experiments.py:137`）。
  - 已删的 `NAMES.md`（`ac97364` 加、`90fe0f7` 删）记录了 Codex(GPT)、Gemini、Kimi 并行起名。
  - 没有 `claude/`、`codex/` 这类分支前缀；分支全是功能名。
  - 无 trailer 的非 merge 提交共 11 个：Harish 6 个、kimi 4 个、引擎自己生成的 `b1711a0`（见亮点 1）。

## 架构与数据流

```
footage/*.mp4 + manifest.json(brief, kind, showcase)        scripts/fetch_footage.py (yt-dlp, 截前20分钟)
        │
        ▼  transcribe.py  faster-whisper small.en 词级时间戳，缓存 runs/transcripts/<stem>-<sha1>.json
        │  (Mac 上可先用 scripts/prewarm_transcripts.py 走 whisper.cpp 把同一个缓存文件填好)
        ▼
Creator  agents/creator.py  system = SYSTEM + skills/creator/*.md + 风格文件；user = brief + 带时间戳转录 + 4 张静帧
        │  muse-wonder-1.0, json_schema strict  → EditPlan(plan.py) → clamp_raw → sanitize
        ▼
render.py  snap_to_words → 每段一个 -ss 输入 → crop/fit/split 布局(+faces.py 人脸/镜头切分) → concat → 调色 → libass 烧字幕 → 720x1280 H.264
        ▼
Reviewer agents/reviewer.py  内联 MP4(base64) + 6 张静帧 + 成片时间轴上的台词 + 计划 + skills/reviewer/*.md
        │  → {approved, tags, reason}
        ├─ 通过 → Feed（人点赞/踩/评论）
        └─ 打回 → Rejected；jobs.revise() 带理由重排 Creator（≤3 次）
        ▼
store.py (SQLite runs/sisyphus.db: videos / comments / changes / settings / projects)
        ▼  failures.attribute_failure()  按 VISION 的表归因 Creator / Reviewer
Auditor  POST /audit → experiments.run_audit()
        │  auditor.cluster()（≥3 条同因）→ auditor.propose()（改写技能 Markdown）
        │  versioning.create_change_branch()  临时 index 提交到 si/<agent>/<n>-<slug>
        ├─ Creator 改动：留出素材 × {control=base 提交, candidate=分支}，冻结 Reviewer 评 → _decide()
        └─ Reviewer 改动：reviewer_ab 用两版 Reviewer 重评有人工投票的旧片，比与人一致率
        ▼
versioning.promote()  git merge --no-ff 到当前检出分支   /   roll_back()  打 rolled-back/<branch> tag 后删分支
        ▼
下一个任务 load_skills() 直接读工作区 skills/*.md → 新技能生效；showcase.on_promote() 用新版本重渲固定 brief
```

模块职责（均在 `engine/sisyphus_engine/`）：

| 模块 | 职责 | 关键位置 |
|---|---|---|
| `llm.py` | OpenAI SDK 指向 `https://api.meta.ai/v1`，统一 `complete_json`（strict JSON schema） | `llm.py:14-15, 24, 32-40` |
| `agents/__init__.py` | `load_skills(agent, ref)`：无 ref 读工作区，有 ref 用 `git ls-tree`/`git show` 读该提交的技能，不 checkout | `agents/__init__.py:12-24` |
| `agents/creator.py` | 拼 prompt、取 4 帧（时长的 15/40/65/90%）、调模型、校验计划、调渲染 | `creator.py:82-83, 94-95, 112` |
| `plan.py` | `EditPlan`/`Segment` pydantic 模型 + 手写 strict schema + 越界钳制 | `plan.py:19-48, 51-90, 93-117` |
| `render.py` | 确定性 ffmpeg 渲染器 | `render.py:243-285` |
| `faces.py` | OpenCV Haar 人脸定位、按人脸算裁剪框、ffmpeg scene 分镜 | `faces.py:35-48, 51-62, 66-80` |
| `transcribe.py` | faster-whisper，cuda→cpu 回退，按路径+大小+mtime 缓存 | `transcribe.py:24-28, 32-35` |
| `agents/reviewer.py` | 评审 prompt、9 个失败标签、理由过短重问、视频被拒时退回静帧 | `reviewer.py:30, 172-185, 196-205` |
| `failures.py` | 失败归因三规则 | `failures.py:11-26` |
| `agents/auditor.py` | 聚类与提案两个 prompt + schema，限制只能写 `skills/<agent>/*.md` | `auditor.py:150-179, 207-218, 221-265` |
| `experiments.py` | 审计一轮、留出集选择、A/B 判定、晋升/回滚 | `experiments.py:45-63, 66-147, 203-253` |
| `compare.py` | 平局时冻结 Reviewer 两两对看（随机 A/B 顺序） | `compare.py:48-82` |
| `reviewer_ab.py` | Reviewer 改动的 A/B：与人工投票一致率 | `reviewer_ab.py:31-45, 99-128` |
| `versioning.py` | agent 版本 = 触及其路径的最后一次提交短 hash；分支/合并/回滚 | `versioning.py:14-19, 75-93, 100-113` |
| `jobs.py` | 线程池、可在线调的并发槽、重启续跑、打回重试链 | `jobs.py:27-53, 122-135, 162-181` |
| `styles.py` | 风格库（Creator/Reviewer 各一份文件）、旧名映射、人工新增风格直接提交 | `styles.py:24-29, 95-106, 109-141` |
| `showcase.py` | 固定 brief 在每个 Creator 版本下渲染，做演示用的前后对比 | `showcase.py:37-57, 60-66` |
| `cuts.py` | "保留/剪掉"转录视图，只读缓存不触发 Whisper | `cuts.py:21-48, 54-66` |
| `projects.py` | 项目=素材子目录+视频归属；技能和 A/B 全局共享 | `projects.py:33-39` |
| `server.py` | FastAPI，端口 8765，CORS 只放 Vite 与 Tauri 源 | `server.py:19, 135-147, 235-246, 277-290` |

前端 `app/src/`（React 19 + Vite，2 秒轮询 `usePoll`）：Studio（发任务、选风格、调并发）、Feed/Rejected（`ClipCard`、反馈窗口）、Versions（Auditor 面板、A/B 结果、diff）、Showcase、Styles、`Lineage`（重试链历史）、`CommandPalette`。Tauri 壳只开窗口并拉起引擎（`app/src-tauri/src/lib.rs:21-49`），`engine_dir()` 是编译期路径（`lib.rs:16-18`）。

## 实现时间线

### 每小时提交数（作者时间，全部 ref）

| 小时 (PT) | 全部 | 非 merge |
|---|---|---|
| 11 | 9 | 9 |
| 12 | 21 | 18 |
| 13 | 43 | 38 |
| 14 | 53 | 32 |
| 15 | 11 | 9 |
| 16 | 14 | 10 |
| 17 | 9 | 6 |
| 合计 | 160 | 122 |

- 10:45 之前：0 个提交。最早是 `1e6c1e5` 11:20（空的初始提交）。
- 活动日之后（11-08 起）：0 个提交。最晚是 `81400f2` 17:59。
- 16:45:01 之后共 15 个提交，17:00 之后 9 个。注意 `VISION.md:132` 写的是"提交截止 5:00 PM PT"，与简报里的 16:45 不同。
- 作者时间与提交时间不一致的只有 6 个，差 1–4 分钟（`69bf957`、`f38ce74`、`f501a4e`、`61b023b`、`0d6d6d7`、`6e1bcbf`），没有回填日期的迹象。
- 两段空档：14:50–15:20、16:01–16:17 没有任何提交。

### 分阶段时间线

| PT | 提交 | 作者 | 增加/重构 | 规模 |
|---|---|---|---|---|
| **阶段 0 起名与设计 11:20–11:49** | | | | |
| 11:20 | `1e6c1e5` `3f7badb` | aadityad12 | 空初始提交；`mur init` 写入 AGENTS.md/CLAUDE.md 的 Murmur 段 | +14 |
| 11:22–11:48 | `6e1bcbf`…`77330a7`（`names` 分支 6 个） | smash | NAMES.md，VISION.md 逐条定下三智能体、失败归因、聚类、Git 版本化、影子 A/B | +164 |
| 11:49 | `ac97364` (#1 squash) | Tyler | 上面 6 个提交 squash 进 main | +161 |
| **阶段 1 骨架到闭环 12:06–12:38** | | | | |
| 12:06 | `ced93f5` | smash | 脚手架：Tauri 模板 + React + Python 引擎桩 + `failures.py` + 测试 | 55 文件 +7632，其中 lock 文件 6846 行 |
| 12:21 | `5cdbf5e` (#3 squash) | Tyler | CI、CLAUDE.md 开发约定、PR 模板 | +158 |
| 12:19 | `69bf957` | smash | Creator 流水线整套：`llm` `plan` `render` `transcribe` `media` `store` `jobs` + API | 16 文件 +1524（含 uv.lock 650） |
| 12:21 | `e02dd7f` | smash | UI：Studio/Feed/Rejected/Versions | +977 |
| 12:26 | `08e62ee` | smash | Auditor 回路：`experiments.py`、聚类/提案、临时 index 建分支、A/B 判定 | +643 |
| 12:28 | `cc8a075` | smash | fit 布局、钳制模型越界、重启续跑 | +45 |
| 12:30 | `b1711a0` | smash（引擎生成） | **Auditor 的第一条技能改动**（`skills/creator/editing.md`） | +13/−3 |
| 12:33 | `b9fd26f` | smash（引擎生成） | `Promote si/creator/1-…: it won its shadow A/B` | merge |
| 12:33–12:35 | `0f85edb` `60677d4`（`reviewer` 分支） | aadityad12 | 真正的 Reviewer（内联视频+静帧+标签）、Reviewer 的影子 A/B | +523 |
| 12:35–12:38 | `47cc2ba` `0f9fffd` `ed3db17` `1b8de85` | smash | 修 CRLF；合入 reviewer；A/B 期间冻结 Reviewer；Opus 评审修复（UTF-8、判定加锁、merge 失败 abort） | +177 |
| **阶段 2 跑真数据、补素材与展示 12:42–13:38** | | | | |
| 12:54 | `2f9de25` | smash | 留出集优先选与失败同类（talk/interview）的素材 | +26 |
| 12:57 | `473683f`（`footage`） | aadityad12 | `fetch_footage.py` + `footage_sources.json`（yt-dlp） | +135 |
| 13:07 | `921af4b` | smash | API 超时 600s→180s | +2 |
| 13:13 | `7cfe7b8`（`showcase`） | aadityad12 | Showcase：固定 brief × 每个 Creator 版本 | +591 |
| 13:18–13:22 | `bfe1e31` `58c7c62`（`transcript-view`） | Harish | `cuts.py` + Transcript 视图，GET 里绝不触发转录 | +407 |
| 13:23 | `9b99711` | smash | 并发数可由环境变量设定 | +3 |
| 13:29 | `d6876b5`（`reviewer-reason`） | aadityad12 | 理由只有一个标签时重问一次 | +41 |
| 13:38–13:43 | `a711c7e` `33acaab`（`fast-transcripts`） | Harish | whisper.cpp 预热脚本 + 13 个测试 | +729 |
| **阶段 3 并行打磨 13:37–14:25** | | | | |
| 13:37–14:16 | `eda0149`…`4dbd90c`（`ui-polish`，32 个非 merge 提交 + 3 个 merge） | aadityad12 / smash / Harish / kimi | 拆 CSS、Loop 头部、Feed.tsx、ClipCard 样式、Showcase 公平对比 (#9)、人工裁决按钮 | 最大 `8619034` +835、`66121db` +680 |
| 13:39–13:50 | `597f9d9` `975e791` `d7cff5c` `d11fbbe`（`review-fixes`） | aadityad12 | sol 评审复现的 3 个竞态 + 1 个泄漏 | +132 |
| 13:39 | `20c5537` | smash | 存下实际渲染用的切点 `rendered_segments` | +16 |
| 13:43 | `037a013` | smash | `compare.py`：通过数打平时两两对看 | +198 |
| 13:53 | `186cbe4` | smash | split 布局、zoom/crop_y | +35 |
| 14:03 | `e1198ce` | smash | `faces.py`：按段人脸跟踪裁剪 | +134 |
| 14:12 | `16d4fb3` | smash | A/B 片子没提交完之前不判定（`expected`） | +17 |
| 14:19 | `2d51f1b` | smash | 段内按镜头切分，各自取景 | +66 |
| 14:23–14:25 | `8e6f71f` (#6) `e801673` (#12) | Tyler | creator-pipeline、ui-polish 合入 main | merge |
| **阶段 4 编辑风格 14:24–14:50** | | | | |
| 14:24–14:37 | `62ef266` `0427312` `23f5ccd` `78ce5c4`（`styles-ui`） | smash | Studio 风格选择、Styles 页 | +829 |
| 14:25–14:28 | `9162ec8` `048d012`（`styles-render`） | Harish | 渲染旋钮：punch、字幕大小/颜色/位置/大写、调色、变速 + golden 夹具 | +496 |
| 14:25–14:41 | `dcb486e`…`bcea4c2`（`editing-styles`） | smash | `styles.py`、Auditor 的 style/shared/new_style 三类、4 个起始风格、两轮 Opus 修复 | `dcb486e` 24 文件 +590 |
| 14:25 | `e64c1e0`（`brand-assets`） | tthy-working | logo 导出与品牌指南 | 29 文件 |
| 14:32–14:33 | `6ad5a63` `8154a69`（`audit-tests`） | Harish | `run_audit` 端到端测试（针对 A/B 竞态） | +128 |
| 14:34–14:50 | #8 #11 #22 #18 #23 #25 | Tyler | 六个 PR 依次合入 | merge |
| **阶段 5 校准风格、项目、UI 重做 15:20–16:01** | | | | |
| 15:20–15:26 | `c82bdcf` `754e96f` `0fd343b` `63baa19`（`calibrated-styles`，#30） | smash | 4 个风格改名重写 + 新增 2 个；punch 上限 2→1.3；字幕避开平台 UI 区；调研报告入库 | +871 |
| 15:33–15:45 | `f38ce74` `f501a4e` `161be64` `2d0e159`（`ui-redesign`，#32） | smash | `projects.py`；整套 UI 重做（侧边栏、命令面板、设计 token） | `f501a4e` 26 文件 +6110/−2585 |
| 15:56 | `5eb5b7b`（`favicon`，#34） | smash | favicon | +6 |
| **阶段 6 并发与打回重试 16:17–16:45** | | | | |
| 16:17–16:20 | `cac259d` `a2bf10c`（`workers-setting`，#37 16:28） | smash | `_Slots` 可在线调并发，默认 6，存 settings 表 | +265 |
| 16:30–16:35 | `61b023b` `0d6d6d7` `afe637d`（`revise-rejected`，#39 16:40） | smash | 打回的片带理由重交 Creator，≤3 次；失败按链只计一次 | +261 |
| **阶段 7 16:45 之后** | | | | |
| 16:45–16:48 | `a03697d` `c0d612f`（`revise-chain-fixes`，#41 16:53） | smash | 重试链的取消/再重试边界 | +116 |
| 16:50–16:58 | `58773be` `4a3e37d` `04e5121`（`ui-cards-feedback`，#43 17:09） | tthy-working | 简化卡片 + 反馈窗口（评论可绑定片中时刻） | +1547/−684 |
| 17:07–17:11 | `14c6d46` `883780c` | tthy-working | 浅色主题、侧边栏 logo —— **未合并** | +275 |
| 17:24–17:35 | `0acc363` `da0b21d` `d2d20d6`（`clip-lineage`，#46 17:36） | smash | `Lineage.tsx`：每个片的历次尝试历史（纯前端视图） | +1382 |
| 17:45 | `2f61b43`（#48 17:59） | smash | 标题为空时回退显示 brief | +4 |

### 16:45 时 main 上有什么

16:45 时 main 的 HEAD 是 `b24e915`（#39，16:40 合入）。此时已具备：三智能体、Auditor 回路与两种 A/B、平局对看、Showcase、转录视图、whisper.cpp 预热脚本、人脸/镜头取景、6 个编辑风格与风格级 A/B、调研文档、项目、重做后的 UI、在线并发设置、打回重试。

16:45 之后才进 main 的：重试链边界修复（16:53）、新卡片与带时刻的反馈窗口（17:09）、片子历史 Lineage（17:36）、空标题回退（17:59）。引擎层在 16:45 之后只有 `a03697d`/`c0d612f` 两个提交（`jobs.py`、`store.py`、测试）；其余都是前端。

### 未合并分支

- `ui-cards-feedback`：尖端 2 个提交 `14c6d46`（浅色主题、`theme.ts`、`Wordmark.tsx`）和 `883780c` 没进 main；HEAD 的文件列表里没有 `app/src/theme.ts`。前 3 个提交经 #43 合入。
- `names`：6 个提交本身不在 main 的祖先链上，但内容经 #1 squash 进了 main（`ac97364`），其后 NAMES.md 被 `90fe0f7` 删除。
- 其余 19 个远端分支的尖端都是 main 的祖先（`git branch -r --merged main`）。

### 分支与归属

| 分支 | 主要作者 | 承载内容 | 进入 main 的路径 |
|---|---|---|---|
| names | smash | VISION/NAMES | #1 squash 11:49 |
| creator-pipeline | smash | Creator、渲染器、Auditor 回路、对看、人脸取景 | #6 14:23（PR 共 32 个非 merge 提交：smash 23、aadityad12 9） |
| reviewer | aadityad12 | Reviewer + reviewer_ab | 并入 creator-pipeline 12:35（`0f9fffd`） |
| footage | aadityad12 | 素材清单与下载脚本 | 并入 showcase 13:10（`c7eca03`） |
| showcase | aadityad12 | Showcase | creator-pipeline 在其上快进（`1a4b6ad` 的父提交是 `7cfe7b8`） |
| reviewer-reason | aadityad12 | 理由过短重问 | 并入 creator-pipeline 13:38（`a698d93`）和 review-fixes |
| review-fixes | aadityad12 | 竞态修复 | 并入 creator-pipeline 14:12（`b28d40f`） |
| ui-polish | aadityad12 + smash + Harish + kimi | UI 打磨、Showcase 公平性 | #12 14:25（独有 32 个非 merge 提交：aadityad12 15、smash 12 其中 4 个 kimi、Harish 5） |
| transcript-view | Harish | cuts.py、Transcript 视图 | #8 14:34 |
| fast-transcripts | Harish | whisper.cpp 预热 | #11 14:34 |
| audit-tests | Harish | run_audit 端到端测试 | #22 14:41 |
| brand-assets | tthy-working | logo | #18 14:44 |
| styles-render | Harish | 渲染旋钮 | 并入 editing-styles（`b1729ab`、`6d78faf`） |
| styles-ui | smash | 风格 UI | 并入 editing-styles（`4d115bb`、`ffbf67c`、`d0a9932`） |
| editing-styles | smash | 风格引擎与 Auditor 改造 | #23 14:44（11 个非 merge 提交：smash 9、Harish 2） |
| calibrated-styles | smash | 风格重写与调研 | #30 15:27 |
| ui-redesign | smash | 项目 + UI 重做 | #32 15:48 |
| favicon | smash | favicon | #34 16:01 |
| workers-setting | smash | 在线并发 | #37 16:28 |
| ui-cards-feedback | tthy-working | 新卡片/反馈窗口（尾部浅色主题未合） | #43 17:09 |
| clip-lineage | smash | Lineage 历史视图 | #46 17:36 |

所有 PR 都是同仓库分支（`from aadityad12/<branch>`），全部由 Tyler 在 GitHub 上合并；集成手法是"功能分支互相 merge 成一个大分支，再开一个 PR 进 main"。

### 结构性调整

- **评审者从桩到真**：`ced93f5` 里 `reviewer.review` 直接 `raise NotImplementedError`，12:33 的 `0f85edb` 才换成真模型调用；在此之前裁决靠 `POST /videos/{id}/review` 从外部写入。
- **A/B 判定三次加码**：`08e62ee` 只比通过数；`2f9de25` 让留出集与失败同类；`037a013` 加平局对看；`16d4fb3` 加 `expected` 防止第一条片子出结果就判定。
- **取景三步走**：模型凭 4 张静帧给 `crop_x` → `186cbe4` split 布局 → `e1198ce` Haar 人脸定位 → `2d51f1b` 段内按镜头切分。每一步的提交说明都引用了上一轮真实 A/B 的失败现象。
- **风格改名重写**：`dcb486e` 的 simple/polished/brain-rot/artsy 四个文件在 55 分钟后被 `c82bdcf` 全部删除，换成 6 个描述性名字；`styles.py:24-29` 的 `RENAMED` 让旧片的标签仍能映射。`Segment.punch` 上限从 2 收到 1.3（`plan.py:15-16`）。
- **UI 两次大改**：`eda0149` 把 App.css 拆成每页一个样式表；`f501a4e` 单提交重做全部页面（+6110/−2585）。
- **线程池模型更换**：`ThreadPoolExecutor(max_workers=2)` → 大线程池 + 可变槽位计数器（`cac259d`，`jobs.py:27-53`）。
- **删除**：NAMES.md（`90fe0f7`）；Versions 的 Promoted/rolled back 框（`04e5121`）；顶栏通过率（`58773be`）。

### 功能模块上线顺序

failures 归因(12:06) → Creator/渲染/转录/存储/任务(12:19) → UI(12:21) → Auditor 回路(12:26) → Reviewer(12:33) → Reviewer A/B(12:35) → 素材脚本(12:57) → Showcase(13:13) → 转录视图(13:18) → whisper.cpp 预热(13:38) → 平局对看(13:43) → split 布局(13:53) → 人脸跟踪(14:03) → 镜头切分(14:19) → 风格引擎/渲染旋钮/风格 UI(14:24–14:27) → 风格校准(15:20) → 项目(15:33) → UI 重做(15:33) → 在线并发(16:17) → 打回重试(16:30) → 反馈窗口(16:50) → Lineage(17:24)。

## 工程亮点

### 1. 用 Git 本身做"技能版本库"，A/B 两臂靠 `git show <ref>` 读技能，不动工作区

- 是什么：Auditor 的每条改动是一个真正的 Git 提交；两臂并行渲染时，对照臂读 base 提交的技能、候选臂读分支上的技能，都不需要 checkout。
- 为什么巧：正在跑的任务从工作区读技能，如果为了建分支去切换工作区，会污染在跑的任务。这里用 plumbing 在临时 index 里拼树。
- 证据：`versioning.py:75-93`（`08e62ee` 引入）

```python
env = {"GIT_INDEX_FILE": index}
_git_env("read-tree", base, env=env)
for path, content in files.items():
    blob = _git_env("hash-object", "-w", "--stdin", input=content)
    _git_env("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
tree = _git_env("write-tree", env=env)
commit = _git_env("commit-tree", tree, "-p", base, "-m", message)
_git_env("update-ref", f"refs/heads/{branch}", commit)
```

  读取侧是 `agents/__init__.py:22-24`（`git ls-tree` + `git show ref:path`）。晋升 = `git merge --no-ff`，失败时 `merge --abort`（`versioning.py:100-107`）；回滚 = 打 `rolled-back/<branch>` tag 再删分支，试过的东西不丢（`versioning.py:110-113`）。
- 仓库历史里留下了一次真实运行的痕迹：`b1711a0`（12:30:26，无 Claude trailer，提交说明就是模型写的 rationale）和 `b9fd26f`（12:33:46，标题正是 `promote()` 的默认消息）。`47cc2ba` 随后修了这次运行暴露的 Windows 文本管道把 LF 变 CRLF 的问题（`versioning.py:57-59`）。

### 2. A/B 的评委独立性设计

- Creator 改动由"实验开始那一刻的 Reviewer 提交"来评，实验期间 Reviewer 即使被改也不影响：`experiments.py:116` 把 `agent_version("reviewer")` 展开成完整 hash，写进每条 A/B 视频的 `reviewer_ref`，`jobs.py:244-252` 评审时带上。
- Reviewer 改动不自评：两版 Reviewer 重评已有人工投票的旧片，比谁与人一致得多（`reviewer_ab.py:63-74, 114-115`）；不渲染新片，影子裁决只写进 change 的 results。
- 风格拆成两份文件（Creator 的"怎么剪"、Reviewer 的"什么算好"），理由写在 `styles.py:10-12`：Creator 的改动不能靠降低评审标准来赢。新风格的 A/B 中，候选臂用新风格、对照臂用 Auto（`experiments.py:150-161`）。
- 平局对看时两条片随机编为 A/B，结果再映射回臂名，防位置偏好（`compare.py:57-61, 76-77`，`037a013`），并有专门的测试 `test_compare_maps_shuffled_labels_back_to_arms`。

### 3. "不要过度反应"落成了具体的计数规则

- 聚类门槛 `MIN_CLUSTER=3`（`auditor.py:15, 157, 167`）；模型返回的 id 要过滤成已知失败。
- 已被在测或已晋升改动消耗的失败不再重复使用（`experiments.py:38-42`）；被回滚的旧提案会写进下一次提案的 prompt，要求不要重复（`auditor.py:232-236`）。
- 同一 brief 被反复打回只算一次 Creator 失败，避免一条难片自己凑够 3 条（`store.py:221-229`，`0d6d6d7`）。
- A/B 片和 Showcase 片是"测量"，既不进失败池也不重试（`store.py:223`、`jobs.py:138-149`）。
- 留出集排除失败来源素材、优先同类素材、再优先没用过的（`experiments.py:58-62`，`2f9de25`）。

### 4. 确定性渲染器 + golden 夹具守住"默认值不改变旧渲染"

- 渲染器是一条纯 ffmpeg `filter_complex`：每段一个 `-ss/-t` 输入（长素材也快，`render.py:256-258`）、每段独立布局、切点 40 ms 音频淡入淡出防爆音（`render.py:17, 269`）、先调色后烧字幕保证字幕颜色不被滤镜改（`render.py:273-274`）。
- 切点吸附到词间静音，不切半个词（`render.py:46-56`）；字幕按标点和 0.35 s 停顿分块（`render.py:70-81`）；karaoke 是每个词一条 ASS 事件并内联改色（`render.py:114-120`）；超长单词按估算宽度缩字号（`render.py:129-141`，`8bfa940`）。
- Harish 在加 6 类旋钮时，把 `01c6e37` 时 5 个计划交给 ffmpeg 的完整参数和 `captions.ass` 固化为 `engine/tests/fixtures/render_golden.json`，测试用 monkeypatch 截住 `subprocess.run` 逐字比对（`test_render_knobs.py:12-14, 36-57`，`9162ec8`）。不需要真跑 ffmpeg 就能证明重构没改输出。

### 5. 取景：从"让模型猜 crop_x"到"渲染器自己找脸、按镜头分段"

- `faces.locate` 在一段内取 4 帧，Haar 检测取最大脸，三个量各取中位数（`faces.py:35-48`）；`crop_on_face` 按"脸占画面高度的比例"反推裁剪框并限制 1–4 倍（`faces.py:51-62`）。
- `faces.shots` 用 ffmpeg `select=gt(scene,0.2),showinfo` 从 stderr 解析 `pts_time` 找镜头边界，短于 0.5 s 的并入前一镜头（`faces.py:66-80`）。
- `_layout` 对每个镜头单独处理：有脸就按计划布局居中，没脸（幻灯片、B-roll）就整帧 fit 且不做 punch（`render.py:222-240`）。
- 提交说明给了具体动机：模型凭 4 张小图定位差约 150 px（`e1198ce`），一个裁剪框套整段会在切到主持人时拍到空桌子（`2d51f1b`）。

### 6. whisper.cpp 预热脚本：换引擎但复用同一个缓存键

- 脚本不改引擎，只把结果写到 `transcribe._cache_path()` 给出的同一路径；函数是 import 而不是复制，键不会漂移（`prewarm_transcripts.py:32, 147-153`）。写入用 tmp + `replace` 原子替换。
- 难点在词级时间：whisper.cpp 给的是子词 token。`convert()` 用 DTW 时间（`-dtw small.en`，且必须 `-nfa` 关 flash attention 否则没有 DTW 输出，`prewarm_transcripts.py:129-136`）当词尾，词首取上一词词尾或最多回退 0.6 s；标点不拉长词尾；强制词序单调不重叠（`prewarm_transcripts.py:77-91`）。
- 13 个测试 + 一份真实 `whisper-cli --output-json-full` 夹具（`engine/tests/test_prewarm.py`，`a711c7e`、`33acaab`）。

### 7. 可在线调整的并发槽与重启续跑

- `ThreadPoolExecutor` 不能改大小，于是线程池开到 32，另用条件变量实现槽位计数：调小让在跑的跑完，调大立刻放行排队的（`jobs.py:27-53, 63`，`cac259d`）。值存 settings 表，保存与生效在同一把锁下（`jobs.py:74-81`，`a2bf10c`）。
- 引擎启动时把 `queued/creating` 的任务重排、把渲染完但没裁决的重审、把旧的打回重新送修（`jobs.py:122-135`）。README 写明开发时 `--reload` 会杀掉在跑的任务（`README.md:49`）。

## 验证与评测机制

- **单元/集成测试**：13 个文件 118 个测试，全部 mock 掉模型调用。覆盖 A/B 判定各分支（多过/平局/平局对看/等裁决/人工票覆盖，`test_experiments.py:39-132`）、`run_audit` 端到端含片子崩溃和提交中断（`test_experiments.py:238-270`）、Reviewer A/B 含"运行中来了新票"（`test_reviewer_ab.py:100`）、重试链 15 个场景（`test_revisions.py`）、槽位（`test_workers.py`）、渲染 golden、预热转换、风格、项目、Showcase。`test_reviewer.py:33-41` 用 ffmpeg `lavfi testsrc` 现造 3 秒片子。
- **CI**：`.github/workflows/ci.yml` 两个 job：`uv sync --locked && uv run pytest`（先 apt 装 ffmpeg）和 `npm ci && npm run build`（tsc + vite）。不构建 Tauri。我没有运行测试，无法确认是否全绿。
- **产品内的评测机制**（即 A/B 本身）：
  - Creator 改动：`AB_SIZE=3` 条留出素材 × 2 臂（`experiments.py:21`）；人工票优先于 Reviewer 裁决（`experiments.py:164-168`）；崩溃计入该臂分母（`experiments.py:213-215`）；候选严格多过才晋升，平局进对看，对看胜>负才晋升（`experiments.py:232-241`）。
  - Reviewer 改动：至少 4 条、至多 8 条有人工票的留出片（`reviewer_ab.py:24-25`）；一致数严格更多才晋升。
  - Showcase：manifest 里 `showcase: true` 的 2 条 brief（`scripts/footage_sources.json`，22 条素材中 2 条；15 条 talk、7 条 interview）在每个 Creator 版本渲染一次，`skills_ref=version` 保证可重现该版本（`showcase.py:45-57`）。
- **提交进仓库的结果产物**：没有。`runs/`（数据库、渲染、转录）和 `footage/` 都被忽略。仓库里能复核的"系统真的自改过"的证据只有 `b1711a0` + `b9fd26f` 这一对提交。
- **可从仓库复现的数字**：没有任何性能或质量数字可以只凭仓库复现。47 s vs 282 s、DTW 词尾中位误差 0.01 s、三次平局比分（2/3 v 2/3、1/3 v 1/3、1/4 v 1/4）都只出现在 README、提交说明和注释里（`README.md:34`、`a711c7e`、`compare.py:4-6`）。

## 赞助商工具的真实用法

| 赞助商工具 | 是否调用 | 细节 |
|---|---|---|
| Meta Model API / `muse-wonder-1.0` | 是，唯一的模型后端 | OpenAI Python SDK，`base_url=https://api.meta.ai/v1`，密钥 `MODEL_API_KEY`，超时 180 s、重试 3 次（`llm.py:14-24`）。统一走 `chat.completions.create` + `response_format={"type":"json_schema", strict: True}`（`llm.py:35-39`）。 |
| Gemini | 否 | 只在已删的 NAMES.md 里作为起名参与者出现。 |
| MongoDB Atlas / MCP | 否 | 存储是本地 SQLite。 |
| Subquadratic SubQ | 否 | 无任何引用。 |
| Fetch.ai uAgents / Agentverse / ASI:One | 否 | 无任何引用。 |

Meta 模型的 5 类调用点：

1. Creator 写计划：文本（brief + 时间戳转录）+ 4 张 `image_url` data URL（`creator.py:85-94`）。
2. Reviewer 裁决：文本 + `video_url` data URL（整段 MP4 base64，上限 45 MB）+ 6 张静帧（`reviewer.py:90-94, 168-171, 199`）；模型返回 `BadRequestError` 时去掉视频只用静帧重试（`reviewer.py:200-205`）。
3. Reviewer 理由过短时带提示重问一次（`reviewer.py:172-185`）。
4. 平局对看：一次请求里放两段视频（`compare.py:62-75`）。
5. Auditor 聚类与提案：纯文本（`auditor.py:163, 237-239`）。

三个"智能体"是同一个模型配不同的 system prompt 与技能文件，没有智能体框架。

## 与宣称不符 / 捷径 / 薄弱处

**关于"自改进"：回路在代码里是闭合的，但要注意以下边界。**

- **收集的信号**：Reviewer 的 `approved/reason/tags`、人的赞/踩（`human_liked`）和评论，全在 `runs/sisyphus.db` 的 `videos`/`comments` 表（`store.py:17-48`）。
- **被更新的东西**：只有 `skills/<agent>/` 下的 Markdown（含 `styles/*.md`）。`auditor._file_name` 拒绝任何非 `.md` 文件名（`auditor.py:207-218`），写入路径固定是 `skills/{agent}/{name}`（`auditor.py:252`）。`VISION.md:77` 说 Auditor 能改"技能、prompt、工具和剪辑软件"，代码里做不到后三样。
- **后续运行确实读到更新**：晋升是 merge 进当前检出分支，下一个任务的 `load_skills()` 直接读工作区文件（`agents/__init__.py:18-21`）。这条链路成立。
- **没有数值型的"学习到的校准"**。`calibrated-styles` 分支是人/编码智能体根据网络调研重写风格文件（`c82bdcf`），调研文档自己写明"多数来源是工具厂商博客，数字只是起点"（`docs/research/README.md:7`）；不是回路学出来的。
- **触发是手动的**：只有 `POST /audit`（`server.py:277-290`），由 Versions 页的 "Run Auditor" 按钮或命令面板发起（`Versions.tsx:309, 348`、`App.tsx:177-185`）。没有定时器或失败数阈值自动触发。UI 的 idle 文案是 "watching for failures"（`Loop.tsx:11`），实际并不在监视。
- **样本极小**：默认 3 条素材 × 2 臂，判据是通过数严格多 1 条即可；评委是带噪声的 LLM。提交说明自己记录了连续三次平局才加的对看（`037a013`）。
- **留出集可能不留出**：`picked = (fresh or items)[:n]`（`experiments.py:62`），没有新素材时会回退到包含失败来源素材的全集。
- **仓库里唯一的一次晋升发生在真 Reviewer 存在之前**：`b9fd26f` 在 12:33:46，而那条分支上的 `reviewer.review` 当时还是 `raise NotImplementedError`（`git show b1711a0:engine/sisyphus_engine/agents/reviewer.py`），Reviewer 在 12:35 的 `0f9fffd` 才合入。所以那次 A/B 的裁决是经 `POST /videos/{id}/review` 从外部写入的（推断：人或编码智能体充当评审；`0f85edb` 的标题是"so videos get a verdict without a human stand-in"）。
- **后续的晋升没进仓库**：`2d51f1b` 的说明提到"the promoted face-first skill turned track_face on"，但 `skills/` 的历史里除 `b1711a0` 外没有第二条引擎生成的提交，HEAD 的 `skills/creator/editing.md` 的取景段落也不含 `track_face`。按 `README.md:51` 的建议，演示是在单独的 worktree 上跑的，那边的晋升没有推上来（推断）。因此演示中展示的"版本变好"无法从仓库核对。
- **真正让片子变好的大改动是人做的**：split 布局、人脸跟踪、镜头切分、风格重写都是编码智能体在看了 A/B 结果后写的渲染器和技能改动，属于"外层人工回路"。

**其他**

- **whisper.cpp 不在引擎路径里**。引擎转录用 faster-whisper（`transcribe.py:21-28`，依赖在 `pyproject.toml`）；whisper.cpp 只是 Mac 用户可选的预热脚本，需要自己 `brew install whisper-cpp`。47 s / 282 s 没有基准脚本或日志。
- **Creator 的职责被 VISION 夸大**：`VISION.md:30` 写"音乐、素材"，渲染器没有音乐、B-roll 或任何外部素材；片段选择完全由一次 LLM 调用完成，没有独立的打分或检索步骤。
- **渲染方式**：是 ffmpeg + libass，不是 Remotion（`VISION.md:69-71` 把它列为推荐选项，代码照此实现）。
- **平台硬编码**：字体路径 `C:/Windows/Fonts/arialbd.ttf`（`render.py:16`），不存在时不复制，其他系统靠 libass 回退字体；ffmpeg 查找里写死了 winget 的 `ffmpeg-9.0.2-full_build` 路径（`media.py:11-15`）。字幕宽度估算按 Arial Bold 写死（`render.py:136`）。
- **`_held_out` 与 A/B 只认 default 项目的 manifest**（`experiments.py:55-56`），其他项目没有 manifest 就不会参与验证；这是有意的设计（`VISION.md:108`）。
- **A/B 只版本化技能，不版本化代码**：两臂用同一份工作区的 `render.py`；`versioning.AGENT_PATHS` 把渲染器算进"Creator 版本"（`versioning.py:15-16`），所以人改渲染器也会产生新的 Creator 版本号，前端为此专门处理"版本对不上 change"（`Progress.tsx:17`）。
- **`versioning._git` 吞掉所有错误返回空串**（`versioning.py:22-27`），版本会显示成 `unknown` 而不是报错。
- **晋升会 merge 到当前检出的分支**，README 自己提醒要在独立 worktree 跑（`README.md:51`）；`styles.create` 让人在 App 里新增风格时不经 A/B 直接提交并 merge（`styles.py:109-141`）。
- **本地 API 无鉴权**：任何能访问 127.0.0.1:8765 的进程都能写裁决、触发 merge；CORS 只限制了浏览器来源（`server.py:19`）。对本机演示可接受。`resolve_footage` 做了目录穿越检查（`projects.py:38-44`）。
- **素材是第三方 YouTube 演讲**，由 `yt-dlp` 下载并截前 20 分钟（`fetch_footage.py:27, 52-58`）；不入库。
- **开发速度**：12:06 脚手架后，12:19–12:26 七分钟内落下 3 个共 3144 行的提交（Creator 流水线、UI、Auditor 回路）。我没有发现从其他项目搬代码的证据：代码注释大量带当日日期和当日观察，11:20 之前无提交。这个速度与多个编码智能体并行相符（推断）。`ced93f5` 里的 Tauri 骨架、图标和 lock 文件是模板/生成物。
- **密钥**：未发现提交的密钥；`.env` 被忽略。
- **Tauri 桌面版是否真的构建过**，无法从仓库判断。

## 可借鉴的做法

1. **把"可改的东西"收窄成纯文本文件，再用 Git 当实验平台。** 技能是 Markdown，改动是提交，A/B 两臂用 `git show <ref>:path` 读各自版本，晋升是 merge、回滚是 tag + 删分支。版本、diff、历史、回滚全是现成的，也天然能在 UI 里展示。
2. **先写一页"决策表"式的设计文档，再让多个智能体并行实现。** VISION.md 在 28 分钟内用 6 个提交把失败归因表、评委规则、版本化方式定死，之后每个分支的提交说明都在引用它（如"as VISION.md describes"），四个人十几个智能体才没有写岔。
3. **提交说明记录"观察到了什么"而不只是"改了什么"。** 例如 `2f9de25`、`037a013`、`e1198ce`、`2d51f1b` 都写了上一轮真实运行的具体失败。这使得六小时内的每次算法加码都有据可查，也让后来的智能体不会重复踩坑。
4. **每个 PR 交付前过一次独立模型评审，并把评审发现单独成提交。** 11 个"Fix what the … review found"提交修掉的是真问题：cp1252 解码导致两臂全崩、判定重复执行、投票丢失的竞态。
5. **重构前先把现有输出钉成 golden。** 加渲染旋钮前把 ffmpeg 参数和字幕文件固化成夹具，默认值必须逐字节复现旧输出；测试只截 `subprocess.run`，不需要真渲染，CI 里几秒跑完。
6. **区分"测量"和"训练"数据并在入口处强制。** Showcase 与 A/B 片在 `jobs.submit` 就打标（`jobs.py:106-108`），之后失败池、留出集、重试逻辑都按标记排除，避免评测集被回路自己学走。
