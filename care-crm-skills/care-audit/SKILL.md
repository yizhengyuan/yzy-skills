---
name: care-audit
description: >
  Engine-agnostic due diligence and background-verification skill (Stage 2 of
  CARE: Curate -> Audit -> Reach -> Engage) supporting both Overseas Open-Web
  (`overseas_open_web`) and Domestic Platforms (`domestic_platforms` with
  Capture-vs-Audit evidence cards) adapters. Automatically adapts to available
  models: Tier 1 Single-Model Two-Pass Isolation (ideal for ChatGPT Desktop
  Codex), Tier 2 Dual-Model Cross-Check, or Tier 3 Multi-Model Blind +
  Double-Blind Arbitration. Supports 3 core risk dimensions plus 5 pluggable
  risk packs, primary evidence hard gate (URL or verified Evidence Card),
  anti-false-positive calibration, rapid binary review, and zero-dependency
  CSV/Excel/Markdown exports.
---

# CARE — Audit（引擎自适应背景核查与风险研判 · 海外/国内双适配器）

`care-audit` 是 **CARE** 框架的第二阶段，支持**海外公开网络（`overseas_open_web`）**与**国内平台采审分离（`domestic_platforms`）**双适配器，执行**客观、可溯源、防误杀**的背景调查与风险分级。

本 Skill 的核心特性是**不绑定特定厂商或多个外部模型**：无论你只有 1 个模型（如仅使用 ChatGPT Desktop 的 Codex 模式），还是拥有 2 个或 3 个以上独立模型，都能自动匹配对应的防偏置执行档位。

---

## 核心原则（启动前必读）

1. **盲测零偏置输入**：不读取上游推荐理由、VIP 标签、优先级或内部好恶备注；先通过 `normalize_audit_input.py` 清洗输入并拆分机构与个人。
2. **先机构、后个人（Org-First）**：先核查名单中涉及的所属机构/雇主/主办方，再核查个人；机构级高风险会自动同步给关联个人记录，避免漏判与重复检索。
3. **一手依据硬门槛（Primary Evidence Hard Gate）**：任何 `High Risk`（高风险）判定**必须**附带至少 1 条真实可核验的 **一手公开 URL**（海外与开放网适用）或至少 1 张经 `ingest_evidence_cards.py` 校验通过的 **完整结构化采集证据卡**（专用于微信视频号/App 笔记/企查查导出页等国内封闭平台，须含平台、主体名、采集时间、原文摘录及截图或链接留底）。两者皆缺的传闻或模型记忆**严禁**定为 `High Risk`，脚本将强制降级为 `Needs Review`。
4. **反误杀校准（Anti-False-Positive Calibration）**：严守低曝光普通人不歧视、重名双锚点排除、网站国家下拉框防误报三条硬规则（详见 [`references/verdict_standards.md`](./references/verdict_standards.md)）。

---

## 执行流程（6 步闭环）

### Step 1：确认执行引擎档位与风险包配置

启动新一批次背调前，若工作区尚无 `audit_config.yaml`，先与用户用 1 轮极简确认（若用户已指定则直接执行）：

1. **可用引擎档位**（详见 [`references/adaptive_engines.md`](./references/adaptive_engines.md)）：
   - **Tier 1 — 单模型双轮隔离（默认/单 Agent 推荐）**：仅使用当前 1 个模型（如 ChatGPT Desktop Codex），强制拆分 **Pass 1（中立事实采集，禁止定级）** 与 **Pass 2（怀疑论独立开链验真 + 排重名 + 最终定级）**。
   - **Tier 2 — 双模型交叉校验**：用户具备 2 个独立模型时，双方独立盲跑，分歧项由一手 URL 复核裁决。
   - **Tier 3 — 多模型盲跑 + 双盲仲裁**：用户具备 3 个及以上独立模型时，多路并行盲跑 → 去模型标识乱序 → 仅对分歧或风险命中项做双盲仲裁。
