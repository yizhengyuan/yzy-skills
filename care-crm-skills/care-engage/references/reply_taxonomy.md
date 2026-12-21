# 8-State Reply & Relationship Taxonomy & Blind Classification Protocol（八类关系状态与盲态判读协议）

> **阶段定义第一性原则**：所有状态均严格按**「对方做了什么（Recipient Behavior）」**定义，绝不按「我方发了什么（Sender Activity）」定义。「已发第 2 封跟进」不等于关系推进，仍属于 `silent_no_reply`。

---

## 一、8 类标准关系状态矩阵

收到任何回复、互动或达到跟进时间窗口时，先将对象归入以下 **8 个标准状态**之一，再严格按对应动作执行。

| 状态键（`status`） | 中文含义 | 对方典型行为信号（只看对方原文） | 推荐响应时效 | 下一步动作（`next_action`） | 是否允许再跟进 |
| :--- | :--- | :--- | :---: | :--- | :---: |
| `positive_ready` | **明确有意向 / 答应** | 「有兴趣，发我资料看看」「下周二可以聊聊」「愿意参加」 | **≤ 12 小时** | `send_concrete_next_step`：立刻发约定好的 1 页资料或 2 个明确可选时段，极简收口 | 是（进入推进） |
| `curious_asking_info` | **追问细节 / 有条件兴趣** | 问时间成本、非商业边界、受众群体、议程，或说「如果满足 XX 条件可以考虑」 | **≤ 24 小时** | `answer_precisely_and_nudge`：逐点诚实简答，配合 **SPIN 轻提问**探明其真实顾虑，结尾只留 1 个低摩擦确认 | 是（答疑后按节奏） |
| `delegated_to_colleague` | **转交他人对接** | 「我抄送了同事 XX，由他跟您对接」「请联系我办公室 YY」 | **≤ 12 小时** | `thank_and_handoff_new_contact`：2 句致谢原联系人并将其移至 Bcc，向新对接人补全 3 句简明背景 | 对新对接人继续 |
| `timing_not_now` | **时机不合 / 排期满** | 「这季度太忙」「10 月正好出差，以后有机会再合作」 | **≤ 24 小时** | `gentle_recheck_new_cycle`（到期时）/ 先真诚理解、不硬推替代方案，征询下季度再同步并写入 `dormant_ping_date`（默认 +90 天） | 暂停当期，90 天后轻联 |
| `polite_decline` | **明确或高语境婉拒** | 「与我们当前方向不符」「暂不参与」；或高语境客套婉拒（如无具体下一步的 `"Looks lovely, all the best!"`） | **≤ 24 小时** | `graceful_decline_and_bridge`：零纠缠大方致谢；若态度友善可附半句零压力转介留桥；**记录 `outcome_reason` 回流上游** | **停止当期推销**（仅留桥） |
| `silent_no_reply` | **沉默未回复** | 发出后到达渠道等待天数仍无任何实质回应（含微信/社媒已读不回） | 到达 `due_date` 时 | 未达上限 → `send_value_add_bump`；到达最后 1 轮 → `send_graceful_close`；已发收尾仍无回 → 自动归档 `closed_no_reply` | 严格受渠道上限约束 |
| `hard_opt_out` | **明确拒绝再联系** | 「请勿再发邮件」「Unsubscribe」「不感兴趣请删除」 | 无需回复或 1 句简短确认 | `permanent_do_not_contact`：立刻标记 `do_not_contact: true`，**永久拦截一切后续跟进与跨项目外联** | **永久禁止** |
| `active_or_dormant_tie` | **已合作 / 长期关系** | 已完成访谈、出席、合作或过去建立过良好连接的老朋友 | 事后 48 小时致谢；日常 90–180 天 | `send_zero_ask_ping`：先送成果回馈与感谢，长期用零索取微问候保鲜 | 仅零索取轻互动 |

---

## 二、判读与起草分离协议（Blind Signal Classification Protocol）

延续 Stage 2 `care-audit` 的「**采审分离**」原则：如果让同一个推理轮次一边想着「我希望对方答应」，一边去读对方的模糊回复，极易产生**确认偏误（Confirmation Bias）**——把客气的拒绝误判成「有兴趣」，导致后续继续骚扰对方。

遇到高语境、礼貌客套或拿不准的回复时，强制拆分为两步：

### Step A：盲态信号判读（Blind Signal Extraction — 严禁掺入我方愿望）
仅输入「对方的原始回复正文 + 必要的上文摘要」，**不告诉模型我们多想促成合作**，要求输出以下客观结构：
1. `status`：归入 8 类状态之一；若对方只有礼貌夸奖却无任何时间/资料/行动承接（如 `"Sounds wonderful, wishing you great success!"`），宁可判为 `polite_decline` 或 `timing_not_now`，**严禁乐观错判为 `positive_ready`**；
2. `evidence_quote`：逐字摘录支撑该判定的对方原话；
3. `commitments_detected`：提取明确的「我方承诺」或「对方承诺」（**铁律：无明确原话 `source_quote` 支撑的礼貌客套，一律不得记为对方已承诺**）；
4. `missing_info`：回复对方前还缺什么客观信息（例如对方问了预算、日期、议程或某项事实，而我方手头还没确认）；
5. `outcome_reason`（若为婉拒/时机不合/沉默归档）：归因标签，用于回流给 `care-curate`。

### Step B：策略起草（Drafting / Coaching）
在 Step A 锁定客观状态与缺失信息后，再结合我方目标、[`response_playbooks.md`](./response_playbooks.md) 与 [`coach_critique_rubric.md`](./coach_critique_rubric.md) 生成「开口前信息补齐简报 + 回复草稿（或教练点评）」。

---

## 三、标准归因标签（`outcome_reason`，用于回流 `care-curate`）

当联系人进入 `polite_decline`、`timing_not_now` 或 `closed_no_reply` 时，建议顺手标注以下标准归因之一（均为可选字段），脚本会自动汇总并回流给 Stage 1 优化下一轮寻源画像：

| 标签值（`outcome_reason`） | 含义 | 给上游 `care-curate` 的校准信号 |
| :--- | :--- | :--- |
| `topic_mismatch` | 议题/方向不匹配 | 收紧画像关键词或补充负向排除词 |
| `timing_conflict` | 档期/预算周期冲突 | 保留画像，但调整同类对象的提前触达窗口 |
| `wrong_contact_or_role` | 找错了对接层级或角色 | 修正寻源锚定岗位（如从 CEO 改找内容总监/编辑） |
| `channel_unresponsive` | 渠道触达效率低（如冷邮件全沉、社媒更活跃） | 调整该细分人群的默认入口渠道 |
| `capacity_or_policy` | 对方机构政策/排期饱和限制 | 标记此类机构为低优先或需内部转介 |
| `other` | 其他原因（在 `notes` 中简述） | 人工复盘 |

---

## 四、特殊情况判断提示

1. **自动回复（Out of Office / OOO）**：不算沉默！在台账中记录对方返岗日期 `ooo_return_date`，推迟到**返岗后第 2 个工作日**再发出一次简短复联，且**不计入**沉默跟进次数。
2. **「已读不回」（微信 / 社媒）**：绝不质问「怎么已读不回」；将其等同于普通 `silent_no_reply`，严格遵守社媒/微信最多 1 次轻跟进的底线，仍无回即优雅停手。
3. **情绪化或误解回复**：优先降温与澄清事实，绝不在邮件或社媒里争辩输赢；若对方表达反感，立即按 `hard_opt_out` 处理并致歉收尾。
