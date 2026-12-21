---
name: care-curate
description: >
  Universal sourcing, deduplication, public-contact enrichment, and
  blind-handoff skill (Stage 1 of CARE: Curate -> Audit -> Reach -> Engage).
  Supports both Overseas Open-Web (`overseas_open_web`) and Domestic Platforms
  (`domestic_platforms`) adapters. Use whenever the user needs to discover
  organizations, brands, media, or individuals from seed examples, enrich an
  existing list with verified official roles and public contacts, deduplicate
  candidate tables, or prepare a bias-stripped blind input file for downstream
  due diligence (care-audit).
---

# CARE — Curate（通用寻源与名单整理 · 海外/国内双适配器）

`care-curate` 是 **CARE** 框架的第一阶段，支持**海外公开网络（`overseas_open_web`）**与**国内公开/区域平台（`domestic_platforms`）**双适配器，执行结构化找人、找机构、存量名单补全、自动去重与下游背调盲测交接。

本 Skill **不预置任何特定行业、活动或地域偏见**。每次启动新项目前，先通过 `project_profile` 明确本次任务的目标画像、排除边界与输出字段。

---

## 三大工作模式（先判定再执行）

| 模式 | 触发场景 | 核心动作 | 输出物 |
| :--- | :--- | :--- | :--- |
| **Mode A：种子发散寻源** | 用户给出目标画像 + 3–10 个标杆种子，要求拓展新候选池 | 机构/个人双轨发散 → 一手官网核验 → 去重 → 质检导出 | `curated_list.csv`（可选 `.xlsx`）+ QA 报告 + 盲测交接 JSON |
| **Mode B：存量名单补全** | 用户已有 CSV/Excel/文本名单，要求核验职务、补公开联系渠道与背景摘要 | **100% 保留原行顺序与原始 ID** → 逐条官网核验 → 反猜测补全公开入口 → 质检导出 | 补全后的 `enriched_list.csv`（可选 `.xlsx`）+ 变更摘要 |
| **Mode C：清洗与盲测交接** | 用户已有多份外部名单，要求合并去重并直接送入 `care-audit` | 多维归一化去重 → **剥离推荐理由/优先级/内部备注等偏置列** → 生成盲测输入 | `deduped_list.csv` + `blind_handoff.json` |

---

## 执行流程（5 步闭环）

### Step 1：对齐项目画像（新项目必做）

如果当前工作区尚无 `project_profile.yaml`，先阅读 [`references/onboarding_profile.md`](./references/onboarding_profile.md)，用最多 1 轮简洁提问确认以下 5 项核心输入（如用户已在首轮说明，则直接整理确认，不重复发问）：

1. **业务目标与场景**（例如：商业合作、行业论坛嘉宾、海外媒体/播客传播、科研合作、公益伙伴）；
2. **目标地理范围与语言**（例如：英国/欧洲、北美、亚太英语区、全球公开网）；
3. **目标对象类型与画像**（机构 / 个人 / 双轨；细分赛道与岗位职级）；
4. **明确排除条件**（例如：竞品、已合作名单、不相关子行业、规模下限）；
5. **标杆种子清单**（3–10 个「最像理想目标」的真实机构或个人，用于校准检索方向与相关性口径）。

可参考海外示例 [`templates/profile.example.yaml`](./templates/profile.example.yaml) 或国内示例 [`templates/profile_domestic.example.yaml`](./templates/profile_domestic.example.yaml)，将确认后的口径保存至工作区 `workspace/project_profile.yaml`。

### Step 2：按适配器执行双轨检索与一手核验

阅读 [`references/sourcing_playbook.md`](./references/sourcing_playbook.md) 并按目标地域加载对应数据源适配器（详见 [`references/adapters/README.md`](./references/adapters/README.md)）：
- **海外寻源**：[`references/adapters/overseas_open_web.md`](./references/adapters/overseas_open_web.md)
- **国内平台寻源**：[`references/adapters/domestic_platforms.md`](./references/adapters/domestic_platforms.md)（支持公开公网、用户授权登录态浏览器与封闭 App 人工速查三层合规采集）

执行时严格遵循以下四条硬红线：

