# Verdict Standards & Anti-False-Positive Calibration（判定标准与防误杀校准）

本文件定义 `care-audit` 的三级结论口径及四条强制防误杀铁律，确保不同引擎档位下输出一致、稳健、经得起复查的结论。

---

## 一、三级结论定义（3-Tier Verdicts）

| 判定等级 | 含义 | 触发条件 | 后续动作 |
| :--- | :--- | :--- | :--- |
| **`Pass`（通过）** | 无实质风险阻断 | 核心维度与已选风险包均未发现可信负面；或仅有已被核实为重名/常规噪音的虚警；包含低曝光正常人士 | 直接进入下一阶段（如外联/合作） |
| **`Needs Review`（需复核）** | 存在待人工权衡的灰区、未决争议或证据不足项 | 1. 存在有一定公信力的公开争议但尚未定性/仍在调查中；<br>2. 历史上存在较小合规瑕疵或已整改记录；<br>3. 关联机构命中高风险需人工确认个人切割程度；<br>4. 检索到负面线索但**尚缺一手原页链接**（标 `unverified`） | 进入 `audit_needs_review.csv` 与极简 A/B 复核卡，由人工 1–2 分钟拍板 |
| **`High Risk`（高风险）** | 存在经一手证据坐实的重大阻断性风险 | 命中活跃国际制裁/监管禁入、失信被执行人/重大行政处罚、重大欺诈/刑事定罪、经官方或权威主流媒体坐实的严重违规/丑闻，或直接触及用户 `audit_config.yaml` 中声明的硬红线，**且至少具备 1 条可核验的一手公开 URL 或 1 张完整的结构化采集证据卡** | 默认建议暂停或排除；向人工呈现完整一手证据链供终审确认 |

---

## 二、四条防误杀与证据硬红线

### 1. 一手依据硬门槛（Primary Evidence Hard Gate）
- **任何 `High Risk` 判定必须满足以下两类一手依据之一**：
  1. **一手公开 URL（`evidence_urls`）**：至少 1 条可直接核验的 `http(s)://` 链接（官方注册库、制裁公告、法院/监管文件、主体自身公开发言原页、或权威主流媒体原文）；
  2. **结构化采集证据卡（`evidence_refs` — 专用于国内封闭/登录态平台）**：对于微信视频号、App 内笔记、企查查/天眼查页面等无法直接免登录打开的来源，必须具备经 `ingest_evidence_cards.py` 校验通过的完整证据卡（含 `platform`、`account_or_entity_name`、`captured_at`、`excerpt` 原文摘录，以及 `screenshot_ref` 截图留底或 `source_url`）。
- 仅凭模型内部记忆、匿名论坛/社媒单篇吐槽、SEO 垃圾站或残缺无留底的传闻，**绝对禁止**给出 `High Risk`；最高定为 `Needs Review` 并标注 `unverified`。
- `merge_audit_verdicts.py` 会在代码层面强制执行此规则：若某 `High Risk` 条目既无合法 `http(s)://` 链接，又无经校验的完整结构化证据卡，脚本会自动将其降级为 `Needs Review (Group B)` 并写入 `qa_downgrade_reason: "missing_primary_evidence_for_high_risk"`。

> 国内场景特有的工商涉诉分层、中文重名双锚点锁定与社媒单篇吐槽防误杀细则，详见 [`adapters/domestic_platforms.md`](./adapters/domestic_platforms.md)。

### 2. 低曝光普通人公平原则（Low-Footprint Fairness Rule）
- 许多海外实务从业者、中小独立机构、高校青年学者或运营人员在公开网络上原本就报道甚少。
- 只要能够通过官网团队页、公开注册记录、学术页或职业简介合理确认其真实存在，且**未查到任何可信负面记录**，就必须判定为 **`Pass`**，并在 `low_footprint` 字段标注 `true` 与简短说明（例如「公开曝光较少，未见负面记录」）。
- **严禁**仅因「搜索结果少」「没有维基百科词条」就把正常个体判为 `Needs Review` 或 `High Risk`。

### 3. 重名双锚点排除规则（Namesake Disambiguation Rule）
- 海外姓名（如 `John Smith`、`David Chen`、`Sarah Patel`）重名率极高。
- 当检索到一条负面新闻、法院记录或监管处罚时，必须至少核对 **2 个独立身份锚点**（例如：所在机构 + 城市、行业领域 + 年龄/履历时间线、官网肖像/公开社媒账号）与待审对象一致，才能归因到本人。
- 若仅姓名相同、其余锚点冲突或无法证实为同一人，应直接剔除该负面线索，并在备注中写明「已排除同名异人干扰」。

### 4. 网站通用组件防误报规则（Website Dropdown / Boilerplate Guard）
- 跨国企业、电商、会议注册页、SaaS 网站常见的**国家/地区下拉选择器（Country Dropdown）、币种切换器、通用 ISO 国家列表或自动生成的多语言页脚**，属于标准技术组件，**绝不构成**实质性的政治立场或跨境合规风险。
- 只有主体自身主动发布的实质性官方声明、正式合作公告、公开资助关系或监管记录，才计入合规评估依据。

---

## 三、先机构、后个人传导规则（Org-First Propagation）

当个人记录通过 `linked_org_audit_id` 关联到某机构时：
- **机构为 `High Risk`**：即使个人本身未见独立负面，合并脚本默认自动把该个人从 `Pass` 提升为 `Needs Review`（Group B），并在风险旗标中添加 `linked_org_high_risk`，提醒人工判断是否按机构连带排除或视个人角色另行豁免；
- **机构为 `Needs Review`**：在个人备注中自动追加机构提示信息（默认不强制改判个人为 `Needs Review`，除非个人系该机构的法定代表人、创始人或直接涉事高管）。
