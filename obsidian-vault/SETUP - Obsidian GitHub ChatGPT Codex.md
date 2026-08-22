---
type: setup-guide
created: 2026-08-22
updated: 2026-08-22
tags: [obsidian, github, chatgpt, codex, setup]
---
# Setup — Obsidian + GitHub + ChatGPT + Codex

## Architecture

```text
ChatGPT / GitHub connector
           ↕
GitHub: princee-pro/KAIROS
branch: knowledge/obsidian-second-brain
           ↕ git pull / push
Local Git worktree
           ↕
obsidian-vault/ (opened as an Obsidian vault)
           ↕
Obsidian CLI / local Codex
```

This lets ChatGPT update durable Markdown through GitHub while Obsidian displays the same Markdown locally. Local Codex can also read/write the vault directly when it has filesystem access.

## Recommended Windows layout

Keep the development checkout and the knowledge worktree separate. Do **not** switch your main KAIROS development folder back and forth just to use Obsidian.

From the existing KAIROS repository in PowerShell:

```powershell
git fetch origin
git worktree add "C:\Users\princ\Documents\KAIROS-Second-Brain" knowledge/obsidian-second-brain
```

Then in Obsidian choose **Open folder as vault** and select:

```text
C:\Users\princ\Documents\KAIROS-Second-Brain\obsidian-vault
```

If that exact destination is not desired, use another normal user folder. Avoid placing the knowledge vault inside the private immutable data/evidence area.

## Pull changes written by ChatGPT

```powershell
git -C "C:\Users\princ\Documents\KAIROS-Second-Brain" pull
```

## Save notes written locally in Obsidian

```powershell
git -C "C:\Users\princ\Documents\KAIROS-Second-Brain" add obsidian-vault
git -C "C:\Users\princ\Documents\KAIROS-Second-Brain" commit -m "notes: update second brain"
git -C "C:\Users\princ\Documents\KAIROS-Second-Brain" push origin knowledge/obsidian-second-brain
```

After the push, a ChatGPT session with access to the connected GitHub repository can read the new notes.

## Enable the official Obsidian CLI

With a current Obsidian installation:

1. Open **Settings → General**.
2. Enable **Command line interface**.
3. Follow Obsidian's registration instructions to add the CLI to PATH.
4. Restart PowerShell/terminal if necessary.
5. Keep the Obsidian app running when using normal CLI commands.

Useful examples:

```powershell
obsidian help
obsidian search query="KAIROS"
obsidian create name="Projects/KAIROS/Session 2026-08-22"
obsidian daily
```

The CLI can read, search, create, and modify vault content programmatically, which makes it suitable for local agent workflows.

## How a local Codex session should start

Tell it to:

```text
Open the Obsidian vault and read 00_HOME.md, then read
Projects/KAIROS/KAIROS - Agent Handoff.md and follow its startup sequence.
Before changing KAIROS code, inspect the repository branch, commit, PR and CI state.
After meaningful work, update the KAIROS vault handoff/current-state/timeline notes and commit them.
```

## How a ChatGPT session should start

Because ChatGPT does not automatically have direct access to the files on your PC, use the connected GitHub repository as the bridge. Ask it to read the `knowledge/obsidian-second-brain` branch, starting with:

```text
obsidian-vault/00_HOME.md
obsidian-vault/Projects/KAIROS/KAIROS - Agent Handoff.md
```

Then ask it to update the relevant Markdown files on the knowledge branch after the work.

## Future expansion beyond KAIROS

Create top-level folders such as:

```text
Projects/
Areas/
Ideas/
Research/
Learning/
People/
Meetings/
Resources/
Archive/
Templates/
System/
```

KAIROS should remain one linked project inside the larger knowledge graph rather than the entire second brain.

## Important limitation

This seed reconstructs KAIROS from the connected repository, preserved project context, and accessible historical summaries. It is **not yet a byte-for-byte archive of every old ChatGPT conversation**. If exported chat transcripts are later added, they should be stored under an archive/source folder and distilled into linked durable notes rather than dumped blindly into the main knowledge graph.