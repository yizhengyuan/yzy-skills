# CARE Architecture & Design Notes

本文档说明 **CARE Skills**（v1.4 Closed-Loop 4-Stage Edition: Curate · Audit · Reach · Engage）的核心架构决策，帮助团队理解如何将其稳定迁移至自身业务，以及如何按需扩展新引擎、新风险包与新渠道适配器。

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
  - 核心落地机制为「**采审分离（Capture-vs-Audit Separation）**」：采集端仅用中性指令搬运客观事实并落盘为标准化证据卡，经 `ingest_evidence_cards.py` 去偏置校验后注入 `care-audit` 现有三档仲裁与合流脚本，核心流水线 100% 复用。

---

## 5. Stage 3（`care-reach`）设计边界：背调门控与反群发代码化

为了确保 CARE 的后半段真正做到 *"Use Agents to scale care, not spam"*，`care-reach` 通过两道工程闸门锁死边界：

1. **背调门控准入（`prepare_reach_brief.py`）**：默认只放行 `care-audit` 判定为 `Pass` 或经人工显式批准的 `Needs Review` 对象，代码级拦截全部 `High Risk` 记录；同时自动按对象公开入口分流至 6 大海内外渠道，并为社媒私信标记 3-2-1 预热计划。
2. **反 AI 味与反群发质检（`lint_outreach_drafts.py`）**：严格只输出人工审阅草稿包（绝不自动发送），自动扫描渠道字数上限、中英文 AI 油腻套话、首触日历链接/国内社媒站外引流风险、残余占位符，并用跨稿相似度比对（默认阈值 `0.72`）拦截伪装成个性化的群发模板。

---

## 6. Stage 4（`care-engage`）设计边界：盲态判读、原文承诺与上游闭环回流

传统 CRM 往往鼓励无限自动跟进并按「我方发了几封邮件」制造虚假进度；`care-engage` 延续 Stage 2 `care-audit` 的「采审分离」与「一手依据硬门槛」基因，通过本地有状态台账与硬编码纪律实现反向约束：

1. **判读与起草分离 + 对方行为状态机（`update_relationship_ledger.py`）**：状态只按「对方做了什么」定义；面对高语境模糊回复先盲态摘录原话再起草，防止确认偏误把客套婉拒错判成意向；按渠道强锁跟进上限（如邮件最多 3 轮、微信/小红书/X 最多 1 轮），最后一轮自动切换为「体面收尾」，达上限自动归档；任何 `hard_opt_out` 永久写入 `do_not_contact: true` 不可逆锁死。
2. **原文承诺台账与两层跟进指导**：追踪 `owner: us | them` 双方承诺与到期预警，凡对方承诺缺 `source_quote` 原文引用一律标记未核实；指导拆为「Layer 1 开口前信息补齐简报（含 `missing_info` 缺口）」与「Layer 2 信任公式草稿教练点评（*The Trusted Advisor*）」。
3. **反催促单请求质检与上游回流（`lint_followup_drafts.py` + `curate_feedback_summary.md`）**：拦截发往 DNC/达上限对象草稿、催促黑名单、复制粘贴重复跟进及国内私信站外导流，并对单封 ≥ 3 个问号（拉高对方回复成本）或存在未解决 `missing_info` 发出告警；同时自动汇总 `outcome_reason` 婉拒归因与 `referral_leads` 转介线索回流给 Stage 1 `care-curate`，让 CARE 形成 `C → A → R → E → C` 自校准飞轮。

---

## 7. 脚本设计约定（跨宿主兼容性）

所有脚本遵循以下工程约定，确保在 macOS / Linux / Windows 及沙箱化 Codex 环境中稳定执行：

- **纯 Python 3.9+ 标准库起步**：`csv`、`json`、`re`、`difflib`、`urllib.parse`、`pathlib`、`argparse`、`random`；
- **可选依赖优雅降级**：尝试 `import openpyxl`；存在时导出带表头样式与自动列宽的 `.xlsx`，不存在时静默回退并仅输出 UTF-8-SIG `.csv`（不报错退出）；
- **显式路径与相对引用**：所有输入输出均通过 CLI 参数传入，不硬编码任何宿主路径、代理端口或环境变量；
- **严格隔离运行数据**：`.gitignore` 默认忽略 `workspace/`、`output/`、`data/` 及非模板 Excel 文件，避免使用者意外将真实名单提交至公开仓库。
