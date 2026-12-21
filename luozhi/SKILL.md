---
name: luozhi
description: >-
  「落纸（luozhi，原 red-editorial-pdf）」暖羊皮纸刊物风 A4 PDF 写作与排版 Skill，完整支持「多页正式刊物 PDF」与
  「一页纸总结（严格单页 A4 PDF + 200 DPI 高清 PNG 双件套）」双模式。最常用触发暗号：
  1) 说出「按规格输出」（或「刊物风 PDF」）触发多页正式 PDF 文档输出；
  2) 说出任意包含「一页纸」的短语或句子（如「一页纸」「一页纸总结」「整理成一页纸」等）触发一页纸文档输出。
  核心硬约束：暖羊皮纸 #f5f4ed + 暖象牙卡片 #faf9f5 + 朱红 #A63429 & 赤橙 #D4652F 纯实色配色（禁 rgba）、
  全篇含表格与图表文字严格 ≥ 12pt（小四号）、所有各类括号前后均留半角空格、四边留白对称防上挤下空、
  忠实保留原意与平实中文、逐页看图质检确认。
---

# 落纸（`luozhi`）— 一页纸总结与刊物风 A4 PDF（原 `red-editorial-pdf`）

本 Skill（**落纸 / `luozhi`**，原名 `red-editorial-pdf`）提供一套开箱即用的 **暖羊皮纸大字刊物风 A4 PDF 写作、渲染与自动质检工作流**，兼顾**正式汇报的端庄刊物质感**与**手机/电脑端轻松大字阅读体验**。

---

## 一、双模式路由与适用场景

| 模式 | 最常用触发暗号 / 使用场景 | 渲染参数 | 默认交付物 |
| :--- | :--- | :--- | :--- |
| **多页刊物模式（Report）** | **1. `按规格输出`**（最常用；亦可说 `刊物风 PDF` / `多页刊物输出`）/ 正式行动方案 / 完整会议纪要 / 多章节汇报材料 | `--mode report --strict-font` | **多页 A4 PDF**（封面 + 大字无页码目录合为首页，正文自动编号章与目录逐字一致） |
| **一页纸模式（One-Pager）** | **2. 任意包含「一页纸」的短语或句子**（如 `一页纸` / `一页纸总结` / `一页纸输出` / `整理成一页纸`）/ 会议速览 / 方案评审摘要 / 阶段复盘 | `--mode onepager --export-png --strict-font --strict-onepage` | **严格 1 页 A4 PDF + 200 DPI 高清 PNG 双件套**（无封面目录、默认无页脚、四边留白对称） |

- **典型适用**：会议纪要与共识总结、项目方案评审一页纸、季度复盘与行动计划、产品/业务汇报材料、团队协作指引。
- **不适用**：微信公众号富文本排版、复杂长代码文档或需要网页交互筛选的动态看板。

---

## 二、十二条排版与内容硬规范

