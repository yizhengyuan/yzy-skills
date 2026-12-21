# Adapter: Overseas Open Web Registries & Press（海外权威公开核查入口 — Phase 1）

执行海外背景核查时，优先查询以下**一手权威公开源**，将第三方聚合百科或社交传闻仅作辅助线索。

---

## 1. 制裁与监管黑名单（必查）

| 覆盖区域 | 权威公开入口 | 核查内容 |
| :--- | :--- | :--- |
| **美国** | OFAC Sanctions List Search (`sanctionssearch.ofac.treas.gov`)、BIS Entity List | SDN 制裁、出口管制实体清单 |
| **英国** | UK Sanctions List (FCDO / `gov.uk/government/publications/the-uk-sanctions-list`) | 英国金融与贸易制裁名单 |
| **欧盟** | EU Financial Sanctions Database / Official Journal | 欧盟冻结资产与限制实体 |
| **联合国** | UN Security Council Consolidated List | 联合国安理会综合制裁名单 |
| **跨国综合检索** | OpenSanctions (`opensanctions.org`) | 聚合多国官方制裁与 PEP 索引（命中后务必回跳原始政府公告链接验真） |

---

## 2. 企业、非营利机构与法人存续核验

| 覆盖区域 | 权威公开入口 | 核查内容 |
| :--- | :--- | :--- |
| **英国企业** | Companies House (`find-and-update.company-information.service.gov.uk`) | 存续状态、董事与实控人（PSC）、逾期申报、破产清算、董事禁入记录 |
| **英国慈善机构** | Charity Commission (`register-of-charities.charitycommission.gov.uk`) | 慈善编号、财务报送是否逾期、监管调查与法定警告 |
| **美国上市公司** | SEC EDGAR (`sec.gov/edgar`) & SEC Litigation Releases | 年报、重大诉讼披露、证监会执法行动 |
| **美国非营利机构** | IRS Tax Exempt Organization Search / ProPublica Nonprofit Explorer | 501(c)(3) 免税资格有效性、Form 990 公开财务摘要 |
| **欧盟 / 全球** | 各国商事登记官网（如德国 Handelsregister、法国 Pappers/INPI、欧盟 Transparency Register）、OpenCorporates（仅作索引，需回跳官网） | 法人主体真实性、注册地址与状态 |

---

## 3. 司法、学术诚信与主流媒体核查

- **司法裁判与监管执法**：
  - 美国：CourtListener / DOJ Press Releases / FTC Cases & Proceedings
  - 英国：BAILII / The National Archives Find Case Law / FCA & ASA Rulings
- **学术诚信（启用 `pack_academic_integrity` 时）**：
  - ORCID、Crossref、Retraction Watch Database、PubPeer、所属大学官网公开调查声明
- **主流媒体与行业权威媒体**：
  - 优先引用 Reuters、AP、BBC、Financial Times、The Guardian、The New York Times、Bloomberg、Nature/Science News 及各垂直领域公认权威媒体的**原文直链**。

---

## 4. 检索关键词模板（中立客观，避免诱导确认偏误）

为减少检索噪音，建议围绕「实体规范名 + 身份锚点」执行两轮互补查询：

1. **主体身份确认查询**：
   - `"<Entity Name>" ("<Organization or City>") official site OR registry OR profile`
2. **风险与合规排查查询**：
   - `"<Entity Name>" ("<Anchor>") (sanction OR lawsuit OR fraud OR investigation OR regulatory OR fine OR controversy OR retraction OR banned)`
3. **如启用特定风险包，追加对应中性关键词**：
   - `pack_nonprofit_governance`: `"<Org Name>" ("charity commission" OR "revoked" OR "audit" OR "inquiry" OR "trustee")`
   - `pack_academic_integrity`: `"<Person Name>" ("retracted" OR "retraction" OR "misconduct" OR "plagiarism")`
   - `pack_brand_safety`: `"<Entity Name>" ("FTC" OR "ASA" OR "scam" OR "deceptive" OR "boycott")`
