---
name: care-engage
description: >
  High-trust follow-up, blind reply-triage, quote-backed commitment tracking,
  Trusted-Advisor draft coaching, graceful-decline, and dormant-tie maintenance
  skill (Stage 4 of CARE: Curate -> Audit -> Reach -> Engage). Strictly
  draft-only and rhythm-disciplined (never auto-sends, never nags, and
  permanently honors Do-Not-Contact opt-outs). Separates blind reply
  classification from drafting, tracks quote-verified mutual commitments,
  supports both Pre-Reply Context Briefs and Coach Critique mode (Maister's
  Trust Equation), and feeds decline reasons and referral leads back to
  care-curate. Includes zero-dependency Python scripts.
---

# CARE — Engage（双向持续同行、节奏跟进、草稿教练与长期关系维系 · 严格仅出草稿）

`care-engage` 是 **CARE** 框架的第四阶段，负责接住 `care-reach` 发出后的全部后续互动：把传统 CRM 功利短视的「催单打扰 / 签单即止（Chase / Close）」，升级为**克制有节奏的跟进、体面婉拒留桥、可信承诺兑现与长期弱连接复利（Engage）**，并将婉拒归因与转介线索回流给 Stage 1 `care-curate`，让整套 CARE 从直线流水线进化为自校准飞轮（`C → A → R → E → C`）。

本 Skill 坚持四条不可违背的底线：
1. **阶段只看对方动作 + 判读与起草分离**：状态严格按「对方做了什么」定义（不按我方发了几封邮件定义）；遇到高语境或模糊回复，先盲态判读对方原话、再进入起草，防止把客套婉拒错读为有意向；
2. **承诺台账 + 原文证据硬门槛**：明确追踪「我方答应了什么 / 对方答应了什么 / 各自到期日」；**无原文引用（`source_quote`）不得记为对方已承诺**，我方承诺到期日享有最高预警优先级；
3. **绝不催促骚扰 + 绝不空手敲门**：每条渠道严格锁死最大跟进次数（邮件默认最多 2–3 轮，社媒/微信默认最多 1 轮），达上限自动转入体面收尾与停手归档；彻底禁用 `"Just checking in"` / 「您看到了吗」等零价值催促句，且单封只留 1 个低摩擦请求；
4. **永久尊重退出权 + 严格仅出草稿**：任何 `hard_opt_out` 永久锁入 `do_not_contact` 不可逆；所有回复、跟进与点评均仅生成人工审阅内容，绝不自动发送。

---

## 两种常用入口

- **入口 A（批量关系台账与每日跟进）**：按下方 5 步闭环维护 `relationship_ledger.json`，每天产出承诺预警、今日待办简报（含缺失信息提醒）、草稿审阅包与回流给 `care-curate` 的复盘摘要。
- **入口 B（单条消息盲判 / 草稿教练点评）**：直接贴入一段对方回复（邮件/微信/社媒截图文字）或你自己写好的草稿，先运行 [`references/reply_taxonomy.md`](./references/reply_taxonomy.md) 的盲态判读协议，再按 [`references/coach_critique_rubric.md`](./references/coach_critique_rubric.md) 输出「开口前信息补齐简报」或基于《The Trusted Advisor》信任公式的「教练点评 + 保留原声改写」。

---

## 执行流程（5 步闭环）

### Step 1：对齐跟进节奏与关系台账配置

如果工作区尚无 `engage_config.yaml`，可参考 [`templates/engage_config.example.yaml`](./templates/engage_config.example.yaml) 快速确认 3 项参数（不填则使用默认最佳实践）：
1. **渠道跟进上限与间隔**（默认：邮件首触后 Day +4 / +10 / +18 最多 3 次；正式机构邮件 2 次；LinkedIn 2 次；X/IG/小红书/抖音/微信 1 次）；
2. **休眠/沉睡关系回访周期**（默认：合作结束后 48 小时致谢，`timing_not_now` 90 天后轻联，长期弱连接 120–180 天零索取微问候）；
3. **本批次可提供的微价值素材**（一页总结、新数据、公开成果或合适转介人选）。

### Step 2：盲态判读往来信号 → 更新台账与承诺预警

先按 [`references/reply_taxonomy.md`](./references/reply_taxonomy.md) 的**盲态信号判读协议**（只看对方原文、屏蔽我方期望）识别每条新回复的 8 类状态、原文证据、双方承诺（`commitments`）、缺失信息（`missing_info`）以及可选的婉拒归因（`outcome_reason`）与转介线索（`referral_leads`），再运行台账引擎：

```bash
python3 ./scripts/update_relationship_ledger.py \
  --config workspace/engage_config.yaml \
  --ledger workspace/engage_run/relationship_ledger.json \
  --updates workspace/engage_run/latest_updates.json \
  --output-dir workspace/engage_run \
  --as-of 2026-12-21
```

