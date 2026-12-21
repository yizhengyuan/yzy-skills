# 落纸 · `luozhi`（一页纸总结 & 刊物风 A4 PDF）

> 官网介绍页：https://www.yizhengyuan.space/luozhi （本 Skill 原名 `red-editorial-pdf`，已正式更名为 **落纸 · `luozhi`**）

一套专为 AI Agent 打造的 **「一页纸总结」与「多页正式刊物报告」A4 PDF 排版与自动质检 Skill**。

它不是简单的 Markdown 转 PDF 工具，而是一套完整的工作流规范 + 渲染质检引擎：能把你刚聊完的会议、复盘、方案或长文档，直接排版成**端庄耐看、手机和电脑都好读的大字刊物风 PDF**，并在一页纸模式下自动同步输出 **200 DPI 高清 PNG**，方便直接发微信群、飞书群或邮件。

---

## 效果预览（一页纸总结 · `--mode onepager` · 200 DPI PNG）

<p align="center">
  <img src="./docs/images/preview_onepager.png" alt="一页纸总结效果预览" width="620" />
</p>

---

## 平时可以对它使用什么「暗号」？

安装完成后，平时在对话里不需要写复杂提示词，直接喊下面这些**暗号**即可触发对应模式：

| 暗号（直接说就行） | 触发模式 | 产出与排版风格 | 什么时候用 |
| :--- | :--- | :--- | :--- |
| **1. `按规格输出`**<br>（最常用；亦可说 `刊物风 PDF` / `多页刊物输出`） | **多页刊物模式**<br>（`--mode report`） | **正式多页 A4 PDF**。<br>第 1 页为「封面 + 无页码大字目录」合一；第 2 页起自动按「一、二、三、」编号与目录逐字对齐，支持 2×2 等高卡、优先级表格、卡片式 FAQ、内联矢量流程图。 | 正式汇报材料、完整会议纪要、多章节行动方案、需要打印或归档的长文档。 |
| **2. 包含「一页纸」的短语或句子**<br>（如 `一页纸` / `一页纸总结` / `整理成一页纸`） | **一页纸模式**<br>（`--mode onepager`） | **严格 1 页 A4 PDF + 200 DPI 高清 PNG 双件套**。<br>无封面、无页脚；直接呈现「标题 + 一句话核心结论 + 指标卡 + 2×2 要点卡 / 行动表 + 底部收尾节奏」。 | 刚聊完一个方案/会议，想浓缩成一张图发群里同步，或发给同事快速抓重点。 |

> **小提示**：如果你的客户端支持显式点名 Skill（如 Codex / Claude Code），也可以在暗号前加上 `$luozhi`，触发更稳。

### 常用对话示范（直接抄去用）

- **聊完直接出图**：
  > `把我们刚才讨论的结论整理成一页纸`
- **丢一段文字或文档让它浓缩**：
  > `把这份会议纪要一页纸输出，重点突出结论和下周行动项`
- **保留你的原话不乱改写**：
  > `直接沿用我上面确认的这几段原话做一页纸，不要重新发挥，也不要加无关内容`
- **出完后局部微调**：
  > `这一版底部略空，把上半区间距放舒展一点重出，并确认四边留白对称`
- **生成多页正式方案**：
  > `把这份项目方案按规格输出成多页刊物风 PDF，把三阶段协作流程画成矢量图`

---

## 它为什么比普通导出更好看、更省心？

1. **统一的高辨识度视觉体系**：暖羊皮纸底色 `#f5f4ed` + 暖象牙卡片 `#faf9f5` + 朱红 `#A63429`（专管标题、核心结论与关键数字）& 赤橙 `#D4652F`（专管并列卡片与表格框架），全篇纯实色 Hex（禁用 `rgba()`，彻底规避 PDF 阴影伪影）。
2. **全篇严格 ≥ 12pt（小四号）大字底线**：哪怕是表格里的数字、徽章、页脚和 SVG 流程图里的文字，都会由 PyMuPDF 自动扫描校验，绝不偷偷缩成看不清的小字。
3. **内置 6 项硬质检与看图复核**：
   - 自动检测未解析的 `**` 粗体符号
   - 自动检查全篇最小字号 ≥ `12.00pt`
   - 一页纸严格校验仅 1 页且末句完整未截断（`--strict-onepage` + `--expect-tail`）
   - 自动测算每页上下留白差值，预警「上挤下空」失衡
   - 自动导出高分辨率 PNG，要求 Agent 肉眼看图复核后再交付
4. **平实中文、忠实原意与括号前后空格**：规范明确约束优先沿用对话中已确认的原段文字与实例，避免生硬套话，且渲染脚本自动为全篇各类括号（`（）` `()` `【】` `[]` `「」` `『』` `《》` `{}`）外侧前后留半角空格，阅读更疏朗美观。

---

## 环境准备（仅首次需要）

### 1. 安装 WeasyPrint 系统依赖与 `uv`

- **macOS (Homebrew)**：
  ```bash
  brew install pango cairo gdk-pixbuf libffi uv
  ```
- **Ubuntu / Debian**：
  ```bash
  sudo apt-get update && sudo apt-get install -y libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 libffi-dev
  ```
- **Windows**：参考 [WeasyPrint Windows 安装文档](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows) 安装 MSYS2 Pango 运行库。

> macOS 用户无需手动拼写 `DYLD_FALLBACK_LIBRARY_PATH`，脚本启动时会自动探测 `/opt/homebrew/lib` 与 `/usr/local/lib`。

### 2. 拉取免费商用开源字体（强烈推荐，约 30 秒）

本仓库不打包任何专有字体文件。在 `luozhi/` 目录下运行一次下面命令，即可自动拉取 **SIL OFL 1.1** 开源免费商用字体 **霞鹜文楷（LXGW WenKai）** 和 **JetBrains Mono** 到本地 `assets/fonts/`：

```bash
python3 scripts/setup_fonts.py
```

如果不运行这步，脚本也会自动回退到系统已安装的思源宋体 / 宋体正常渲染。

---

## 命令行手动测试

在 `luozhi/` 目录下，你可以直接用内置示例跑一遍验证环境（`uv run` 会自动按 PEP 723 装好全部 Python 依赖）：

```bash
# 1. 试跑「一页纸总结」示例（输出单页 PDF + 200 DPI PNG）
uv run scripts/render_red_editorial_pdf.py \
  --mode onepager \
  --input references/onepager_example.md \
  --config references/onepager_meta.json \
  --output output/onepager_demo.pdf \
  --export-png --png-dpi 200 \
  --strict-font --strict-onepage \
  --expect-tail "不再安排高风险大版本全量发布"

# 2. 试跑「多页刊物报告」示例（含内联 SVG 矢量图）
uv run scripts/render_red_editorial_pdf.py \
  --mode report \
  --input references/report_example.md \
  --config references/report_meta.json \
  --svg-dir references/svg \
  --output output/report_demo.pdf \
  --preview-dir output/report_preview \
  --strict-font
```

---

## 致谢与许可

- 代码、模板与规范遵循 [MIT License](../LICENSE)。
- 暖羊皮纸刊物排版理念受到开源项目 [Kami](https://github.com/tw93/kami) 启发。
- 推荐配套开源字体：[LXGW WenKai（霞鹜文楷）](https://github.com/lxgw/LxgwWenKai)（SIL OFL 1.1）与 [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono)（SIL OFL 1.1）。
