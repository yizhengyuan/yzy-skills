# CARE CRM Skills (`care-crm-skills`)

> **C**urate · **A**udit · **R**each · **E**ngage — Open-source, domain-agnostic, file-based Agent workflow skills for structured sourcing, due diligence, outreach drafting, and follow-up discipline (Overseas Open-Web + Domestic Platforms).
>
> **CARE 专属官网（模型介绍 + 多环境安装 + 在线 YAML/Prompt 定制工作台 + 实战指导手册）**：https://www.yizhengyuan.space/care （GitHub Pages 镜像：https://yizhengyuan.github.io/yzy-skills/care/）

**CARE** 将商业拓展、学术交流、媒体公关与生态合作中高频出现的「找人 → 背调 → 触达 → 跟进」抽象为四阶段标准化 Agent Skill 套件。版本号、脚本数与发布状态统一维护在 [`VERSION.json`](./VERSION.json)。

本目录 **v1.5（四阶段 CARE 开源闭环套件 · 含跨项目退出锁、端到端冒烟测试与本地擦除工具）** 包含四个核心模块：

| 阶段 | Skill 目录 | 核心能力 | 适用引擎 / 边界 |
| :--- | :--- | :--- | :--- |
| **C — Curate** | [`care-curate`](./care-curate/SKILL.md) | 种子发散寻源、存量名单补全、自动去重、一手来源校验、去偏置交接（支持海外公开网 + 国内社媒/工商双适配器） | 任意具备联网检索与 Python 执行能力的 Agent |
| **A — Audit** | [`care-audit`](./care-audit/SKILL.md) | **引擎自适应**背景调查与风险核查（单模型双轮隔离 / 双模型交叉 / 多模型盲跑双盲仲裁）、5 套可插拔风险包、国内「采审分离」证据卡导入与极简二选一复核 | **1 个模型即可开跑**（如仅使用 ChatGPT Desktop Codex），多模型时自动升档 |
| **R — Reach** | [`care-reach`](./care-reach/SKILL.md) | 高信任多渠道破冰起草（4 套可插拔场景 × 6 大海内外渠道）+ 背调与跨项目全局 DNC 双重门控 + 个性化锚点来源 URL/原句硬门槛 + 反 AI 套话与跨稿雷同度质检 | **严格仅出草稿，绝不自动发送**；经人工审核后自行发出 |
| **E — Engage** | [`care-engage`](./care-engage/SKILL.md) | 判读与起草分离的状态机（8 类核心状态 + `closed_no_reply` 归档终态）、可配置分渠道上限、跨项目全局 DNC 双向同步、原文承诺台账、信任公式草稿教练点评、上游回流与本地数据擦除 | **严格仅出草稿、简报与点评**；非法输入即时报错退出，绝不催促打扰 |

### 它是什么 / 不是什么（Scope & Boundaries）

- **它是什么**：一套**基于本地文件（YAML / JSON / CSV / Markdown）的 Agent 工作流技能与 13 个 Python 标准库护栏脚本**，把「去偏置交接、一手证据校验、跨项目退出拦截、锚点溯源与跟进上限」交给代码执行，而不是只靠提示词口头约束。
- **它不是什么**：它**不是**带独立数据库或 Web 后端的托管式 CRM 系统，各阶段状态保存在本地 `workspace/` 文件与全局 `~/.care/do_not_contact.json` 中；它**不提供自动发信/群发功能**；背调输出为公开信息参考，**不构成法律意见或征信背书**。

### 一条命令验证本地环境（端到端冒烟测试）

```bash
python3 care-crm-skills/examples/run_smoke_test.py
```

该命令会在隔离临时目录中用 5 个虚构对象依次跑通 Curate → Audit → Reach → Engage → Purge 全部 13 个脚本，并验证全局退出锁、非法状态报错退出、无来源锚点拦截、自定义跟进上限与版本同步 6 项核心断言。

---

## CARE 模型理念一页纸

> **Use Agents to scale care, not spam.** — 以英文自带的 **With Care（审慎做功）** 与 **Care About（真诚关切）** 双重底色，逆转传统 CRM「先群发、再筛选」的功利漏斗：前半段 `Curate + Audit` 零打扰审慎做功，后半段 `Reach + Engage` 高信任平等同行。

<p align="center">
  <img src="./docs/images/care_model_onepager.jpg" alt="CARE 模型英文含义解析一页纸" width="640" />
</p>

---

## 设计原则

