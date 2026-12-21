# Adapter: Overseas Open Web（海外公开网寻源适配器 — Phase 1）

本适配器适用于欧美、英联邦、亚太英语区及其他面向全球开放互联网公开展示的海外机构、媒体、学术组织、非营利机构与个人专业人士。

---

## 1. 权威一手公开检索渠道

| 对象类别 | 推荐优先一手入口 | 关键核验点 |
| :--- | :--- | :--- |
| **企业与商业机构** | 机构官网（`About` / `Leadership` / `Press` / `Partners`）、英国 Companies House、美国 SEC EDGAR、欧盟/各国公开商事目录 | 法人主体名称、注册状态（Active vs Dissolved）、官方域名、官方媒体/合作邮箱 |
| **非营利机构与基金会** | 官网、`Charity Commission` (UK)、`IRS Tax Exempt Organization Search` / ProPublica Nonprofit Explorer (US)、EU Transparency Register | 注册编号、存续状态、理事会/管理层名单、公开联系渠道 |
| **高校、研究院与学者** | 大学官方院系教职目录（`.ac.uk` / `.edu`）、ORCID、Google Scholar、机构公开简历页 | 当前在职院系、最新职位（区分 Emeritus / Visiting / Former）、学术主页与公开院系邮箱 |
| **媒体、编辑与独立创作者** | 媒体 `Masthead` / `Editorial` / `Contact` 页、记者个人官网、Substack / 播客官网、Muck Rack 公开索引（须回跳原媒体核验） | 近 6–12 个月发文/更新记录、负责条线（Beat）、公开投稿/新闻垂询邮箱 |
| **艺术、文化与公共活动机构** | 美术馆/剧院/节展官网的 `Team` / `Curators` / `Press Office` 页、官方活动日历与年度报告 | 当季或近一年策展/项目负责人、公开合作窗口 |

---

## 2. 检索查询构造技巧（减少噪音与过时信息）

- **限定官网内检索定位联系人**：
  - `site:example.org ("team" OR "leadership" OR "editorial" OR "press" OR "contact")`
- **利用会议/评委页发现同类人脉**：
  - `"<Seed Organization>" ("partners" OR "speakers" OR "advisory board" OR "fellows") 2025 OR 2026`
- **核验最新任职状态（排除已离任旧闻）**：
  - `"<Person Name>" "<Organization>" (2025 OR 2026)` 并直连机构官网团队页核对当前是否仍在列。

---

## 3. 常见数据陷阱与规避

1. **第三方聚合爬虫站（如 RocketReach、ZoomInfo 摘要页）**：常包含过期职位或算法猜测邮箱——**只能作为线索，绝对不能直接当一手来源入表**，必须回到本人或机构官网核验。
2. **同名机构与跨国分支**：很多全球机构在不同国家设有独立实体（如 UK 分部 vs US 总部），务必在 `country_or_region`、`city` 与 `official_url` 中明确落地到本次目标区域分支。
3. **非公开个人信息边界**：在 GDPR / 国际隐私规范下，仅记录对方主动面向公众公开的工作联系渠道，不收集私人联系信息。
