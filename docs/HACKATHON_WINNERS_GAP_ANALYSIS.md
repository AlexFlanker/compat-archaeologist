# AIE Code Summit 2026 Hackathon 复盘：Compat Archaeologist 的硬性能力差距

写于 2026-11-08。读者是我们自己（Rollback Club 团队）。方法：读活动的公开材料（事件页、gallery、participant guide 里的评审规则、赛道说明、Fetch.ai 挑战说明），再以外部评委视角审计我们自己的仓库，关键事实回查原始文件（见文末"核对记录"）。

> **2026-12-31 修订。** 删去了对其他团队作品和仓库的点评、逐队对比，以及私人邮件的细节。保留赛事、日期、官方名次这些公开事实，和关于我们自己的全部内容。原来借其他作品说明的做法，改写成不点名的经验。

## 一句话结论

我们输的不是验证工程，而是三件硬性的东西：**没有一个评委能点、能看、三分钟内看懂的演示面**；**没有任何"系统随运行变好"的机制**（三条赛道之一，Fetch.ai 挑战也点名要求）；**赞助商产品对结论是装饰性的**（SubQ 没改变任何决策，Gemini 没用，而我们最依赖的 MongoDB 根本没有奖金赛道）。这三点都能补上，补的时候每个数字都要指向仓库里一个可打开的文件。

## 结果事实

- 官方名次（主办方 2026-11-08 公布）：总榜 1st Labbit / 2nd Lanes / 3rd Frankenstein；Meta 最佳 Airguard；Fetch.ai 最佳 Lazarus / Foundry / Capy Kondo + Bob；SubQ 最佳 Airguard / Rosetta。81 个项目，6 个进入决赛（3 获奖 + 3 finalist：Sisyphus、Clean Room、Child1）。我们（gallery #26）未入围。
- 评审规则（活动 participant guide）：第一轮 3 分钟现场 demo + 1–2 分钟问答，**Technical Demo 35% · Implementation Difficulty 30% · Impact 20% · Creativity 15%**；前六名上台，四项等权。明令禁止"以 dashboard 为主要功能的项目"。
- 三条赛道原文要点：The System That Gets Better（每次失败变成版本化改动，held-out 验证后才采纳，否则回滚）；Software Archaeology（区分 observed 与 inferred，证明行为等价）；Trust but Verify（独立验证者，写自己的测试，可复现、难被操纵）。
- Fetch.ai 挑战的 6 条硬性要求：Agentverse 注册、实现 ACP、ASI:One 可发现可用、有意义的工具执行或多 agent 编排、**完整主流程在 ASI:One 对话内完成**、公开仓库。加分项：多 agent 协作、Payment Protocol、Interactive Cards、可靠性、实时数据、**赛后还能持续运行**。还必须通过 ASI:One Submission Agent 登记。
- Meta 和 SubQ 没有书面评审标准；MongoDB 和 DeepMind 没有独立奖项。
- 截至 2026-11-08 没有任何评委或赞助商公开解释获奖理由。下面的差距是我们对照评审规则和赛道要求自己得出的判断。

## 我们的硬性能力差距（按优先级）

### 1. 演示面：评委看到的是终端和 388 行 Markdown

- 我们：`README.md` 第 19 行"There is no dashboard"；git 里没有任何图片或 GIF；60 秒视频的描述是"a real run of ./run_demo.sh, sped up"，ElevenLabs 配音，1 次播放。Interactive Cards 只有决策卡在 ASI:One 里验证过，其余"haven't been seen in ASI:One"（`docs/DEMO_GUIDE.md`）。
- 规则本身的提示：dashboard 被禁，但这不等于不要界面。要的是"**暴露过程的界面**"：不是指标面板，而是把裁判的工作可视化，让评委看着证据产生。评委 10 秒内能看到的"证明瞬间"可以是：一个能打开的实时页面、一次现场"按回车"的真实运行、按证据强度着色的代码或日志视图、一个事件回放。
- 技术演示占 35%，这一项我们几乎是零分起步。