1. **零业务硬编码（Domain-Agnostic）**：不包含任何特定行业、活动或私有流程。所有目标画像、筛选边界与风险口径均通过项目配置文件（`project_profile.yaml` / `audit_config.yaml`）在任务启动时声明。
2. **引擎自适应（Engine-Agnostic Audit）**：背调不绑定特定厂商或多个 CLI。
   - **Tier 1（单模型双轮隔离）**：手头只有 1 个模型（例如仅使用 **ChatGPT Desktop Codex**）时，强制拆分「Pass 1 客观取证」与「Pass 2 怀疑论独立复核」，降低确认偏误。
   - **Tier 2（双模型交叉校验）**：手头有 2 个模型时，独立盲跑并对分歧项做一手 URL 核验。
   - **Tier 3（多模型盲跑 + 双盲仲裁）**：手头有 3 个及以上模型时，自动去模型标识、随机乱序，仅对分歧或命中风险项发起双盲仲裁。
3. **零依赖开箱即用（Zero-Friction Python）**：全部自动化脚本基于 **Python 3 标准库**运行，默认导出 Excel 兼容的 UTF-8-SIG `.csv` 与结构化 Markdown 报告；当环境已安装 `openpyxl` 时自动额外生成排版美观的 `.xlsx` 工作簿，不依赖特定字体或 PDF 渲染引擎。
4. **双平台数据源适配器（Adapter Architecture）**：现已内置 **`overseas_open_web`**（海外公开网与权威注册库）与 **`domestic_platforms`**（中国大陆官方信用/司法库 + 授权浏览器精扫 + 微信封闭墙「采审分离」结构化证据卡），支持按项目单独选用或 `dual` 双轨并用。

---

## 快速安装

本目录遵循通用 **Agent Skills** 规范（`SKILL.md` + 相对路径 `references/`、`scripts/`、`templates/`），可直接用于 **ChatGPT Desktop（Codex 模式）**、Codex CLI、Claude Code、Cursor 等支持 Agent Skills 的宿主环境。

### 方式一：通过 Skills CLI 一键安装（推荐）

```bash
# 按需安装 CARE 四件套
npx skills add yizhengyuan/yzy-skills --skill care-curate
npx skills add yizhengyuan/yzy-skills --skill care-audit
npx skills add yizhengyuan/yzy-skills --skill care-reach
npx skills add yizhengyuan/yzy-skills --skill care-engage
```

### 方式二：ChatGPT Desktop（Codex 模式） / Codex CLI 手动安装

```bash
git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills
mkdir -p ~/.codex/skills
cp -R /tmp/yzy-skills/care-crm-skills/care-curate ~/.codex/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-audit ~/.codex/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-reach ~/.codex/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-engage ~/.codex/skills/
```

Windows PowerShell：

```powershell
git clone https://github.com/yizhengyuan/yzy-skills.git "$env:TEMP\yzy-skills"
New-Item -ItemType Directory -Force -Path "$HOME\.codex\skills" | Out-Null
Copy-Item -Recurse -Force "$env:TEMP\yzy-skills\care-crm-skills\care-curate" "$HOME\.codex\skills\"
Copy-Item -Recurse -Force "$env:TEMP\yzy-skills\care-crm-skills\care-audit" "$HOME\.codex\skills\"
Copy-Item -Recurse -Force "$env:TEMP\yzy-skills\care-crm-skills\care-reach" "$HOME\.codex\skills\"
Copy-Item -Recurse -Force "$env:TEMP\yzy-skills\care-crm-skills\care-engage" "$HOME\.codex\skills\"
```

或仅在当前项目工作区启用（项目级 Skill）：

```bash
mkdir -p .agents/skills
cp -R /tmp/yzy-skills/care-crm-skills/care-curate .agents/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-audit .agents/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-reach .agents/skills/
cp -R /tmp/yzy-skills/care-crm-skills/care-engage .agents/skills/
```

重启或新建一个 Codex 会话后，直接用自然语言调用即可，例如：
- 「用 `$care-curate` 帮我围绕这 5 个种子机构，按海外气候科技与建筑领域拓展 30 个候选对象并去重导出表格。」
- 「用 `$care-audit` 对这份候选名单做背景核查，当前只用单模型模式，挂载商业品牌安全与国内商事合规两个风险包。」
- 「用 `$care-reach` 基于背调通过的名单，按 `partnership_bd` 场景分别为邮件和小红书对象起草破冰草稿并跑反群发质检。」
- 「用 `$care-engage` 更新这周的关系台账，生成今日待跟进与体面收尾清单，并起草零催促感的微价值跟进草稿。」

### 方式三：仅有网页端对话（无本地终端）时的轻量用法

