---
name: care-reach
description: >
  High-trust, multi-channel first-touch outreach and icebreaker drafting skill
  (Stage 3 of CARE: Curate -> Audit -> Reach -> Engage). Strictly audit-gated
  and draft-only (never auto-sends). Synthesizes timeless relationship-outreach
  classics and empirical reply-rate research across 4 pluggable scenario
  playbooks and 6 overseas/domestic channels (Direct Cold Email, Formal
  Institutional Email, LinkedIn, X/Instagram, Xiaohongshu/Douyin/Bilibili, and
  WeChat). Includes zero-dependency Python scripts for audit-gated intake,
  anti-AI-cliche linting, cross-draft anti-spam similarity checking, and human
  review exports.
---

# CARE — Reach（高信任多渠道破冰与定制触达 · 严格仅出草稿）

`care-reach` 是 **CARE** 框架的第三阶段，也是「前半段内部审慎做功（Curate + Audit）」转向「后半段真诚对外开口（Reach + Engage）」的第一道窗口。

本 Skill 贯彻 CARE 的核心主张：**Use Agents to scale care, not spam.**
- **严格背调门控（Audit-Gated）**：默认拦截一切未通过 `care-audit` 或评级为 `High Risk` 的对象，绝不为高风险主体起草触达文案；
- **严格仅生成草稿（Draft-Only, Zero Auto-Send）**：本 Skill 只产出经质检的待发草稿、预热清单与人工审核表，**绝不自动群发任何邮件或私信**，每一条触达均须由使用者人工复核后亲手发出；
- **高度可定制（Profile-Driven）**：任何个人或团队只需填写一份 `reach_profile.yaml`（发件人身份、核心价值主张、可提供的微价值、禁用词与期望语气），即可直接适配自身业务，无需改写规范正文。

---

## 执行流程（5 步闭环）

### Step 1：对齐项目触达画像（`reach_profile.yaml`）

如果当前工作区尚无 `reach_profile.yaml`，先用 1 轮极简提问向用户确认以下 5 项（如用户已给出则直接整理确认）：

1. **发件人身份与可信背书**：你以什么身份开口？（个人/机构、1 句客观经历或代表作，禁止自夸堆砌）
2. **核心触达目的与场景蓝图**（详见 [`references/scenario_playbooks.md`](./references/scenario_playbooks.md)）：
   - `peer_insight`：前辈/专家/学者请教与访谈
   - `high_trust_invitation`：高规格嘉宾、媒体、研究或文化机构邀约
   - `partnership_bd`：商业合作、品牌联名、创作者或生态伙伴破冰
   - `warm_intro_forwardable`：熟人转介「一键可转发邮件」
3. **可提供的微价值（Micro-Value）**：首触能先给对方带来什么具体价值？（如：针对对方作品的真观察、1 页精简数据/资料、对口资源连接或有意义的公开议题）
4. **目标语言与渠道偏好**：中/英/双语；首选邮件还是社媒私信（详见 [`references/channels/README.md`](./references/channels/README.md)）
5. **表达红线与禁词**：绝对不想出现的腔调、商业承诺或敏感表述

可参考 [`templates/reach_profile.example.yaml`](./templates/reach_profile.example.yaml) 保存至 `workspace/reach_profile.yaml`。

### Step 2：背调门控 + 全局退出拦截与渠道分流

运行前置脚本，把 `care-audit` 的 `final_verdicts.json`、`care-curate` 的公开联系表与跨项目全局退出名单（默认 `~/.care/do_not_contact.json`，可通过 `--dnc-file` 覆写）对齐，自动拦截 `global_do_not_contact`、`High Risk` 与未拍板 `Needs Review` 对象，统一使用跨批次稳定 `entity_uid` 作为 `target_id`，并为每位获准对象分配推荐渠道与锚点证据槽位：

```bash
python3 ./scripts/prepare_reach_brief.py \
  --audit workspace/audit_run/final_verdicts.json \
  --curate workspace/curate_output/curated_batch.csv \
  --output workspace/reach_run/reach_queue.json
```

> 若用户只针对单个已确认对象精写（没有运行前置批量表），也可以直接把单人信息写成 JSON/CSV 传入 `--input`，或直接在对话中按 Step 3–4 规则起草。

### Step 3：逐人补齐「1–2 个真实锚点」并规划预热动作

阅读 [`references/outreach_principles.md`](./references/outreach_principles.md)，在动笔写任何一句话之前，先为每个对象确认 **1–2 个高信噪比真实锚点**（例如对方近 6 个月的一篇文章、一次访谈、一个具体项目或开源作品中的某一具体观点）：

