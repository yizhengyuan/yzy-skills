# Website Release Checklist

Read this checklist whenever a task includes preview deployment, production publishing, hosting changes, or validation of a live URL.

## Preflight

- [ ] Read repository instructions and release documentation.
- [ ] Confirm the requested scope and authorized environment.
- [ ] Record branch, commit, worktree status, and relevant untracked files.
- [ ] Identify unrelated changes and leave them untouched.
- [ ] Identify build command, test commands, hosting target, static root, runtime process, and health URL.
- [ ] Compare the deployed artifact or version with the intended source branch.
- [ ] Check whether production contains features missing from source.
- [ ] Confirm secrets, databases, user uploads, and runtime configuration are outside the deployment overwrite set.

## Local verification

- [ ] Run focused tests.
- [ ] Run lint or static analysis.
- [ ] Run type checking.
- [ ] Produce a production build.
- [ ] Run diff and formatting checks.
- [ ] Serve the production build locally or in preview.
- [ ] Inspect a desktop viewport.
- [ ] Inspect a narrow/mobile viewport.
- [ ] Exercise changed interactions and navigation.
- [ ] Confirm images, fonts, favicon, and critical assets load.
- [ ] Check for obvious console or network failures.

## Release preparation

- [ ] Record the artifact's source commit or revision.
- [ ] Create an immutable previous release or timestamped backup.
- [ ] Upload to a staging directory or platform preview.
- [ ] Validate staged file presence, permissions, hashes, and configuration.
- [ ] Activate through the project's normal deployment mechanism.
- [ ] Avoid restarting unrelated services.

## Live verification

- [ ] Final page returns the expected HTTP status.
- [ ] The page references the intended new bundles and assets.
- [ ] Changed asset hashes or version metadata match the local artifact.
- [ ] Primary call-to-action links return the expected status.
- [ ] Changed API or health endpoints pass smoke tests.
- [ ] Desktop and mobile layouts remain usable.
- [ ] Runtime service or process manager remains healthy.
- [ ] TLS and redirects remain correct when relevant.
- [ ] Rollback target still exists and is readable.

## Rollback triggers

Rollback when any of these occur and a safe immediate fix is not obvious:

- Main page or critical route fails.
- Authentication, payment, permissions, or destructive actions regress.
- New bundle or required asset returns an error.
- Production contains lost functionality that existed before deployment.
- Runtime service enters a crash loop or health checks fail.
- The deployed artifact cannot be tied to known source.

After rollback, verify the previous page, assets, API, and service health before reporting recovery.

## Handoff template

```text
Outcome: Published <change> to <environment>.
URL: <url>
Verified:
- <focused test/typecheck/build>
- <desktop/mobile visual check>
- <live page, asset, link, API, and service checks>
Version: <commit/release>
Rollback: <backup/release>
Blockers: none
```
