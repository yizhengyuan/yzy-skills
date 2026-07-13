---
name: web-dev-spec
description: End-to-end website development and release discipline for visible, verifiable, and reversible delivery. Use for building or changing websites, landing pages, web apps, frontend UI, responsive behavior, branding, web bug fixes, preview deployments, production publishing, hosting changes, or any task where the user expects the result to appear on a real URL. Covers workspace and production-drift audits, scoped implementation, tests and builds, desktop/mobile visual checks, safe deployment, live smoke tests, backups, rollback, version traceability, and concise handoff reporting.
---

# Web Dev Spec

Deliver website changes as observable outcomes, not merely source edits. Keep the fast feedback of seeing the final page while protecting production with validation, backups, and rollback.

## Apply the governing instructions

1. Read the repository's `AGENTS.md` and relevant project or release documentation before changing files.
2. Treat repository instructions, user scope, authorization boundaries, and existing deployment policy as higher priority than this skill.
3. Never assume that a request to review or explain authorizes a deployment.
4. When deployment or publishing is in scope, read [references/release-checklist.md](references/release-checklist.md) before deploying.

## Follow the delivery workflow

### 1. Audit before editing

- Inspect the current branch, worktree status, remotes, and relevant package scripts.
- Preserve all unrelated tracked and untracked changes.
- Locate the real source of truth for the page, component, assets, and deployment configuration.
- Identify the live environment, preview environment, hosting root, process manager, and health endpoint when they exist.
- Compare the deployed build with the intended source revision before overwriting production.
- Detect remote drift: features present only in a server build, dirty worktree, or another local worktree are not safely reproducible source.

If production contains behavior that the release branch lacks, pause the release, recover or port the source deliberately, and validate it first. Do not treat compressed bundles as the preferred source.

### 2. Select the release target

- Use a local preview when the user asks only for implementation or when no hosted environment is configured.
- Prefer a preview URL for reviewable changes when preview hosting exists.
- Publish to production only when the user explicitly requests it or the project has an established, authorized production-publish workflow for completed changes.
- Never turn a temporary visual check into an unrequested production mutation.

State the chosen target briefly when starting work.

### 3. Implement in a small batch

- Make the smallest coherent change that produces a user-visible result.
- Reuse the project's design system, components, assets, routing, and release conventions.
- Keep content, accessibility, responsive behavior, loading, error, and empty states consistent.
- Add or update tests before implementation when behavior is testable; otherwise add the strongest practical automated assertion afterward.
- Avoid unrelated refactors during a release-sensitive change.

### 4. Pass local quality gates

Run the checks appropriate to the repository and risk level:

1. Focused tests for changed behavior.
2. Lint or static analysis.
3. Type checking.
4. Production build.
5. `git diff --check` or the repository equivalent.

Do not hide unrelated failures. Distinguish pre-existing failures from failures introduced by the change with evidence.

### 5. Verify the rendered result

- Serve the production build or the closest faithful preview.
- Check at least one desktop viewport and one narrow/mobile viewport for visual work.
- Verify image loading, favicon, typography, spacing, clipping, overflow, navigation, primary calls to action, and changed interactions.
- Exercise the actual user path, not only the component in isolation.
- Inspect console or network errors when practical.

If visual inspection is impossible, report that limitation instead of claiming visual verification.

### 6. Release safely

- Build from the reviewed source revision, not from an unknown dirty tree.
- Record the source commit or working revision associated with the artifact.
- Back up the currently deployed static bundle or preserve the previous immutable release.
- Upload through a staging directory or the platform's normal release mechanism.
- Prefer atomic activation, immutable directories, or non-destructive merge deployment over editing live files one by one.
- Do not overwrite remote databases, secrets, runtime configuration, uploads, or unrelated server files.
- Do not restart services unless the deployed change requires it.

### 7. Verify production

After activation, verify from the public or equivalent final URL:

- Main page returns the expected success status.
- Changed assets and JavaScript bundles load successfully.
- Primary navigation and call-to-action targets resolve.
- Changed API or health endpoints behave as expected.
- Process manager or service health remains normal.
- Deployed asset hashes or version metadata match the intended artifact when practical.
- The previous release or backup is available for rollback.

Do not declare a production change complete until these checks pass.

### 8. Record and hand off

- Commit only the intended source changes.
- Push only when authorized by the task or established workflow.
- Keep generated build output uncommitted unless the repository intentionally tracks it.
- Report the outcome first, followed by the final URL, checks performed, source commit, and rollback location or method.
- Mention any cache-refresh requirement only when filenames or cache headers make it relevant.

## Prevent common release failures

- Never rebuild production from a branch that is older than the currently deployed feature set.
- Never assume a clean server build means its source is committed.
- Never deploy from a dirty worktree without isolating and recording exactly what enters the artifact.
- Never overwrite user changes merely to make the worktree clean.
- Never claim a button, image, or route works based only on source text; verify the built artifact and final URL.
- Never let a successful HTTP status substitute for checking the intended content or asset version.
- Never remove the rollback copy until the new release has passed live verification.

## Scale verification to risk

- **Low risk:** copy, color, spacing, or isolated asset changes. Run focused build, desktop/mobile render, asset checks, and live smoke tests.
- **Medium risk:** navigation, forms, authentication UI, routing, or shared components. Add interaction tests and test the full user path.
- **High risk:** payments, permissions, migrations, data deletion, infrastructure, or authentication boundaries. Require explicit production approval, staged rollout, documented rollback, and deeper automated coverage.

## Use the final report format

Keep the handoff compact and evidence-based:

```text
Outcome: <what is now working>
URL: <preview or production URL>
Verified: <tests, build, desktop/mobile, HTTP/assets/API>
Version: <commit or release identifier>
Rollback: <previous release or backup location/method>
Blockers: <none, or exact external blocker>
```

Do not include a rollback line when no deployment occurred.
