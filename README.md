# yzy-skills

Reusable Codex skills maintained by `yizhengyuan`.

## Available skills

| Skill | Purpose |
| --- | --- |
| [`web-dev-spec`](./web-dev-spec/) | Visible, verifiable, and reversible website development and release workflow. |

## Install

### macOS or Linux

```bash
git clone https://github.com/yizhengyuan/yzy-skills.git ~/.codex/skills/yzy-skills
```

### Windows PowerShell

```powershell
git clone https://github.com/yizhengyuan/yzy-skills.git "$HOME\.codex\skills\yzy-skills"
```

Start a new Codex task after installation, then invoke a skill by name:

```text
Use $web-dev-spec to update this website, publish a preview, verify the final URL, and provide rollback information.
```

## Update

```bash
git -C ~/.codex/skills/yzy-skills pull
```

## What `web-dev-spec` enforces

- Audit the repository, worktree, and deployed version before editing.
- Preserve unrelated and uncommitted work.
- Implement in small, testable batches.
- Run tests, type checks, production builds, and desktop/mobile visual checks.
- Prefer previews; publish production only when authorized.
- Back up the active release before production deployment.
- Verify the final URL, assets, links, APIs, and service health.
- Record the source version and rollback method in the final handoff.

The skill contains no credentials or project-specific deployment secrets. Each user supplies authorization and configuration through their own project and environment.

## License

MIT
