---
name: care-engage
description: >
  High-trust follow-up, reply-triage, graceful-decline, and long-term
  relationship maintenance skill (Stage 4 of CARE: Curate -> Audit -> Reach ->
  Engage). Strictly draft-only and rhythm-disciplined (never auto-sends, never
  nags, and permanently honors Do-Not-Contact opt-outs). Synthesizes empirical
  follow-up spacing research, value-add bump psychology, graceful decline &
  referral pivots, and dormant-tie relationship care across email and social
  channels. Includes zero-dependency Python scripts for stateful relationship
  ledger tracking, daily action queues, and anti-nag draft linting.
---

# CARE — Engage（双向持续同行、节奏跟进与长期关系维系 · 严格仅出草稿）

`care-engage` 是 **CARE** 框架的第四阶段，负责接住 `care-reach` 发出后的全部后续互动：把传统 CRM 功利短视的「催单打扰 / 签单即止（Chase / Close）」，升级为**克制有节奏的跟进、体面婉拒留桥与长期弱连接维护（Engage）**。

本 Skill 坚持三条不可违背的底线：
1. **绝不催促骚扰（Anti-Nag Hard Cap）**：每条渠道严格锁死最大跟进次数（邮件默认首触后最多跟进 3 轮，社媒/微信默认最多 1–2 轮），到达上限自动转入「体面收尾」或「休眠归档」，绝不死缠烂打；
2. **绝不「空手敲门」（Value-Add Only）**：彻底禁用 `"Just checking in"` / `"Bumping this up"` / 「在吗」/「您看到我上次邮件了吗」等零价值催促句；每一次沉默跟进都必须附带**新视角、微价值或体面收尾选择**；
3. **永久尊重退出权（Permanent Do-Not-Contact）** + **严格仅出草稿（Draft-Only）**：任何明确表示不愿再被联系的对象立即写入 `do_not_contact` 永久锁死；所有回复与跟进均仅生成人工审阅草稿，绝不自动发送。

---

## 执行流程（5 步闭环）

### Step 1：对齐跟进节奏与关系台账配置

如果工作区尚无 `engage_config.yaml`，可参考 [`templates/engage_config.example.yaml`](./templates/engage_config.example.yaml) 快速确认 3 项参数（不填则使用默认最佳实践）：
1. **渠道跟进上限与间隔**（默认：邮件首触后 Day +4 / +10 / +18 最多 3 次；社媒私信 Day +5 最多 1–2 次；微信 Day +4 最多 1 次）；
2. **休眠/沉睡关系回访周期**（默认：合作/对话结束后 Day +2 致谢，长期弱连接每 90–180 天零索取轻问候）；
3. **本批次项目背景与可继续提供的微价值素材**（新数据、总结一页纸、公开成果或合适转介人选）。

### Step 2：录入往来状态并生成「今日行动清单」

将已发出的触达记录（可直接承接 `care-reach` 的 `reach_drafts_review.csv` 或已有关系表）与最新收到的对方回复/状态更新喂给台账脚本：

```bash
python3 ./scripts/update_relationship_ledger.py \
  --ledger workspace/engage_run/relationship_ledger.json \
  --updates workspace/engage_run/latest_updates.json \
  --output-dir workspace/engage_run \
  --as-of 2026-12-21
```

脚本会自动完成：
- 按 [`references/reply_taxonomy.md`](./references/reply_taxonomy.md) 的 **8 类关系状态**更新每个联系人记录；
- 永久锁死 `hard_opt_out`（`do_not_contact: true`），阻止一切后续提醒与起草；
- 按 [`references/cadence_and_channels.md`](./references/cadence_and_channels.md) 自动计算每位联系人的 `next_action` 与 `due_date`，过滤出今天真正需要动作的 **`today_action_queue.json`**、全量 **`relationship_ledger.csv`**（可选 `.xlsx`）和一眼扫完的 **`engage_brief.md`**。

### Step 3：按 8 类状态精准匹配应对策略

阅读 [`references/reply_taxonomy.md`](./references/reply_taxonomy.md) 与 [`references/response_playbooks.md`](./references/response_playbooks.md)，针对 `today_action_queue.json` 中的每一条动作起草回应（或单条往来聊天截图/邮件直接发来逐条诊断起草）：

| 状态类别 | 核心动作原则 |
| :--- | :--- |
| **`positive_ready`**（明确感兴趣/同意） | **最快响应**，立刻给极简落地选项（如 2 个明确时段或 1 页资料），减少来回拉扯 |
| **`curious_asking_info`**（追问细节/要资料） | 逐点坦诚答疑、绝不回避限制或画大饼，结尾只留 1 个轻量下一步 |
| **`delegated_to_colleague`**（转给助理或同事） | 立刻简短致谢原联系人（并说明将其移至抄送/不再打扰），无缝向新对接人补全极简背景 |
| **`timing_not_now`**（近期排满/档期冲突） | 诚恳表示理解，**不强推替代方案**，礼貌确认是否可在下个季度再轻轻同步一次并写入休眠提醒 |
| **`polite_decline`**（明确婉拒） | **零纠缠、零反驳**，大方致谢；若关系契合且场合得体，最多附半句极轻的「若未来有合适同行者欢迎顺手引荐，完全不勉强」，体面留桥 |
| **`silent_no_reply`**（沉默未回） | 未达上限时发送 **Value-Add Bump（新角度/微价值）**；到达最后一轮发送 **体面收尾信（Graceful Close）**；超过上限自动停手归档 |
| **`hard_opt_out`**（明确要求别联系） | 礼貌简短致歉并确认不再打扰（如仅点击退订则无需再发），**永久锁入 `do_not_contact`** |
| **`active_or_dormant_tie`**（已合作/沉睡老友） | 事后 48 小时内闭环致谢与成果回馈；长期每 90–180 天发一次**零索取式微问候（Low-Friction Ping）** |

### Step 4：「反催促 + DNC 硬拦截」自动质检并导出审阅包

将起草好的回复/跟进草稿写入 `workspace/engage_run/followup_drafts_raw.json`，运行质检脚本：

```bash
python3 ./scripts/lint_followup_drafts.py \
  --input workspace/engage_run/followup_drafts_raw.json \
  --ledger workspace/engage_run/relationship_ledger.json \
  --output-dir workspace/engage_run/deliverables \
  --strict
```

脚本强制执行 **5 项护栏**：
1. **DNC 永久拦截**：凡在台账中标记为 `do_not_contact` 或已超出渠道跟进上限的对象，直接报 `FAIL` 禁止起草；
2. **反催促/反愧疚黑名单词扫描**：拦截 `"just checking in"`、`"bumping this"`、`"did you see my last email"`、`"I never heard back"`、「在吗」「您看到我上次消息了吗」「怎么还没回」等低质量催促；
3. **防复制粘贴重复跟进检测**：对比台账中 `last_sent_excerpt`，若本次跟进文案与上次发出内容高度雷同（相似度 ≥ `0.70`），强制告警「缺少新角度或微价值」；
4. **渠道字数与占位符检查**：确保跟进简短得体、零残余 `[Name]`/`TBD` 占位符；
5. **仅出人工审阅包**：输出 `followup_drafts_review.csv`（可选 `.xlsx`）与 `followup_drafts.md`，全部由人工核对后亲手发送。

### Step 5：发完回写台账，形成持续复利的关系资产

每轮人工发完或收到新回复后，再跑一次 `update_relationship_ledger.py` 更新台账状态与下次节点，让高信任关系资产跨越单次活动或单一项目持续复利。