如果使用者暂时没有开启本地 Agent 环境，也可以直接把 [`care-curate/SKILL.md`](./care-curate/SKILL.md) 或 [`care-audit/SKILL.md`](./care-audit/SKILL.md)（配合 [`care-audit/references/adaptive_engines.md`](./care-audit/references/adaptive_engines.md) 中的 Tier 1 提示词）粘贴到网页端对话中按步骤执行；有本地终端时则可自动调用全部去重、脱敏盲测与汇总导出脚本。

### 可选增强：自动生成 `.xlsx` Excel 文件

全部脚本在裸 `python3`（3.9+）下均可零依赖运行并输出 `.csv` 与 `.md`。若希望同时自动输出多 Sheet `.xlsx` 文件，只需安装 `openpyxl`：

```bash
pip install openpyxl
# 或使用 uv 临时运行：
uv run --with openpyxl python care-audit/scripts/export_audit_deliverables.py --help
```

---

## 目录结构

```text
care-crm-skills/
├── README.md
├── VERSION.json                            # 版本号、阶段状态与脚本数单一事实源
├── LICENSE
├── .gitignore
├── docs/
│   ├── ARCHITECTURE.md                     # CARE 框架设计、三档引擎与适配器扩展说明
│   └── images/
│       └── care_model_onepager.jpg         # CARE 模型英文含义解析一页纸
├── examples/
│   ├── README.md                           # 5 个虚构对象端到端场景说明
│   ├── data/                               # 100% 虚构测试输入（候选人、全局 DNC、自定义配置）
│   └── run_smoke_test.py                   # 一键端到端 4 阶段冒烟测试与 6 项核心断言
├── care-curate/                            # Stage 1: 通用寻源、补全、去重与盲测交接（海外/国内双适配）
│   ├── SKILL.md
│   ├── references/
│   │   ├── onboarding_profile.md           # 任务启动画像访谈与字段定义
│   │   ├── sourcing_playbook.md            # 机构/个人双轨发散、反猜测邮箱与一手校验规则
│   │   ├── output_schema.md                # 标准数据字段与质量红线
│   │   └── adapters/
│   │       ├── README.md                   # 双适配器选型与扩展说明
│   │       ├── overseas_open_web.md        # Phase 1: 海外公开网寻源适配器
│   │       └── domestic_platforms.md       # Phase 2: 国内平台三层合规寻源适配器
│   ├── templates/
│   │   ├── profile.example.yaml            # 海外项目画像配置示例（虚构示例）
│   │   └── profile_domestic.example.yaml   # 国内项目画像配置示例（虚构示例）
│   └── scripts/
│       ├── dedup_list.py                   # 多维归一化去重（精确/域名/邮箱/模糊）
│       ├── export_sourcing_table.py        # 7 项质检 + CSV/XLSX 导出
│       └── handoff_to_audit.py             # 去偏置清洗，输出盲测输入 JSON
├── care-audit/                             # Stage 2: 引擎自适应背景核查与风险研判（海外/国内双适配）
│   ├── SKILL.md
│   ├── references/
│   │   ├── adaptive_engines.md             # Tier 1 / Tier 2 / Tier 3 引擎运行协议与提示词
│   │   ├── risk_packs.md                   # 3 项必选核心维度 + 5 套可插拔场景风险包
│   │   ├── verdict_standards.md            # 三级判定、一手依据硬门槛与防误杀校准原则
│   │   ├── rapid_review.md                 # 需复核清单的 A/B 分组与极简二选一拍板协议
│   │   └── adapters/
│   │       ├── README.md                   # 双适配器选型与采审分离接入说明
│   │       ├── overseas_open_web.md        # Phase 1: 海外权威注册库、制裁名单与新闻核查
│   │       └── domestic_platforms.md       # Phase 2: 国内信用/司法库、授权精扫与采审分离证据卡
│   ├── templates/
│   │   ├── audit_config.example.yaml       # 通用背调口径配置示例（虚构示例）
│   │   └── domestic_evidence_card.example.json # 国内采审分离标准证据卡示例（虚构示例）
│   └── scripts/
│       ├── normalize_audit_input.py        # 输入归一化、去偏置、机构抽取与盲测分片
│       ├── ingest_evidence_cards.py        # 国内封闭平台证据卡校验、去偏置与挂载打包
│       ├── triage_and_anonymize.py         # 自动分流、去模型标识、乱序封存密钥
│       ├── merge_audit_verdicts.py         # 机构联动、一手依据硬门槛校验（URL/证据卡）与合流
│       └── export_audit_deliverables.py    # 导出全量/待复核 CSV、可选 XLSX 与 Markdown 报告
├── care-reach/                             # Stage 3: 高信任多渠道破冰与定制触达（严格仅出草稿）
│   ├── SKILL.md
│   ├── references/
│   │   ├── outreach_principles.md          # 经典破冰六大底层法则与百万级实证共识
│   │   ├── scenario_playbooks.md           # 4 套可插拔场景蓝图（请教/邀约/合作/转介）
│   │   └── channels/
│   │       ├── README.md                   # 6 大渠道分流矩阵与预热规则
│   │       ├── email_direct_and_formal.md  # 极简冷邮件 & 正式机构邀约信规范
│   │       ├── social_overseas.md          # LinkedIn / X / Instagram（3-2-1 预热 + 短私信）
│   │       └── social_domestic.md          # 小红书 / 抖音 / B 站 / 微信破冰与风控红线
│   ├── templates/
│   │   └── reach_profile.example.yaml      # 通用触达定制画像模板（虚构示例）
│   └── scripts/
│       ├── prepare_reach_brief.py          # 背调门控准入（拦截高风险）+ 渠道分流与锚点槽位
│       └── lint_outreach_drafts.py         # 反 AI 套话、长度卡尺、风控与批量雷同度反群发质检
└── care-engage/                            # Stage 4: 双向持续同行、节奏跟进、草稿教练与闭环回流（严格仅出草稿）
    ├── SKILL.md
    ├── references/
    │   ├── engage_principles.md            # 信任公式、互惠承诺、SPIN 轻提问、微价值跟进与弱连接原则
    │   ├── reply_taxonomy.md               # 8 类对方行为状态、盲态判读协议与上游归因标签
    │   ├── coach_critique_rubric.md        # 两层指导：开口前信息补齐简报 + Trusted Advisor 信任公式草稿点评
    │   ├── cadence_and_channels.md         # 分渠道硬跟进上限、间隔天数与事后致谢/长尾保鲜节奏
    │   └── response_playbooks.md           # 全场景 EN/ZH 示范（微价值/体面收尾/转交/婉拒/SPIN 追问/教练改写）
    ├── templates/
    │   ├── engage_config.example.yaml      # 可定制跟进节奏、盲判与反催促禁词配置示例
    │   └── relationship_ledger.example.json# 关系与承诺台账标准结构示例（含原文依据与转介线索）
    └── scripts/
        ├── update_relationship_ledger.py   # 配置驱动状态机 + 严校验 + 全局 DNC 双向同步 + 承诺预警 + 上游回流
        ├── lint_followup_drafts.py         # 全局 DNC 拦截、配置化反催促、防复制粘贴、国内导流与单请求质检
        └── purge_entity.py                 # 按实体一键擦除本地工作区 JSON/CSV 记录（默认保留最小 DNC 抑制条目）
```