- **一手锚点证据门槛（与背调同级严苛）**：严禁凭印象捏造「拜读了您的某篇大作」。凡在草稿中引用对方作品、文章、笔记或演讲，**必须同时填入合法的 `anchor_source_url` 与原文摘录 `anchor_quote`**；`lint_outreach_drafts.py` 默认将 `anchor_verified` 设为 `false`，引用对方作品却缺来源链接或原句的草稿会直接判 `FAIL`；
- **绝不过度奉承**：不要连夸 3–4 句履历、母校或头衔（堆砌赞美容易暴露模板感、引发对方防备）；
- **先暖再触（社媒渠道必做）**：对于 LinkedIn、X、Instagram、小红书、抖音等社媒对象，在草稿前自动附上 **3-2-1 预热清单**（提前 1–3 天点赞/留 1 条有实质内容的公开评论，再发私信）。

### Step 4：按场景蓝图与渠道规范起草

结合选定的场景（[`references/scenario_playbooks.md`](./references/scenario_playbooks.md)）与对应渠道规范：
- **极简冷邮件 / 正式机构邀约信**：[`references/channels/email_direct_and_formal.md`](./references/channels/email_direct_and_formal.md)
- **LinkedIn / X / Instagram**：[`references/channels/social_overseas.md`](./references/channels/social_overseas.md)
- **小红书 / 抖音 / B 站 / 微信**：[`references/channels/social_domestic.md`](./references/channels/social_domestic.md)

起草时严守 5 条跨渠道硬规则：
1. **首触只赚第一句回复，绝不硬推**：首条消息不塞附件、不甩日历预约链接（如 Calendly）、不堆 500 字背景说明书；
2. **手机一屏可读**：严格遵守对应渠道的字数上限（极简冷邮件 50–125 词 / 120–240 字；社媒私信 ≤ 40–50 词 / 60–120 字；微信验证语 ≤ 30 字）；
3. **兴趣型低摩擦 CTA**：优先问兴趣或抛 1 个在手机上 2 句话就能回答的真问题（如「值得发你一页简要说明看看吗？」），避免硬约 30 分钟会议或含糊的 `"thoughts?"`；
4. **体面退路（Easy Out）**：给忙碌对象留出零压力的退出选项（如「如近期排期已满，完全不必勉强回复」）；
5. **零 AI 模板味**：彻底剔除 `I hope this email finds you well`、`delve`、`synergy`、`pick your brain`、「赋能/抓手/深度共创」等油腻套话。

将起草结果按标准结构落盘至 `workspace/reach_run/drafts_raw.json`。

### Step 5：「反 AI 味 + 反群发」自动质检并导出人工审阅包

运行质检与导出脚本，对每一条草稿以及整批草稿之间的雷同度执行硬检查：

```bash
python3 ./scripts/lint_outreach_drafts.py \
  --input workspace/reach_run/drafts_raw.json \
  --output-dir workspace/reach_run/deliverables \
  --max-similarity 0.72
```

脚本自动检查 **6 项硬质量指标**：
1. **全局 DNC 与渠道合法性校验**：命中全局退出名单或传入未定义渠道键直接报 `FAIL`；
2. **渠道字数/词数提醒**：不同渠道自动套用各自上限，超长即提示人工精简；
3. **AI 套话与低回复词扫描**：自动命中中英文高频垃圾感/AI 味禁用表达（支持 `--profile` 导入自定义禁词）；
4. **首触高摩擦元素拦截**：自动检测首触是否混入日历预约链接（`calendly.com`/`cal.com` 等）、社媒私信外链或小红书/抖音站外导流风险；
5. **个性化锚点一手证据硬门槛**：默认 `anchor_verified: false`；凡正文引用对方作品/文章/笔记却缺合法 `anchor_source_url` 或 `anchor_quote`，直接报 `FAIL`；
6. **未替换占位符与批量雷同度审计（Anti-Blast Check）**：拦截 `[Name]`/`TBD` 占位符；批量 ≥ 2 份草稿时逐对计算文本相似度，超过阈值（默认 `0.72`）直接标 `FAIL`。

质检通过后自动导出：
- `reach_drafts_review.csv`（UTF-8-SIG，含人工审阅列 `human_approval_status`，默认 `PENDING_REVIEW`）
- `reach_drafts_review.xlsx`（装有 `openpyxl` 时自动生成）
- `reach_drafts.md`（按对象分卡片排版，包含预热动作、主体草稿、兴趣型 CTA 与待人工确认的发送入口，方便逐条人工复核后复制发送）
- `lint_report.json`（全量质检明细）