脚本会自动完成：
- **严格输入校验（Fail-Fast）**：任何非法 `status`（如误写 `opt_out`）、缺失或非法 `last_touch_date`、未知 `channel` 或非法承诺 `owner` 均立即以退出码 `2` 报错中止，绝不静默排入跟进队列；
- **读取 `--config engage_config.yaml`**：动态生效用户自定义的各渠道 `max_followups`、`intervals_days` 与休眠周期（8 类核心活跃状态 + 达上限后的 `closed_no_reply` 归档终态）；
- **跨项目全局 DNC 双向同步**：自动读取并回写 `~/.care/do_not_contact.json`（可通过 `--dnc-file` 或 `CARE_DNC_FILE` 覆写），确保 `hard_opt_out` 对象在未来的新项目去重与破冰中同样被代码拦截；
- 校验**承诺台账原文证据硬门槛**（标记无 `source_quote` 的未核实承诺），输出 **`today_action_queue.json`**、**`relationship_ledger.csv/.xlsx`**、**`engage_brief.md`** 以及回流上游的 **`curate_feedback_summary.md`**。

### Step 3：两层跟进指导——「开口前简报」+「精准起草或教练点评」

阅读 [`references/coach_critique_rubric.md`](./references/coach_critique_rubric.md) 与 [`references/response_playbooks.md`](./references/response_playbooks.md)：

1. **Layer 1（补齐信息 · 确定性优先）**：先为对象生成 6 格「下一步建议卡」，明确写清上次聊到哪、未完成承诺、对方近况与 `missing_info` 缺口——若有关键未决事实，先请人工拍板再定稿；
2. **Layer 2（精准起草或教练点评）**：
   - 若需要 Agent 代写草稿，按 8 类状态严格匹配话术蓝图（如 `curious_asking_info` 配合 SPIN 轻提问、`delegated_to_colleague` 24 小时内致谢并将原联系人移至 Bcc、`polite_decline` 零纠缠留桥、沉默最终轮发体面收尾）；
   - 若用户已自写草稿，切换至 **Coach Critique 点评模式**，按《The Trusted Advisor》信任公式（可信度 / 可靠性 / 亲近感 / 自我导向）+ 3 项战术检查（新价值、单请求、低回复成本）给出诊断与保留原声改写。

### Step 4：「反催促 + DNC 硬拦截 + 单请求」自动质检并导出审阅包

将起草或改写好的回复/跟进草稿写入 `workspace/engage_run/followup_drafts_raw.json`，运行质检脚本：

```bash
python3 ./scripts/lint_followup_drafts.py \
  --input workspace/engage_run/followup_drafts_raw.json \
  --ledger workspace/engage_run/relationship_ledger.json \
  --config workspace/engage_config.yaml \
  --output-dir workspace/engage_run/deliverables \
  --strict
```

脚本强制执行 **6 项护栏**：
1. **DNC 与渠道上限硬拦截**：发往 `do_not_contact` 或已达上限关闭对象的草稿直接报 `FAIL`；
2. **反催促/反愧疚黑名单**：拦截 `"just checking in"`、`"bumping this"`、`"did you see my last email"`、`"I never heard back"`、「在吗」「您看到了吗」「怎么还没回」等低质量催促；
3. **防复制粘贴重复跟进**：对比台账 `last_sent_excerpt`，沉默跟进与上次内容雷同度 ≥ `0.70` 直接报 `FAIL`；
4. **渠道字数与国内私信站外导流防封**：严防小红书/抖音私信夹带微信号或手机号触发限流；
5. **单请求 / 低回复成本检测**：若单封跟进包含 ≥ 3 个问号（一次抛太多问题拉高对方回复门槛），自动输出 `WARN` 提醒精简为 1 个核心低摩擦问题；
6. **残留占位符拦截 + 仅出人工审阅包**：清零 `[Name]`/`TBD`，导出 `followup_drafts_review.csv`（可选 `.xlsx`）与 `followup_drafts.md`，全部由人工核对后亲手发送。

### Step 5：发完回写台账、回流 `care-curate` 与本地数据擦除

每轮人工发完或收到新回复后，再跑一次 `update_relationship_ledger.py` 更新台账状态、销掉已兑现承诺；同时查看自动产出的 **`curate_feedback_summary.md`**，把高频婉拒原因（`outcome_reason`）与对方随口推荐的 **`referral_leads`** 反馈回 Stage 1 `care-curate` 的 `project_profile.yaml` 与新种子池。

若需响应某位联系人的数据删除请求或例行清理过期本地档案，运行配套擦除脚本（默认保留最小 DNC 拦截条目防误重发）：

```bash
python3 ./scripts/purge_entity.py \
  --workspace workspace/ \
  --email target@example.org \
  --dry-run
```
