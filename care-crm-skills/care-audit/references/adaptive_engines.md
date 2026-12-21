# Adaptive Execution Engines（三档自适应背调引擎规范）

`care-audit` 不强制要求多模型环境。启动任务时，先检查当前环境实际可用的模型数量，自动选择对应档位。

---

## 档位选择矩阵

| 档位 | 条件 | 核心机制 | 推荐对象 |
| :--- | :--- | :--- | :--- |
| **Tier 1：单模型双轮隔离** | 仅有 1 个模型可用 | Pass 1 中立采集客观事实与一手链接（禁定级）→ Pass 2 切换怀疑论独立复核、验真并定级 | **ChatGPT Desktop（Codex 模式）**、单一 CLI 或单一 Agent 用户 |
| **Tier 2：双模型交叉校验** | 有 2 个不同模型可用 | 双模型独立盲跑同一分片 → 一致 `Pass` 直通 → 分歧或风险项由一手链接复核裁决 | 拥有 2 个主流模型接口/CLI 的团队 |
| **Tier 3：多模型盲跑 + 双盲仲裁** | 有 3 个及以上独立模型可用 | 多模型并行独立盲跑 → 脚本去模型名并随机打乱来源顺序 → 对分歧与命中项执行双盲仲裁 | 大批量名单或高敏感度合规场景 |

---

## Tier 1：单模型双轮隔离（重点针对单模型 Agent 环境优化）

在单模型环境下，最大的质量风险是「模型在同一轮生成里先下结论、再挑证据佐证自己（确认偏误）」以及「凭训练记忆把重名者的负面张冠李戴」。Tier 1 通过**物理拆分为两轮 + 中间落盘 JSON**来阻断这两种偏差：

### Pass 1：中立事实采集员（Neutral Fact Collector）
- **输入**：仅读取 `blind_orgs.json` 或 `blind_people.json` 分片 + 启用的风险包列表。
- **行为约束**：
  - 针对每个对象，按 [`adapters/overseas_open_web.md`](./adapters/overseas_open_web.md) 的官方注册库、制裁名单与主流新闻执行客观检索；
  - 必须记录每一条关键事实对应的原始公开 URL（`evidence_urls`）；
  - **严禁在 Pass 1 下 `High Risk` 结论**——如果发现潜在风险线索，仅记录客观事实描述、原始 URL 与 `preliminary_signal`（`clean` / `signal_found` / `insufficient_info`），并将 `verdict` 统一设为 `Pending_Pass2`（或无任何异常时设为 `Pass` 但仍须记录所检渠道）；
  - 将结果写入 `workspace/audit_run/runs/pass1_facts.json`。

### Pass 2：怀疑论独立复核官（Skeptical Verifier & Arbiter）
- **隔离建议**：
  - 若当前宿主支持发起独立子任务/子对话，将 `arbitration_queue.json` 交给全新子任务执行 Pass 2；
  - 若在同一对话内执行，先运行 `triage_and_anonymize.py --mode single-pass` 生成干净的待核验队列，再严格切换为「怀疑论审计员」视角逐条复查。
- **Pass 2 必查 4 问（对每条记录逐一打勾）**：
  1. **链接真伪核验**：Pass 1 给出的每一条负面/异常 URL 是否真实可访问，且原文确实指向该主体的实质问题（而非断章取义、旧闻反转或第三方搬运页）？
  2. **重名排雷**：如果姓名常见，负面报道中的主体是否与待审对象共享至少 **2 个独立身份锚点**（机构、城市、领域、履历年份或官方账号）？不满足则剔除该线索。
  3. **常规噪音排除**：命中的所谓敏感信号是否只是官网国家下拉菜单、通用隐私条款、第三方广告位或同领域普通学术引述？若是则直接排除。
  4. **低曝光公平原则**：若对方只是普通从业者、小机构或公开报道极少，且未查到任何可信负面，严禁扣分或判 `Needs Review`，应直接定为 `Pass` 并加注 `low_footprint`。
- **输出**：写入 `workspace/audit_run/triage/arbitration_decisions.json`。

