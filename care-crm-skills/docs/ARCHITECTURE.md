# CARE Architecture & Design Notes

本文档说明 **CARE Skills**（v1.5 Hardened Closed-Loop 4-Stage Edition: Curate · Audit · Reach · Engage）的核心架构决策，帮助团队理解其基于文件的工作流边界，以及如何按需扩展新引擎、新风险包与新渠道适配器。

---

## 1. 为什么将 Curate 与 Audit 强制解耦？

在实战中，如果让同一个对话在「发现推荐对象」后直接顺手做「背景风险审核」，模型极易陷入**确认偏误（Confirmation Bias）**：

- 上游寻源阶段积累的「推荐理由」「高优先级」「强烈建议邀请」等正向文案，会潜意识诱导模型在审核阶段淡化争议证据；
- 反之，在寻源阶段过早引入严苛的风险词检索，又会导致候选池过窄、错失边缘跨界对象。

因此，CARE 在两阶段之间设置了一道硬边界——`handoff_to_audit.py`：
1. **Curate 负责「找得全、验得真、不猜邮箱」**，输出完整的业务拓展表；
2. **交接脚本自动剥离所有主观评价列**（`priority`、`relevance_reason`、`notes`、`tags` 等），只向 Audit 传递客观身份锚点（姓名/机构名、别名、国家/地区、当前职务与所属机构、官网与公开主页 URL）；
3. **Audit 永远以零先入为主的盲测视角启动**。

---

## 2. 三档自适应背调引擎（Adaptive Audit Engine）

不同使用者的本地模型配置差异很大：有人只有单一客户端（如 ChatGPT Desktop 的 Codex 模式），有人具备双模型或多个 CLI。`care-audit` 不要求固定厂商或固定数量，而是按环境自动协商档位：

| 档位 | 适用环境 | 核心防偏置机制 | 典型适用规模 |
| :--- | :--- | :--- | :--- |
| **Tier 1：单模型双轮隔离** | 仅有 1 个模型可用（如仅 ChatGPT Desktop Codex） | **角色与状态分离**：Pass 1 只采集客观事实与原始 URL、严禁下结论；Pass 2 切换怀疑论复核视角（或在支持的宿主中另启干净子任务）逐条开链验真、排重名、下判定 | 1–50 个对象 |
| **Tier 2：双模型交叉校验** | 有 2 个不同模型可用 | 两个模型各自读取同一盲测分片独立检索；脚本自动通过一致项，仅对分歧或风险命中项执行一手 URL 复核 | 10–150 个对象 |
| **Tier 3：多模型盲跑 + 双盲仲裁** | 有 3 个及以上模型可用 | 多路并行独立盲跑 → 脚本清洗模型名称并随机打乱来源顺序（`Source_A/B/C`）→ 仲裁轮在不知晓来源归属的前提下仅依据一手链接裁决 | 批量名单或高敏感场景 |

> **关键不变量**：无论运行在 Tier 1、Tier 2 还是 Tier 3，最终定级均服从同一套**一手依据硬门槛**——任何 `High Risk` 判定必须附带可验证的一手公开 URL 或经 `ingest_evidence_cards.py` 校验通过的完整结构化采集证据卡（适用于国内封闭平台）；无一手依据佐证的指控最高只能定为 `Needs Review` 并标注 `unverified`。

---

## 3. 核心维度 + 可插拔风险包（Core + Pluggable Risk Packs）

为了避免把某个特定组织的内部审查尺度强加给所有使用者，`care-audit` 将核查维度拆分为两层：

1. **3 项必选核心维度（Core Dimensions，默认始终开启）**：
   - `identity_verification`（身份与主体真实性、重名排查）
   - `commercial_legal_compliance`（商业注册、制裁名单、重大诉讼与监管处罚）
   - `public_reputation`（主流媒体公开报道、重大伦理与声誉争议）
2. **5 套可插拔场景风险包（Pluggable Packs，按需在 `audit_config.yaml` 中勾选）**：
   - `pack_brand_safety`（商业品牌安全与合作冲突）
   - `pack_cross_border`（跨境与公共事务合规，完全中性且由用户自行定义敏感口径）
   - `pack_academic_integrity`（学术诚信、撤稿与机构资质）
   - `pack_nonprofit_governance`（非营利组织透明度、慈善监管与资金治理）
   - `pack_domestic_compliance`（国内商事信用、执行失信与社媒内容合规）

使用者还可以按相同 YAML 结构新增自定义风险包（例如医疗合规、金融持牌核查、供应链 ESG 等），无需改动任何脚本代码。

---

## 4. 双平台数据源适配器架构（Overseas + Domestic）

两个 Skill 内部均设有 `references/adapters/` 目录，现已内置两套可切换、可并用的适配器：

- **Phase 1（已内置）**：`overseas_open_web.md`
  - 聚焦海外公开互联网、政府/企业/慈善官方注册库（如 Companies House、SEC EDGAR、Charity Commission、OFAC/EU/UK Sanctions）、学术索引（ORCID、Crossref）与主流英文/多语种权威媒体。