| # | 维度 | 固定规格 | 关键避坑与校验要点 |
| :--- | :--- | :--- | :--- |
| **1** | **纸张与页底** | A4 竖版；`@page { background: #f5f4ed; }`；一页纸默认四边距 `12mm 13mm 12mm 13mm`，多页版首页 `15mm`、正文页 `15mm 14mm 16mm 14mm` | 暖羊皮纸底色写在 `@page` 上彻底消除四周白边；一页纸默认隐藏页眉页脚，多页版首页隐藏页眉页脚 |
| **2** | **朱红赤橙色彩语义（同级同色）** | 纸底 `#f5f4ed` · 卡片 `#faf9f5` · 浅橙表头 `#FDF1EA` · 边线 `#eadfd4` · 主文 `#141413` · 次文 `#3d3d3a` · 辅助 `#504e49` / `#6b6a64` · **主色朱红 `#A63429`** · **辅色赤橙 `#D4652F`** | 全部标签与底纹**一律使用实色 Hex**（`#FDF1EA` / `#F9E2D4` / `#F2CDB8` / `#D4652F` / `#A63429`），**严禁 `rgba()`**（防 WeasyPrint 渲染双层框伪影）。**结构分工**：① **朱红 `#A63429`** 专管焦点与核心结论（主标题左竖条、顶部核心结论框左条、关键指标大数字、底部收尾行动卡）；② **赤橙 `#D4652F`** 专管并列框架与结构卡片（指标卡顶条、并列卡片顶条、小节左竖条、FAQ 与备注框左条），**同级并列矩形必须全员同色，严禁无优先级差异却红橙交替**；③ 仅显式标注 `P0`/`P1`/`P2` 时按三阶分色（`P0` 朱红底白字、`P1` 赤橙底白字、`P2` 浅橙底朱红字） |
| **3** | **字体栈与 12pt 字号底线** | 优先加载本地 `assets/fonts/` 中的开源字体（推荐运行 `scripts/setup_fonts.py` 获取 **霞鹜文楷 LXGW WenKai** + **JetBrains Mono**，均为 SIL OFL 1.1），自动回退至系统已安装的 `Source Han Serif SC` / `Noto Serif CJK SC` / `Songti SC` / `STSong`；全篇禁用中文斜体 | **绝对硬红线：全篇任何可见文字（正文、表格、卡片、备注、徽章、页脚、SVG 信息图内文字）物理字号一律 ≥ `12.00pt`（小四号）** |
| **4** | **一页纸结构（无封面无页脚）** | 顶部朱红左竖条标题区 + 可选一句话核心结论卡（`> ` 引用块自动渲染）+ 可选 3–4 列核心指标卡（`.metric-grid`）+ 2×2 要点卡或 `<colgroup>` 行动表 + 底部朱红收尾行动卡（`.takeaway`） | 严格控制内容密度落入 **1 页 A4**；默认不加底部页脚，严禁写模板自述文案；必须确认末句完整落入第 1 页无静默截断 |
| **5** | **多页首页（封面 + 目录合一）** | 左侧 `4pt solid #A63429` 竖条 + 主副标题（`30pt` / `15pt`）+ 中部大字**无页码**目录卡（`目　录` `18.5pt`、一级章 `16pt`、二级节 `14pt`）+ 底部三列信息栏（`12.8pt`） | 不在封面堆放冗长摘要框；目录右侧不放页码；三段通过 `min-height: 264mm` 纵向 flex 均分留白 |
| **6** | **多页页眉、页脚与章节标题** | 第 2 页至末页**无右上角页眉**；页脚居中为 `第 N 页  ·  文档简称`（`12pt`） | 严禁在章标题上方自造小眉标；正文章标题（`一、…` / `二、…`）与首页目录逐字一致 |
| **7** | **2×2 等高卡片与指标卡** | 使用 `.consensus-grid` + 4 个 `.consensus-card` 展示核心共识/核心要点；使用 `.metric-grid` + `.metric-card` 展示关键数据 | **默认自适应严格等高**（`grid-auto-rows: 1fr`），避免固定死高留下大块空洞；同组卡片字数尽量均衡 |
| **8** | **表格与列宽控制** | 表头暖沙浅橙底 + 隔行斑马纹；`<strong>P0</strong>`/`P1`/`P2` 自动转为三阶实色徽章 | **每张表必须手写 `<colgroup>` 精确分配列宽**，确保短列（级别、负责人、时间、状态）单行整齐、彻底消除 1–2 字孤行 |
| **9** | **真点比例内联 SVG 信息图** | 流程图 / 架构图 / 路线图手绘内联 `<svg>`，禁止裸留 Mermaid 代码块；暖羊皮纸底 + 浅点阵 + 顶部朱红标题 + 手绘折线箭头（禁 `<marker orient="auto">`） | **真点比例铁律**：A4 扣 14mm 左右边距 = `182mm = 516pt`，统一使用 `viewBox="0 0 516 H" width="516" height="H"` 使 1 SVG 单位 = 1 印刷 pt；所有 `<text>` 显式指定字体栈且 `font-size >= 12` |
| **10** | **「上松下平」四边留白均衡（最高视觉铁律）** | **严禁上面挤成一团、下面空出一大块！** ① 一页纸：实测 `top_margin` 与 `bottom_gap` 尽量对称（目标 `|bottom_gap - top_margin| ≤ 8pt`）；② 多页版：非末页正文填充度目标 **88%–97%**（底余白 `≤ 50pt`） | 优先通过放宽页顶边距、标题与模块间距、行高把底端多余空白向上释放；单页局部微调时用 `extra_css` 限定章节选择器（如 `#chapter-01`），严禁出现 1–3 字孤行 |
| **11** | **忠实原意、平实中文与括号前后空格（铁律）** | 将对话中用户已确认的分析、判断或行动项转为 PDF 时，**优先沿用用户原话与具体实例，不为了凑模板擅自改写或夹带无关内容**；**所有各类括号（`（）` `()` `【】` `[]` `「」` `『』` `《》` `{}` 等）外侧前后均须留 1 个半角空格**（如 `中文 （说明） 正文`、`开源 Skill 《名称》 总结`、`喊 「一页纸」 触发`；行首/单元格首不加前导空格，行尾或紧跟 `，。、；：？！` 等句末标点时不加悬空空格；代码与 URL 内部不动） | 使用平实自然的大白话中文，避免空洞套话与生硬 AI 腔（如堆砌“抓手”“赋能”“闭环”“颗粒度”“组合拳”“底层逻辑”等），去除彩色 Emoji（脚本自动将 `⚠️`/`⭐`/`✅`/`❌` 转为刊物标签或实色符号，并自动对可见正文与 SVG 文本节点做全类型括号前后空格归一化） |
| **12** | **交付前六项硬质检** | 1) `leftover ** = 0`；2) PyMuPDF 全篇最小字号 `≥ 12.00pt`；3) 中文字体正常嵌入；4) 四边留白均衡无「上挤下空」告警；5) 一页纸确认严格 1 页且末句无截断（`--strict-onepage --expect-tail`）；6) **逐页导出 PNG 并用看图工具肉眼审阅每一页** | **未经看图确认 = 未完成**；看图先查上下留白是否对称、卡片与末行有无截断、标题/表格有无 1–3 字孤行、SVG 文字是否溢出边框 |

