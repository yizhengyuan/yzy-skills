# yzy-skills

由 `yizhengyuan` 维护的可复用 Codex Skills。

## 可用技能

| Skill | 用途 |
| --- | --- |
| [`web-dev-spec`](./web-dev-spec/) | 一套可预览、可验证、可回滚的网站开发与发布规范。 |

## 安装方法

### macOS 或 Linux

```bash
git clone https://github.com/yizhengyuan/yzy-skills.git ~/.codex/skills/yzy-skills
```

### Windows PowerShell

```powershell
git clone https://github.com/yizhengyuan/yzy-skills.git "$HOME\.codex\skills\yzy-skills"
```

安装完成后，请新建一个 Codex 任务，然后通过 Skill 名称调用：

```text
使用 $web-dev-spec 修改这个网站，发布可查看的页面，验证最终网址，并提供回滚信息。
```

## 更新方法

```bash
git -C ~/.codex/skills/yzy-skills pull
```

Windows PowerShell：

```powershell
git -C "$HOME\.codex\skills\yzy-skills" pull
```

## `web-dev-spec` 会执行什么

- 修改前检查代码仓库、工作区和线上版本。
- 保留所有无关改动和未提交工作。
- 将需求拆成小批量、可测试的改动。
- 运行测试、类型检查、生产构建以及桌面端和移动端视觉检查。
- 优先发布预览环境；只有获得授权后才发布正式环境。
- 正式发布前备份当前线上版本。
- 发布后验证最终网址、静态资源、跳转链接、API 和服务状态。
- 在最终交付中记录源码版本和回滚方法。

## 安全说明

本仓库不包含任何账号凭证、服务器密码、API Token 或特定项目的部署密钥。使用者需要通过自己的项目和运行环境提供部署配置与操作授权。

## 开源许可证

本项目采用 [MIT License](./LICENSE)。