2. **风险核查维度**（详见 [`references/risk_packs.md`](./references/risk_packs.md)）：
   - **3 项必选核心维度**（默认始终开启）：身份与主体核验 / 商业法律与监管合规 / 公众声誉与重大争议。
   - **5 套可插拔场景风险包**（按需勾选 0–5 项，或补充自定义口径）：
     - `pack_brand_safety`（商业品牌安全与合作冲突）
     - `pack_cross_border`（跨境与公共事务合规——完全中性，按用户自身合规清单配置）
     - `pack_academic_integrity`（学术诚信与机构资质）
     - `pack_nonprofit_governance`（非营利组织与资助透明度）
     - `pack_domestic_compliance`（国内商事信用与内容合规——适配 `domestic_platforms`）
3. **数据源适配器**：按待审主体地域选择 `overseas_open_web`（[`references/adapters/overseas_open_web.md`](./references/adapters/overseas_open_web.md)）、`domestic_platforms`（[`references/adapters/domestic_platforms.md`](./references/adapters/domestic_platforms.md)）或 `dual`（双轨并用）。

可参考 [`templates/audit_config.example.yaml`](./templates/audit_config.example.yaml) 保存至 `workspace/audit_config.yaml`。

### Step 2：输入归一化、去偏置与机构先审分片

接受 `care-curate` 的 `blind_handoff.json`，或用户直接提供的任意 `.csv` / `.xlsx` / `.json` 名单，先运行归一化脚本：

```bash
python3 ./scripts/normalize_audit_input.py \
  --input workspace/input_list.csv \
  --output-dir workspace/audit_run/input \
  --shard-size 15
```

脚本会自动完成：
- 剥离主观推荐字段，生成干净的 `audit_id`（`ORG-0001`、`PER-0001`）；
- 从个人记录的 `organization` 字段中自动抽取未重复的关联机构，补充到 `blind_orgs.json` 并建立 `linked_org_audit_id` 关联，便于先审机构、后审个人；
- 按 `--shard-size` 自动分片，防止大批量名单撑爆上下文。

### Step 2.5（国内封闭平台可选）：导入「采审分离」结构化证据卡

若本次启用 `domestic_platforms` 或 `dual` 适配器，且已通过授权浏览器或人工速查回收了微信公众号、视频号、小红书或企查查等封闭源事实，先运行证据卡校验与挂载脚本（剥离任何主观评判字段，确保盲测中立）：

```bash
python3 ./scripts/ingest_evidence_cards.py \
  --cards workspace/domestic_cards.json \
  --manifest workspace/audit_run/input/manifest.json \
  --output workspace/audit_run/evidence_bundle.json \
  --attach-shards workspace/audit_run/input/shards_with_evidence
```

### Step 3：按选定档位执行检索与验真

严格按照 [`references/adaptive_engines.md`](./references/adaptive_engines.md) 与已选数据源适配器（海外 [`overseas_open_web.md`](./references/adapters/overseas_open_web.md) / 国内 [`domestic_platforms.md`](./references/adapters/domestic_platforms.md)）执行：

- **先跑 `blind_orgs` 分片，再跑 `blind_people` 分片**；
- **Tier 1（单模型双轮隔离）**：
  1. 先跑 **Pass 1**，按标准 JSON 格式输出客观事实摘要、已访问的一手 URL 与原始线索，保存至 `workspace/audit_run/runs/pass1_facts.json`（此时 `verdict` 统一标记为 `Pass1_Collected` 或初筛信号，绝不直接终判）；
  2. 再以全新隔离思路（或在支持的宿主中开启独立子任务）跑 **Pass 2**，读取 `pass1_facts.json` 后逐条检验核心 URL 是否真实支持论断、是否存在重名混淆/下拉框误报/低曝光误杀，输出最终校验 JSON。
- **Tier 2 / Tier 3（双/多模型盲跑）**：
  1. 各模型独立读取同一盲测分片，各自落盘至 `workspace/audit_run/runs/engine_<name>.json`；
  2. 进入 Step 4 自动分流与去标识匿名化。

