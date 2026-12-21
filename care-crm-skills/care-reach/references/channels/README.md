# Multi-Channel Outreach Adapters（六大海内外渠道适配矩阵）

同一份心意，在不同渠道的字数上限、开场礼仪、预热要求与反垃圾机制截然不同。永远先看目标对象在哪个渠道活跃、公开留了什么入口，再匹配对应适配器：

| 渠道键（`channel`） | 渠道名称 | 推荐正文上限 | 是否需要预热 | 首触禁区 | 规范文档 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `email_direct` | **极简冷邮件**（科技/创业/常规商务） | 英文 ≤ 135 词 / 中文 ≤ 260 字 | 可选（有社媒可先轻互动） | 附件、日历链接、HTML 营销海报、超过 1 个外链 | [`email_direct_and_formal.md`](./email_direct_and_formal.md) |
| `email_formal` | **正式机构邀约邮件**（学者/媒体/基金会/高管办） | 英文 ≤ 260 词 / 中文 ≤ 480 字 | 可选（优先走熟人转介） | 浮夸广告腔、情绪绑架、不透明的时间/费用条件 | [`email_direct_and_formal.md`](./email_direct_and_formal.md) |
| `linkedin` | **LinkedIn（连接附言 + 私信）** | 连接附言 ≤ 280 字符；首条私信 ≤ 65 词 / 140 字 | **强烈推荐**（浏览 + 评论近期帖子） | 通过好友后秒发长篇推销文案 | [`social_overseas.md`](./social_overseas.md) |
| `x_dm` / `instagram_dm` | **X (Twitter) & Instagram 私信** | 英文 ≤ 50 词 / 中文 ≤ 110 字 | **必做**（3-2-1 评论/Story 预热） | `Dear Sir/Madam` 公文腔、任何外链或附件 | [`social_overseas.md`](./social_overseas.md) |
| `xiaohongshu_dm` / `douyin_dm` | **小红书 / 抖音 / B 站私信** | 中文 ≤ 120 字 | **必做**（赞藏 + 有内容评论预热） | 首句直接报硬广/拉群/发微信号（易触发平台限流） | [`social_domestic.md`](./social_domestic.md) |
| `wechat` | **微信好友验证 & 首次私聊** | 验证语 ≤ 30 字；首条私聊 ≤ 160 字 | 优先明确共同来源或公开商务入口 | 空白验证、500 字小作文、60 秒语音、“在吗” | [`social_domestic.md`](./social_domestic.md) |

---

## 首选渠道决策顺序（`prepare_reach_brief.py` 默认规则）

1. **有熟人共同连接** → 优先走 `warm_intro_forwardable`（可转发转介信）；
2. **对方主页/官网明确标注了商务邮箱或投稿/合作入口**（如媒体 `editorial@`、学者 `.edu/.ac.uk`、创作者简介标「合作请发邮箱 / 走蒲公英」）→ **尊重对方偏好，优先走对方指定的公开通道**；
3. **仅公开了个人社媒主页** → 走对应社媒适配器 + 3-2-1 预热清单，首触只换取一句回复后再自然过渡到邮件或微信深聊。