1. **先机构、后个人（Org-First）**：优先锁定高契合机构、学会、媒体、实验室或社区，再从其官方团队页（Team / Editorial / Leadership / Faculty / Advisory Board）定位关键个人，显著降低「找错人、职务过期」概率。
2. **一手页面直连核验（Primary-Source Rule）**：每一条入表记录都必须能回溯到至少 1 个**真实、可打开的一手公开页面**（官网关于页、官方目录、ORCID/机构档案、官方公开社媒主页）。严禁凭模型记忆编造不存在的职位、头衔或网页链接。
3. **绝对禁止猜测邮箱（Zero Email Guessing）**：
   - 只记录公开页面明文展示的邮箱（个人公开工作邮箱、官方 `press@` / `info@` / `office@`）或官方联系表单 URL；
   - **严禁**按 `firstname.lastname@domain.com` 自行拼接未在公开页面出现过的邮箱；
   - 如仅找到官方 Contact 页面或 LinkedIn/X 公开入口，如实填入 `contact_url` 并将 `contact_email` 留空，并在 `contact_channel_type` 标明渠道类型。
4. **存量模式零破坏（Mode B 硬约束）**：补全用户既有表格时，严禁擅自删行、打乱原顺序或篡改原始 ID；若发现原名单某人已离职或信息存疑，在 `verification_status` 与 `notes` 中如实标注，保留原记录供用户裁决。

### Step 3：自动化多维去重

如果用户提供了已有主表（已邀请/已合作/已建档名单），或本轮分多赛道并行检索产出了多份草稿，必须运行去重脚本：

```bash
python3 ./scripts/dedup_list.py \
  --input workspace/candidates_raw.json \
  --existing workspace/existing_master.csv \
  --output workspace/candidates_deduped.csv \
  --report workspace/dedup_report.json
```

脚本按「精确规范名 → 官网主域名/邮箱一致 → 机构+人名近似模糊匹配」三层标记 `exact_duplicate`、`domain_or_email_match`、`possible_fuzzy_duplicate` 与 `new`。对 `possible_fuzzy_duplicate` 项做快速人工/Agent 确认后再进入导出。

### Step 4：7 项自动质检并导出通用交付表

字段口径见 [`references/output_schema.md`](./references/output_schema.md)。运行质检导出脚本，自动产出 UTF-8-SIG `.csv`（全平台 Excel 直接双击不乱码）及可选 `.xlsx`（环境装有 `openpyxl` 时自动生成）：

```bash
python3 ./scripts/export_sourcing_table.py \
  --input workspace/candidates_final.json \
  --output-dir workspace/curate_output \
  --prefix curated_batch
```

脚本会自动执行 **7 项硬质检**：
1. 必填字段完整性（`entity_id`、`entity_type`、`name`、`country_or_region`、`source_url`）；
2. `entity_type` 枚举合法性（`org` / `person`）；
3. 零重复 `entity_id` 与零重复规范化主体键；
4. `official_url` / `source_url` / `contact_url` URL 格式合法性（仅允许 `http://` 或 `https://`）；
5. 邮箱格式合法性及反猜测审计（存在邮箱时必须同时具备 `source_url` 或 `contact_url` 来源依据，且不含 `example.com` 等占位域名）；
6. 个人记录的机构/职务完整性提示；
7. 去除异常控制字符与首尾多余空白。

若质检存在阻塞级错误（`errors > 0`），先修复源数据再重新运行，直到 0 Error 通过。

### Step 5：去偏置交接至 `care-audit`（关键防偏置边界）

在将名单送入背景调查前，**严禁**直接把包含 `priority`、`relevance_reason`、`why_recommended`、`internal_notes` 的业务表喂给背调模型，以免推荐语气诱导确认偏误。必须运行交接脚本剥离全部评价性字段：

```bash
python3 ./scripts/handoff_to_audit.py \
  --input workspace/curate_output/curated_batch.csv \
  --output workspace/curate_output/blind_handoff.json
```

生成的 `blind_handoff.json` 仅保留客观身份锚点，可直接作为 `care-audit` 中 `normalize_audit_input.py` 的输入文件。

---

## 跨环境与大批量执行提示

- **单模型 Agent 环境（如 ChatGPT Desktop Codex）**：单次批量超过 25 条时，按赛道分批检索（每批 10–15 条）并落盘到 `workspace/shards/`，最后合并去重，避免单轮上下文过长导致幻觉或漏校验。
- **支持子代理的 Agent 环境**：可按不同检索赛道（如行业协会、专业媒体、研究机构、独立创作者）并行启动检索子任务，汇总后统一调用 `dedup_list.py`。
- **关于双平台适配器**：已内置海外公开网（[`references/adapters/overseas_open_web.md`](./references/adapters/overseas_open_web.md)）与国内平台（[`references/adapters/domestic_platforms.md`](./references/adapters/domestic_platforms.md)）两套适配器，跨境项目可同时启用 `dual` 模式；扩展其他区域请参阅 [`references/adapters/README.md`](./references/adapters/README.md)。
