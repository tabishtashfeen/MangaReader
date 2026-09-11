---
name: git-commit-formatter
description: >-
  Formats git commits following the Conventional Commits specification, generates
  clean commit messages from staged diffs, manages changelog entries, and checks
  git status and branch readiness. Use whenever the user asks to format a commit,
  write a commit message, inspect git diffs, or prepare commits for a release.
---

# Git Commit Formatter

Ensure all commits are atomic, clear, and adhere strictly to the Conventional Commits 1.0.0 specification.

## Conventional Commit Structure

```text
<type>(<optional scope>): <description>

[optional body]

[optional footer(s)]
```

### Commit Types

*   `feat`: A new feature or capability introduced for the user or system.
*   `fix`: A bug fix.
*   `docs`: Documentation only changes (e.g., README, comments, guide).
*   `style`: Changes that do not affect the meaning of the code (white-space, formatting, missing semi-colons, etc).
*   `refactor`: A code change that neither fixes a bug nor adds a feature.
*   `perf`: A code change that improves performance.
*   `test`: Adding missing tests or correcting existing tests.
*   `build`: Changes that affect the build system or external dependencies.
*   `ci`: Changes to CI configuration files and scripts.
*   `chore`: Other changes that don't modify `src` or test files (e.g., updating tooling, gitignore).
*   `revert`: Reverts a previous commit.

## Workflow

### 1. Inspect Status and Staged Changes
Inspect what has changed before generating any commit message:
```powershell
git status --short
git diff --cached
```
If no changes are staged, inspect unstaged changes:
```powershell
git diff
```

### 2. Format Guidelines
*   **Subject Line**: Imperative mood, lowercase start, no trailing period (e.g., `feat(tts): add caching for generated audio segments`).
*   **Length**: Keep the subject line under 72 characters.
*   **Body**: Explain *what* and *why*, not just *how*. Wrap lines at ~72 characters.
*   **Breaking Changes**: Add `BREAKING CHANGE:` in footer or append `!` after type/scope (e.g., `feat(api)!: switch to async streaming TTS response`).

### 3. Execution
Present the proposed message to the user or execute if requested:
```powershell
git commit -m "<type>(<scope>): <summary>" -m "<detailed body>"
```