---

## Tier 2：双模型交叉校验（Dual-Model Cross-Check）

1. 将同一份盲测分片分别交给两个不同模型（如 Model X 与 Model Y），双方**互不可见**对方结果，各自输出标准单引擎 JSON（落盘至 `runs/engine_1.json` 与 `runs/engine_2.json`）。
2. 运行 `triage_and_anonymize.py --runs runs/engine_*.json --mode multi`。
3. 分流规则：
   - 双方一致 `Pass` 且均无风险旗标 → 直接进入 `auto_passed.json`；
   - 任意一方标 `Needs Review` / `High Risk`，或双方结论不一致 → 去模型标识、随机编号为 `Source_A` / `Source_B` 进入 `arbitration_queue.json`。
4. 仲裁轮打开双方提供的一手 URL 逐条核验原文，按 [`verdict_standards.md`](./verdict_standards.md) 输出 `arbitration_decisions.json`。

---

## Tier 3：多模型盲跑 + 双盲仲裁（Multi-Model Blind + Double-Blind Arbitration）

1. 3 个及以上独立模型各自并行盲跑同一批盲测分片，各自落盘至 `runs/engine_<id>.json`。
2. 运行 `triage_and_anonymize.py --runs runs/engine_*.json --mode multi`：
   - 全票 `Pass` 且零风险旗标 → 自动直通 `auto_passed.json`；
   - 任何 1 路提出异常或分歧 → 剥离全部模型名、厂商名与推理痕迹（脚本自动跑正则泄露扫描），按条目重新随机打乱映射为 `Source_A` / `Source_B` / `Source_C`…，将真实映射封存在 `sealed_key.json` 中；
3. 仲裁轮在**完全不知道哪份报告来自哪个模型**的前提下，只依据可验证的一手公开 URL 逐条裁决并写入 `arbitration_decisions.json`。
4. `merge_audit_verdicts.py` 在锁定全部终判后才解封 `sealed_key.json`，仅用于事后统计各来源命中率与审计留痕。

---

## 标准引擎输出 JSON 契约（Pass 1 / 各独立引擎统一遵守）

每个运行结果文件（`runs/*.json`）遵循如下极简 JSON 结构，便于所有脚本零改造解析：

```json
{
  "engine_id": "engine_1",
  "run_mode": "pass1_facts",
  "timestamp": "2026-01-15T10:00:00Z",
  "results": [
    {
      "audit_id": "ORG-0001",
      "name": "Acme Sustainability Foundation",
      "entity_type": "org",
      "verdict": "Pass",
      "confidence": "high",
      "risk_flags": [],
      "dimensions": {
        "identity_verification": "Registered UK charity #0000000 (synthetic), active status confirmed on official registry.",
        "commercial_legal_compliance": "No sanctions, regulatory enforcement, or major litigation found.",
        "public_reputation": "Positive trade press coverage; no controversies identified."
      },
      "summary": "Verified active nonprofit organization with transparent filings and no adverse public findings.",
      "evidence_urls": [
        "https://example.org/about"
      ],
      "low_footprint": false
    }
  ]
}
```

## 标准仲裁 / Pass 2 输出 JSON 契约（`arbitration_decisions.json`）

```json
{
  "arbiter_mode": "tier1_pass2_verifier",
  "decisions": [
    {
      "audit_id": "PER-0002",
      "final_verdict": "Needs Review",
      "review_group": "B",
      "risk_flags": ["regulatory_dispute"],
      "key_finding": "Named in a 2024 industry regulator inquiry regarding disclosure practices; case remains open.",
      "verdict_rationale": "Verified via official regulator notice; not yet a final sanction, so classified as Needs Review (Group B) for human sign-off.",
      "binary_options": {
        "option_a": "Proceed with standard engagement while noting the open inquiry.",
        "option_b": "Defer engagement until the regulator publishes a final ruling."
      },
      "evidence_urls": [
        "https://example.gov/notices/case-2024-001"
      ],
      "low_footprint": false
    }
  ]
}
```