---

## 典型端到端流水线（C → A → R → E 四阶段全闭环）

```text
1. 配置项目画像 (project_profile.yaml) + 种子对象
        │
        ▼  [care-curate]
2. 机构/个人双轨寻源 → 一手核验 → dedup_list.py 去重 → export_sourcing_table.py 质检导出
        │
        ▼  handoff_to_audit.py（自动剥离推荐理由、优先级、内部备注等偏置字段）
3. 盲测输入 JSON (blind_handoff.json)
        │
        ▼  [care-audit]
4. normalize_audit_input.py（抽取关联机构、生成 ORG/PER 盲测分片）
        │  └── [国内封闭平台可选] ingest_evidence_cards.py（校验并挂载采审分离证据卡）
        ▼  自适应引擎执行（Tier 1 单模型双轮 / Tier 2 双模型 / Tier 3 多模型盲跑）
5. triage_and_anonymize.py（一致通过直出 + 分歧项去标识乱序仲裁）
        │
        ▼
6. merge_audit_verdicts.py（机构先审传导 + 一手 URL/证据卡硬门槛校验）
        │
        ▼
7. export_audit_deliverables.py → CSV / XLSX + Markdown 决策报告 + A/B 极简复核卡
        │
        ▼  [care-reach · 严格仅出草稿，绝不自动群发]
8. prepare_reach_brief.py（强制拦截 High Risk，对齐公开联系入口并分配渠道）
        │
        ▼  逐人补齐 1–2 个真实锚点 + 社媒 3-2-1 预热计划 + 按场景与渠道起草
9. lint_outreach_drafts.py（字数/套话/占位符/风控/跨稿雷同度反群发质检）→ 人工审核发出
        │
        ▼  [care-engage · 严格仅出草稿与教练点评，永久尊重退出权]
10. 盲态信号判读 → update_relationship_ledger.py（8 类对方行为状态、原文承诺预警、DNC 永久锁与今日待办）
        │
        ▼  开口前信息补齐简报（Layer 1）→ 按状态起草或信任公式草稿教练点评（Layer 2）
11. lint_followup_drafts.py（DNC + 反催促 + 防复制粘贴 + 单请求/缺失信息告警）→ 人工审核并回写台账
        │
        └── curate_feedback_summary.md（婉拒归因 + 渠道响应率 + 转介线索回流至 Step 1 care-curate）
```