---

## 三、标准调用方式

渲染脚本位于本 Skill 目录下的 `scripts/render_red_editorial_pdf.py`（已内嵌 PEP 723 依赖声明，macOS 自动探测 Homebrew 动态库路径）。

### 3.1 首次可选：拉取免费商用开源字体（SIL OFL 1.1）

```bash
python3 scripts/setup_fonts.py
```

该脚本会将 **LXGW WenKai（霞鹜文楷 Regular/Medium）** 与 **JetBrains Mono** 下载至本地 `assets/fonts/`，渲染器会自动优先加载；若未运行，也会无缝回退到系统已安装的中文字体。

### 3.2 一页纸总结模式（严格单页 PDF + 200 DPI PNG）

```bash
uv run scripts/render_red_editorial_pdf.py \
  --mode onepager \
  --input /path/to/summary.md \
  --config /path/to/meta.json \
  --output /path/to/output.pdf \
  --export-png --png-dpi 200 \
  --strict-font --strict-onepage \
  --expect-tail "末尾关键短语"
```

### 3.3 多页正式刊物模式（封面目录 + 分章正文）

```bash
uv run scripts/render_red_editorial_pdf.py \
  --mode report \
  --input /path/to/report.md \
  --config /path/to/meta.json \
  --svg-dir /path/to/svg \
  --output /path/to/output.pdf \
  --preview-dir /path/to/preview \
  --strict-font
```