### Step 4：自动分流、去标识与匿名仲裁队列

运行分流与匿名化脚本（同时支持 1 份、2 份或 3+ 份运行结果 JSON）：

```bash
python3 ./scripts/triage_and_anonymize.py \
  --runs workspace/audit_run/runs/*.json \
  --output-dir workspace/audit_run/triage \
  --mode auto
```

脚本会自动完成：
- **多引擎模式**：所有引擎一致判定 `Pass` 且无风险旗标的对象直接进入 `auto_passed.json`；任何存在分歧、命中 `Needs Review` / `High Risk`、或证据缺失的对象进入 `arbitration_queue.json`，并自动剥离所有模型名称/厂商字样、按条目随机打乱顺序（`Source_A`、`Source_B`…），将映射表封存至 `sealed_key.json`；同时运行正则泄露自检，确保匿名队列零模型名泄露。
- **单引擎 Pass 1 模式**：自动把全部对象或存在任何待核验信号的条目打包进 `arbitration_queue.json` 交由 Pass 2 怀疑论复核轮逐一裁决。

按 [`references/adaptive_engines.md`](./references/adaptive_engines.md) 中的仲裁/Pass-2 规范，针对 `arbitration_queue.json` 产出 `workspace/audit_run/triage/arbitration_decisions.json`。

### Step 5：机构联动传导与一手链接硬门槛合流

运行合流脚本，将直通项、仲裁/Pass-2 裁决与机构传导规则合并，并在锁定最终结论后校验一手链接门槛：

```bash
python3 ./scripts/merge_audit_verdicts.py \
  --manifest workspace/audit_run/input/manifest.json \
  --auto-passed workspace/audit_run/triage/auto_passed.json \
  --decisions workspace/audit_run/triage/arbitration_decisions.json \
  --sealed-key workspace/audit_run/triage/sealed_key.json \
  --evidence-bundle workspace/audit_run/evidence_bundle.json \
  --output workspace/audit_run/final_verdicts.json
```

脚本内置两项硬保险：
1. **机构先审联动**：若个人所关联机构被判 `High Risk`，自动为该个人附加机构风险联动警告并将 `Pass` 提升为至少 `Needs Review`（默认开启，可通过参数调整）；
2. **一手依据硬门槛**：若任意记录最终定级为 `High Risk` 但既缺少合法 `http(s)://` 链接、又缺少经校验的完整结构化证据卡（`evidence_refs`），脚本强制将其降级为 `Needs Review` 并写入 `qa_downgrade_reason: "missing_primary_evidence_for_high_risk"`，彻底杜绝无源定罪。

### Step 6：导出通用交付件与极简复核清单

运行导出脚本生成通用表格与结构化 Markdown 报告：

```bash
python3 ./scripts/export_audit_deliverables.py \
  --input workspace/audit_run/final_verdicts.json \
  --output-dir workspace/audit_run/deliverables \
  --title "Overseas Due Diligence Report" \
  --config workspace/audit_config.yaml
```

输出文件（零额外字体或 PDF 引擎依赖）：
- `audit_results_all.csv`：全量背调结果表（UTF-8-SIG，Excel 直接打开不乱码）
- `audit_needs_review.csv`：仅含 `Needs Review` 与 `High Risk` 的聚焦待复核表
- `audit_results.xlsx`：当环境安装 `openpyxl` 时自动生成多 Sheet 工作簿（`Summary` / `All Results` / `Needs Review & High Risk`）
- `audit_report.md`：包含总览 KPI、启用的风险包口径、`High Risk` 一手证据台账、**A/B 分组极简复核拍板卡**（详见 [`references/rapid_review.md`](./references/rapid_review.md)）与全量明细表。

如果结果中包含 `Needs Review` 项，按 [`references/rapid_review.md`](./references/rapid_review.md) 向用户呈现极简二选一决策卡，用户拍板后即可回写并终结本批次。