- **Phase 2（已内置）**：`domestic_platforms.md`
  - 面向中国大陆公开信用/司法库（国家企业信用信息公示系统、信用中国、裁判文书网/执行公开网）、授权登录态浏览器社媒采集（小红书、抖音、B 站、微博、知乎、企查查/天眼查等）以及微信封闭墙人机协同回收。
  - 核心落地机制为「**采审分离（Capture-vs-Audit Separation）**」：采集端仅用中性指令搬运客观事实并落盘为标准化证据卡，经 `ingest_evidence_cards.py` 去偏置校验后注入 `care-audit` 现有三档仲裁与合流脚本，直接复用核心流水线。

---

## 5. Stage 3（`care-reach`）设计边界：背调门控与反群发代码化

为了确保 CARE 的后半段真正做到 *"Use Agents to scale care, not spam"*，`care-reach` 通过两道工程闸门锁死边界：

1. **背调 + 全局退出双重门控与稳定 ID（`prepare_reach_brief.py`）**：启动时读取跨项目全局退出名单（默认 `~/.care/do_not_contact.json`），命中即归入 `blocked_entities`（`reason: global_do_not_contact`）；默认只放行 `care-audit` 判定为 `Pass` 或经人工显式批准的 `Needs Review` 对象，代码级拦截全部 `High Risk` 记录；同时采用基于规范化姓名+机构/域名的确定性哈希 `entity_uid` 作为持久 `target_id`，避免多批次 `PER-0001` 冲突。
2. **锚点证据门槛 + 反群发质检（`lint_outreach_drafts.py`）**：严格只输出人工审阅草稿包（绝不自动发送），`anchor_verified` 默认设为 `False`，凡正文引用对方作品/文章却缺少合法 `anchor_source_url` 与 `anchor_quote` 一律报 `FAIL`；同时扫描全局 DNC、未知渠道、渠道字数、中英文 AI 套话、首触日历/站外引流风险、残余占位符，并用跨稿相似度比对（默认阈值 `0.72`）拦截模板群发。

---

## 6. Stage 4（`care-engage`）设计边界：盲态判读、原文承诺与上游闭环回流

传统 CRM 往往鼓励无限自动跟进并按「我方发了几封邮件」制造虚假进度；`care-engage` 延续 Stage 2 `care-audit` 的「采审分离」与「一手依据硬门槛」基因，通过本地有状态台账与硬编码纪律实现反向约束：

1. **判读与起草分离 + 严校验状态机与全局 DNC 同步（`update_relationship_ledger.py`）**：状态只按「对方做了什么」定义（8 类核心状态 + `closed_no_reply` 归档终态）；任何非法 `status`、缺失 `last_touch_date`、未知渠道或非法承诺 `owner` 均直接以退出码 `2` 报错中止；支持 `--config engage_config.yaml` 动态配置各渠道跟进上限与间隔，最后一轮自动切换为体面收尾，达上限自动归档；任何 `hard_opt_out` 双向同步写入 `~/.care/do_not_contact.json` 实现跨项目永久拦截。
2. **原文承诺台账、两层指导与本地擦除（`purge_entity.py`）**：追踪 `owner: us | them` 双方承诺与到期预警，凡对方承诺缺 `source_quote` 原文引用一律标记未核实；指导拆为「Layer 1 开口前信息补齐简报（含 `missing_info` 缺口）」与「Layer 2 信任公式草稿教练点评（*The Trusted Advisor*）」；配套 `purge_entity.py` 支持一键擦除单实体本地工作区记录（默认保留最小 DNC 防误重发条目）。
3. **反催促单请求质检与上游回流（`lint_followup_drafts.py` + `curate_feedback_summary.md`）**：读取 `--config` 与全局 DNC，拦截发往 DNC/达上限对象草稿、催促黑名单、复制粘贴重复跟进及国内私信站外导流，并对单封超过问号上限（默认 `> 2`）或存在未解决 `missing_info` 发出告警；同时自动汇总 `outcome_reason` 婉拒归因与 `referral_leads` 转介线索回流给 Stage 1 `care-curate`。

---

## 7. 脚本设计约定（跨宿主兼容性）

所有脚本遵循以下工程约定，确保在 macOS / Linux / Windows 及沙箱化 Codex 环境中稳定执行：

- **纯 Python 3.9+ 标准库起步**：`csv`、`json`、`re`、`difflib`、`urllib.parse`、`pathlib`、`argparse`、`random`；
- **可选依赖优雅降级**：尝试 `import openpyxl`；存在时导出带表头样式与自动列宽的 `.xlsx`，不存在时静默回退并仅输出 UTF-8-SIG `.csv`（不报错退出）；
- **显式路径与相对引用**：所有输入输出均通过 CLI 参数传入，不硬编码任何宿主路径、代理端口或环境变量；
- **严格隔离运行数据**：`.gitignore` 默认忽略 `workspace/`、`output/`、`data/` 及非模板 Excel 文件，避免使用者意外将真实名单提交至公开仓库。