### 2. 没有"系统随运行变好"的机制

- 我们：`archaeologist/tco.py` 的缓存是为了"a demo run gives the same numbers"；没有版本化规则、held-out 集、采纳/回滚判据。scoreboard 的 R7 正则是看完 Muse 输出后**手工**改的（`archaeologist/scoreboard.py` docstring 有披露），这是自我改进的反面。
- 可行的做法：把规则或 prompt 版本化；新版本只在 held-out 指标上升且误报不升时采纳，否则回滚；每一轮写进仓库里一个带时间戳的 roster 文件，结果全是回滚也照写进 README 的结果表；每条 lesson 带 before/after 数字；没有超过噪声就直说"我们不声称它有帮助"。
- 这条赛道是三分之一，Fetch.ai 挑战也把"getting better over time"列为第一项。我们在 `docs/DEMO_GUIDE.md` 里只认领了另外两条。

### 3. 判定不是二进制、不可哈希，钱的结论依赖假设

- 我们：`archaeologist/tco.py:288` 的 `_decision` 只看 `net > 0` 和 blocking gaps（已核对）。第一步 −$26,700 = Muse 估的 160 小时 × $120 + 0.5 × $15,000（`assumptions.yaml`）。ShopLog 是当天早上写出来、故意依赖 MongoDB 特性的应用，FerretDB 文档本来就写着事务未实现。评委会读成"在自己写的数据上确认了一个已知限制"。
- 更有说服力的证明是二进制、可哈希的：字节相等、校验和一致，或者把候选代码、每个上下文文件、规则文本和 prompt 全部哈希进 verdict，再用自检脚本断言重跑后哈希一致。LLM 只提议，代码决定。
- 我们其实有同类的好东西：MongoDB-as-oracle 的 probe 门（`archaeologist/probe_runner.py:156`，30 个 probe，9 次被 MongoDB 纠正，0 个剔除）。但它埋在 README 的"Design choices"里，不是头条。

### 4. 没有"验证验证者"的证据：held-out、植入缺陷、噪声带

- 我们做到的：cutover drill 注入 CDC 缺口和删索引，验证器抓到 2/2，21/27 文档；MongoDB 对自己 30/30 自检；control app 得 GO。这些是好的。
- 我们缺的：没有从查询日志里封存一片 held-out 从不给模型看；没有"植入 N 个不兼容，probe 抓到 N/N，误报 0"的表；没有重复运行的噪声带；延迟数字在三个地方写成 ~7→4000 ms、470×、537× 三个版本。
- 可信的做法：固定种子的 held-out 集加泄漏阻断；只算模型没见过的数据的子分数；植入已知缺陷并报告抓到几个；伪造和篡改测试；变异测试按层报告；基线至少跑两次，报告 run-to-run 差异。

### 5. 赞助商产品对结论是装饰性的，且用在了"可替代"的地方

- SubQ：`logs/subq_calls.jsonl` 59 次调用，但 SubQ 的概率只是"a separate second opinion on the same facts"（memo 原话）；唯一单源条目 `X:graphLookup` 0.854 在 FerretDB 上是 equal，**SubQ 在两次运行中没有改变任何决策**。">0.999 → <0.001" 的翻转，是把 `net_12_months_usd` 直接放进 state 再问模型，结果是必然的。
- Meta：是核心（代码证据、probe、工时估算），但 `logs/meta_calls.jsonl` 里相当比例返回无效 JSON 后重试（审计读到 22/71，我粗查 288 行里 62 条标记异常；比例不精确，方向成立）。
- MongoDB：MCP 的 183 次调用里 180 次是 `explain`，pymongo 能做同样的事；Atlas 是结果存储加一次搜索索引读取；Performance Advisor 从未采到（`advisor_available: false`）。Gemini 完全没用。
- 经验：把赞助商模型用在**非它不可**的地方，并给每个模型一个可度量的工作。例如让长上下文模型读无法摘要的原始数据，让 typed 判断与确定性裁判逐条比对一致率，阈值写在代码里、由代码按阈值行动。每次调用的 token、延迟、成本写进日志，README 的 how-it-works 表按步骤标注模型名。
- 战略层面：MongoDB 没有奖金赛道。我们把最多的工程投入放在了唯一不发钱的赞助商上。