---

## 路线图（Roadmap）

- [x] **v1.0**: `care-curate` + `care-audit`（Overseas Open-Web Edition，支持 Tier 1/2/3 自适应引擎与 4 套可插拔风险包）
- [x] **v1.1**: 新增国内平台双适配器（`domestic_platforms`）、第 5 套「国内商事信用与内容合规」风险包、采审分离证据卡导入脚本（`ingest_evidence_cards.py`）与双重一手依据硬门槛
- [x] **v1.2**: 开源 Stage 3 `care-reach`（高信任多渠道破冰起草：4 套可插拔场景 × 6 大海内外渠道 + 背调门控 + 反 AI 套话与反群发相似度质检，严格仅出草稿）
- [x] **v1.3**: 开源 Stage 4 `care-engage`（8 类回复分类、分渠道硬跟进上限、永久 Do-Not-Contact 锁、反催促/防重复质检与长期沉睡关系零索取微问候）
- [x] **v1.4**: 升级 `care-engage` 形成 `C → A → R → E → C` 完整闭环（判读与起草分离、原文证据承诺台账与逾期预警、开口前简报 + 《The Trusted Advisor》信任公式草稿教练点评、单请求低摩擦检测及婉拒归因/转介线索回流 `care-curate`）
- [x] **v1.5**: 信任漏洞加固与工程验收版（跨项目全局 DNC `~/.care/do_not_contact.json`、跨批次稳定 `entity_uid`、非法状态/缺日期/非法承诺人 fail-fast 退出、破冰锚点 URL+原句硬门槛、`engage_config.yaml` 脚本直读、`examples/run_smoke_test.py` 端到端测试、`purge_entity.py` 本地数据擦除与官网/文档全面对齐）

---

## 数据治理、保留期限与合规操作说明

背调与关系跟进阶段会在本地保存涉及自然人的公开信息与往来摘要，在 GDPR / CCPA / 中国个人信息保护法等框架下属于处理个人数据。请遵循以下本地操作规范：

1. **本地存储位置**：
   - 项目工作数据：位于你本地的 `workspace/` 目录（已被 `.gitignore` 忽略，请勿提交到任何公开仓库）；
   - 跨项目全局退出名单：默认位于 `~/.care/do_not_contact.json`（可通过 `--dnc-file` 或环境变量 `CARE_DNC_FILE` 指定其他路径）。
2. **建议保留期限**：
   - 未进入合作或已关闭的项目批次，建议在项目结束后 **30–90 天内**清理对应的 `workspace/` 背调与寻源中间文件，仅保留必要的关系台账与退出抑制记录。
3. **如何响应删除请求（擦除单个人的本地记录）**：
   ```bash
   # 1. 先演练确认将清理的文件与条数
   python3 care-crm-skills/care-engage/scripts/purge_entity.py \
     --workspace ./workspace --email target@example.org --dry-run
   # 2. 执行擦除（默认在全局 DNC 中保留最小防误重发条目；若需一并移除加 --also-remove-from-dnc）
   python3 care-crm-skills/care-engage/scripts/purge_entity.py \
     --workspace ./workspace --email target@example.org
   ```
   > 如本地还导出了 `.xlsx` 或 `.md` 报告，请一并删除或重新导出以确保完整擦除。
4. **合规边界与免责声明**：
   - 本套件仅用于对**公开可获取信息（OSINT）**进行结构化整理、客观风险提示及辅助起草个人/机构沟通草稿，不构成法律意见、征信报告或合规背书；
   - `care-reach` 与 `care-engage` **严格只生成人工审阅草稿与行动清单，不提供自动发送功能**；使用者须自行遵守目标地区反垃圾邮件法规（如 CAN-SPAM、GDPR、PECR 等）及各社交/商业平台服务条款（国内登录态浏览存在平台条款与账号风控风险，请保持低频人工节奏）；
   - 所有 `Needs Review` 与 `High Risk` 结果均为辅助决策参考，最终决定应由人工结合一手来源做出。

## License

[MIT License](./LICENSE)