### 3.4 常用配置项（`meta.json`）

- `mode`：`"onepager"` 或 `"report"`（命令行 `--mode` 优先）
- `title` / `subtitle` / `running_title` / `cover_title_html`
- `author` / `date` / `description` / `keywords`（均可选，默认不硬编码任何个人署名）
- `meta_items`（仅一页纸模式）：标题下方元信息短条数组，如 `["周期：2026 Q3", "范围：研发与产品团队", "版本：V1.0"]`
- `summary_label`（仅一页纸模式）：顶部核心结论框小标题，如 `"一句话核心结论"`
- `cover_meta`（仅多页模式）：首页底部三列信息栏数组
- `flow_chapters` / `page_start_h2`（仅多页模式）：控制章节紧接排布或指定小节另起新页
- `consensus_card_height`：2×2 卡片高度策略，默认 `"auto"`（按最高卡等高自适应）
- `page_margin` / `extra_css`：局部微调留白与间距（微调多页某章时限定到 `#chapter-0N`）

---

## 四、Markdown 扩展组件速查

完整范例见 `references/onepager_example.md` 与 `references/report_example.md`。

1. **顶部核心结论卡（一页纸模式）**：紧跟 `# 标题` 后的普通 `> ` 引用块会自动渲染为朱红左竖条核心结论框。
2. **核心指标卡组（`.metric-grid`）**：
   ```html
   <div class="metric-grid cols-3">
     <div class="metric-card">
       <div class="metric-label">指标名称</div>
       <div class="metric-value">42%</div>
       <div class="metric-note">较上季提升 11 个百分点</div>
     </div>
   </div>
   ```
3. **2×2 等高卡片（`.consensus-grid`）**：
   ```html
   <div class="consensus-grid">
     <div class="consensus-card">
       <div class="card-title"><span class="card-num">01</span>要点标题</div>
       <div class="card-body">平实清晰的说明内容……</div>
     </div>
   </div>
   ```
4. **表格与备注框**：配合 `<colgroup>` 与 `<strong>P0</strong>`/`P1`/`P2` 徽章，表后可接 `<div class="table-note"><strong>备注：</strong>……</div>`。
5. **提示框 / FAQ / 收尾行动卡**：支持 GitHub `> [!IMPORTANT]` / `[!TIP]` / `[!NOTE]` / `[!WARNING]`、`.faq-card`、`.takeaway`。
6. **内联 SVG 信息图**：写 ```` ```mermaid ```` 自动按序替换为 `--svg-dir/figure_N.svg`，或写 ```` ```svg:custom.svg ```` 指定文件名。
7. **手动换页（多页模式）**：独立一行写 `<!-- pagebreak -->`。

---

## 五、标准执行流程

1. **判断模式与梳理结构**：用户要「一页纸」走 `--mode onepager`（顶部结论 + 指标/卡片/行动表 + 行动收尾，控制在单页内）；要长文档汇报走 `--mode report`（2–4 章，封面目录合一）。
2. **润色检查**：通读源稿，保持平实中文与原意完整，检查日期、数字和术语一致。
3. **渲染与自动质检**：运行 `render_red_editorial_pdf.py`，检查控制台输出的页数、上下留白差值、最小字号与嵌入字体。
4. **看图微调（必做）**：打开生成的 PNG 逐页肉眼复核：
   - 一页纸：`top` 与 `bottom` 留白是否对称（差值尽量 `≤ 8pt`），有无溢出第 2 页或末行截断；
   - 多页版：首页目录是否居中匀称，正文非末页有无底端大片空白；
   - 全篇有无 1–3 字孤行或卡片/SVG 溢出。若有失衡，调整 `page_margin` / `extra_css` 或精简措辞后重出复验。
5. **交付**：输出 PDF（一页纸模式同时交付 200 DPI PNG），汇报页数、字号审计与关键结论。