### 6. Fetch.ai 集成没有达到"完整流程 + 可持续运行"

- 我们：mailbox 间歇性 401 和连接失败（`logs/agent.log`）；Almanac 合约注册因无资金未完成；ASI:One Submission Agent 登记在 2:55 PM 还是"To do"；没有 Payment Protocol（"Not built — Don't claim it"）；5 种 card 只有 1 种在 ASI:One 里看到过；`uagents` 不在 `requirements.txt`；agent 只在笔记本开着时可用。6 条硬性要求里第 3、5 条存疑。
- 要点：**card 链要有一个终点动作**（收据、PR、发布、付款），效果被验证并展示；agent 赛后仍然在线，不依赖某台笔记本开着。

### 7. 仓库卫生与可复现性：我们的优势和漏洞并存

- 优势（要保留并放大）：所有头条数字都对应 `out/` 里被 git 跟踪、可重新生成的文件（+$20,124 → −$98,823、6/23、21/27、10/10、48/48 全部核对一致）。密钥卫生也好。
- 漏洞：没有 LICENSE、没有 CI；测试只覆盖 normalize/classify/cards，产出数字的 cutover、replay、ledger、tco 零测试；赛后重写的 agent（`fetch_agent/router.py`、`answer.py`、`archaeologist/evidence_pack.py`、4 个测试文件）至今未提交，评委没看到；内部文档 `docs/HANDOFF.md`（"Blocked: Meta key not in .env yet"）和 "Left to do" 公开可见；26 个 commit 里 24 个一人在 5 小时 19 分钟内完成。

### 8. 叙事：头条被埋，概念过载，赛道没点名

- 我们的 README 开头是 120 词的虚构背景故事，产品是什么到第 13 行才出现；+$20k → −$99k 的翻转不在 README 里；评委要同时理解约 30 个概念（ledger、oracle、CDC、TCO、reversibility、SubQ Snap/Preview、MCP、Atlas Search、ASI:One……）加 F1–F11、R1–R10、B01–B50。"one-page brief" 后面跟 300 行附录。
- Gallery 简介 103 词，有钱的数字和机制句，但没点名赛道，没有 held-out / 独立裁判 / 回滚这类句子，没有证据计数。简介长短不是关键，要有：一句机制句（X 写、Y 判、Z 证）、至少一个 before/after 数字、精确的赞助商模型名、一句"agent 碰不到裁判"。
- 可以加一个按四个评审项逐条作答、给出每个数字来源文件的评委页；README 加 "Honest limits" 表和 "How we checked the checks" 一节。

## 我们的长处

- MongoDB-as-oracle 的 probe 门和修复循环：让模型先预测，再由真系统裁决，有日志可查。
- 独立的 cutover 验证器在**干净**迁移里发现真实丢失（大小写不敏感唯一索引、$jsonSchema validator），这比注入故障更有说服力。
- control app 作为公平性检查，防"MongoDB 营销"质疑。
- 每个估算都标注来源，"unavailable" 而不是编数字；grader 修改有披露。
- 所有产出物进 git 且可再生成。

## 打磨清单（按投入产出排序）

1. **一个暴露过程的界面，不叫 dashboard。** 每条 finding 一页：谓词、支持它的 run ID、OBSERVED/INFERRED/DISPROVEN 状态历史、"Challenge" 按钮重新跑 probe。查询日志按证据强度着色。视频里要出现这个界面，不是终端。
2. **可哈希的 verdict pack + 一条命令重算所有数字。** 把 probe 集、replay 输入、assumptions、FerretDB 镜像摘要全部哈希进 verdict；加一个一条命令重算所有头条数字的脚本；统一延迟数字的三个版本。
3. **封存 held-out 查询片 + 植入不兼容的变异测试。** 从 `evidence/query_log.jsonl` 固定种子抽一片从不给 Muse 看；植入 N 个已知不兼容（例如去掉 collation、改事务语义），报告"抓到 N/N，误报 0"，并重复运行给出噪声带。
4. **一个真实的自我改进循环。** 把 probe 生成策略/prompt 版本化；新版本只有在 held-out 片上捕获率上升且误报不升才采纳，否则回滚；把 roster/history 文件提交到仓库，哪怕结果是"没有采纳"，也写进结果表。
5. **让 SubQ 和 MongoDB 做非它不可的事。** SubQ 长上下文读完整未摘要的 oplog/profiler 日志（我们有 1,554 条操作和整份 oplog），输出由代码按阈值行动并显示阈值；Snap 的判断与 MongoDB 裁判逐条比对一致率。MongoDB 方面用 Atlas 做可回放的证据账本而非结果存储。记录每次调用的 token、延迟、成本。
6. **Fetch.ai 补齐硬性要求。** 托管或常驻的 agent；card 链以一个被验证的动作收尾（例如"批准 Stay → 签名收据写入 Atlas，返回哈希"）；接 Payment Protocol（test 模式即可）；完成 Submission Agent 登记；`uagents` 进 requirements。
7. **README 重写为一屏。** 第一行机制句 + 赛道名；第二块结果表（每行一个来源文件）；第三块"我们如何检验检验器"；限制与披露；截图；赞助商表（模型名 + 它控制什么 + 一个数字）。把 HANDOFF 这类内部文档移出或标注。
8. **卫生。** LICENSE、CI、为 tco/cutover/ledger 补测试、提交赛后工作、删掉不一致数字。
9. **演示设计。** 15 秒内出现产品画面；一个评委能复述的锚句；一个现场"按回车"的真实运行段（哪怕只跑 2 个 probe）；Q&A 预案里准备"这不就是 MongoDB 营销吗"和"你们的应用是自己写来失败的吗"。

## 未核实与不确定点

- 没有任何评委或赞助商的公开解释；上面的差距是我们对照评审规则倒推的判断。
- 我们 Muse 无效 JSON 的精确比例未定：审计说 22/71，我粗查 288 行有 62 条异常标记，口径不同。

## 核对记录（主线程回查原始文件，不依赖 agent 转述）

| 事实 | 回查位置 | 结果 |
|---|---|---|
| 评审权重 35/30/20/15，dashboard 禁令 | 活动 participant guide 原文 | 一致 |
| Fetch.ai 六条硬性要求 | Fetch 挑战 Google Doc 文本 | 一致 |
| 我们：README L19、`_decision` 逻辑、无 LICENSE/CI、未提交的赛后工作 | 本仓库 | 一致 |

## 来源

- 事件页 https://cerebralvalley.ai/e/aie-code-2026-hackathon ；gallery https://cerebralvalley.ai/e/aie-code-2026-hackathon/hackathon/gallery ；Fetch.ai 挑战文档 https://docs.google.com/document/d/1z7ybvx9I80KI-n4DEieN9i11Zoj4ki4TTvtUWqnULQQ
- 官方名次：主办方 2026-11-08 公布的获奖名单。
- 我们：https://github.com/AlexFlanker/compat-archaeologist · gallery #26 https://cerebralvalley.ai/e/aie-code-2026-hackathon/hackathon/gallery/26
- 分析报告（agent 产出，含文件路径和引文）只保存在作者本机的临时目录，没有放进仓库。
