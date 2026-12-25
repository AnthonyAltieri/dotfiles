# dotfiles

Managed with Nix using `nix-darwin` for macOS and Home Manager for user configuration.

For the full architecture walkthrough, see [`docs/nix/README.md`](docs/nix/README.md).

## Configuration model

This repo composes configuration on two axes:

- **Role**
  - `common` — shared configuration for personal and work machines
  - `personal` — `common + personal`
  - `work` — `common + work`
  - `sandbox` — standalone profile for agent sandboxes
- **Platform**
  - `darwin` — `nix-darwin` system modules, Homebrew integration, macOS defaults
  - `linux` — Home Manager plus Nix packages

The resulting outputs are:

- `darwinConfigurations.personal`
- `darwinConfigurations.work`
- `homeConfigurations.personal-linux`
- `homeConfigurations.personal-aarch64-linux`
- `homeConfigurations.work-linux`
- `homeConfigurations.work-aarch64-linux`
- `homeConfigurations.sandbox-aarch64-darwin`
- `homeConfigurations.sandbox-aarch64-linux`
- `homeConfigurations.sandbox-x86_64-linux`

The user-bound outputs resolve the current login user at evaluation time. `bootstrap.sh` handles that automatically; direct `darwin-rebuild`, `home-manager`, `nix build`, and `nix flake check` commands that touch those outputs should include `--impure`.

## Repo layout

```text
.
├── flake.nix
├── bootstrap.sh
├── docs/
├── home/
│   ├── .zshrc
│   ├── .vimrc
│   ├── .config/
│   ├── .codex/
│   └── .claude/
├── lib/
└── modules/
    ├── shared/
    ├── roles/
    └── platforms/
```

`home/` stores the managed payloads using their real target names, so the tree matches the home directory layout Home Manager deploys.

## Bootstrap on macOS and Debian

`bootstrap.sh` is the supported apply path on macOS and Debian Linux (x86-64 and ARM64). It is safe to rerun after pulling changes or editing the flake. It reloads Nix when already installed, installs missing prerequisites, then reapplies the selected role using nix-darwin on macOS or Home Manager on Linux.

Run bootstrap as your normal user, without `sudo`. Prerequisite installation may prompt for sudo. macOS also uses sudo for `darwin-rebuild switch`; Linux activates Home Manager without root and does not install Homebrew. After activation, Linux bootstrap makes the managed zsh (`~/.nix-profile/bin/zsh`) your login shell so SSH sessions get the zsh config and prompt: if your login shell is anything else, it adds that path to `/etc/shells` and runs `chsh` through sudo. Dry runs skip this step.

On a fresh Debian machine, your user needs sudo access. If sudo is missing, install it and grant your user access as root before running bootstrap. Bootstrap installs `ca-certificates`, `curl`, `git`, and `xz-utils` through apt before installing Nix. It uses multi-user Nix when systemd is running, or single-user Nix in environments such as containers. Existing Nix installations are reused.

First-time prerequisite install:

```bash
./bootstrap.sh install-dependencies
```

```bash
./bootstrap.sh personal
./bootstrap.sh work
```

On macOS, activation also ensures your nvm default Node version is installed. It preserves an existing default alias (including an LTS alias), reuses an installed default without upgrading it, and installs an LTS default when none is configured. After the first install, open a new terminal or run `source ~/.zshrc` so the current shell can find Node. Dry runs do not install Node.

On macOS, `--home` applies only the files in your home folder (the Home Manager part of the role), as your user, without sudo:

```bash
./bootstrap.sh work --home
```

It builds the same Home Manager package that a full `darwin-rebuild switch` activates and runs it directly. It skips Homebrew, macOS defaults, and `/etc`, so run without `--home` when those change and for the first apply on a new machine. It accepts `--dry-run`, `--diff`, and `--overwrite`. Linux bootstrap always works this way.

Preview without switching:

```bash
./bootstrap.sh personal --dry-run
./bootstrap.sh personal --dry-run --diff
./bootstrap.sh personal --dry-run --overwrite
```

`--dry-run` is available only after Nix is already installed on the machine. On a fresh machine, run `./bootstrap.sh install-dependencies` first.

Show a closure diff before a real apply:

```bash
./bootstrap.sh personal --diff
./bootstrap.sh work --diff
```

On Linux, bootstrap selects `personal-linux` / `work-linux` for x86-64 or `personal-aarch64-linux` / `work-aarch64-linux` for ARM64. `--diff` compares against your active Home Manager generation; the first apply has no baseline and continues without a diff.

During a real apply, Home Manager backs up conflicting managed files with the `.hm-backup` suffix before replacing them by default.
If you want a one-off apply to force-replace those managed files directly instead, run bootstrap with `--overwrite`. Linux uses the corresponding `homeConfigurations.<profile>-overwrite` output for this mode.

On the first real nix-darwin apply, bootstrap may also find unmanaged `/etc/bashrc` or `/etc/zshrc` content.
Without `--overwrite`, bootstrap backs those files up to `*.before-nix-darwin` automatically and continues.
With `--overwrite`, bootstrap shows a diff for each conflicting file and asks for confirmation before replacing it.

Once you no longer need those backups, clean them up with:

```bash
./scripts/clean-bootstrap-backups.sh --dry-run   # preview
./scripts/clean-bootstrap-backups.sh             # remove .hm-backup files in $HOME
./scripts/clean-bootstrap-backups.sh --include-etc  # also remove /etc backups (sudo)
```

The script derives its candidates from the active Home Manager generation, so it only removes backups of files this repo manages. Note that the `/etc` backups also block the next bootstrap that hits an `/etc` conflict, which refuses to overwrite an existing backup.

The deeper explanation of what bootstrap does and how the flake composes roles and platforms lives in [`docs/nix/README.md`](docs/nix/README.md).

## Day-to-day usage

On macOS and Debian, rerunning bootstrap is the simplest path:

```bash
./bootstrap.sh personal
./bootstrap.sh work
./bootstrap.sh personal --overwrite
```

If you want to preview first:

```bash
./bootstrap.sh personal --dry-run --diff
./bootstrap.sh work --dry-run --diff
```

You can still apply the Darwin role directly if you want the native command:

```bash
darwin-rebuild switch --flake .#personal --impure
darwin-rebuild switch --flake .#work --impure
```

Apply a Linux profile:

```bash
home-manager switch --flake .#personal-linux --impure
home-manager switch --flake .#personal-aarch64-linux --impure
home-manager switch --flake .#work-linux --impure
home-manager switch --flake .#work-aarch64-linux --impure
```

Apply a sandbox profile:

```bash
home-manager switch --flake .#sandbox-aarch64-darwin --impure
home-manager switch --flake .#sandbox-aarch64-linux --impure
home-manager switch --flake .#sandbox-x86_64-linux --impure
```

Update flake inputs:

```bash
nix flake update
```

## Shell history search

After applying the profile and opening a new terminal, press **Ctrl+R** to search
history with fzf in a bordered, 10-line panel below the prompt. Type fragments of
a command and press **Enter** to put the selection at the prompt for editing.
Press **Esc** or **Ctrl+C** to cancel. Ctrl+T and Alt+C keep their existing bindings.

Every profile already installs fzf. Shell startup skips the integration when fzf
is unavailable, leaving the default history search in place.

## Open Markdown in Obsidian

Use `omd <file path>` in Zsh to open an existing file in Obsidian, including files
outside a vault. Relative and absolute paths work; quote paths containing spaces:

```zsh
omd ./README.md
omd "$HOME/Documents/My notes.md"
```

The command resolves the absolute path and calls `obsidian open "path=file:..."`,
then brings Obsidian forward on macOS. Keep Obsidian running with **Settings →
General → Command line interface** enabled. Files outside a vault require Obsidian
1.14.2 or newer. The command uses `obsidian` from PATH, with the bundled macOS CLI
as a fallback.

After applying your profile, open a new terminal to load `omd`. To try it before
applying, run `source home/.config/zsh/functions/omd.zsh` from this repository in
your current Zsh session.

## Package strategy

- **Darwin** uses Homebrew through `modules/platforms/darwin/system/homebrew.nix`.
- **Linux** uses Nix packages through `modules/platforms/linux/packages.nix`.
- **Sandbox** stays lean and avoids desktop-specific settings.
- Repo-local packages that are not present in pinned `nixpkgs`, such as `observe`, are defined under `pkgs/` and exposed through flake `packages`.
- Work-only private Homebrew taps and casks are supplied through local env state, not tracked files.
- The terminal multiplexer is [herdr](https://herdr.dev): Homebrew on Darwin, the `herdr` flake input on Linux and sandbox profiles (it is not in nixpkgs). Its config is `home/.config/herdr/config.toml`, linked to `~/.config/herdr/config.toml` by `modules/shared/shell/herdr.nix`, which also runs `herdr server reload-config` on change.
- The Herdr desktop app (`herdr-app`, installed by hand from herdr.dev) takes its keybindings from `home/.config/herdr-app/keys.json`, linked to `~/.config/herdr-app/keys.json` by the same module; the app reloads it on change. It is the full key table (the app's defaults plus the ported herdr bindings, including the `ctrl-space` prefix sequences), because JSON has no comments, so the herdr TUI config above is where each binding's rationale lives. `home/.config/herdr-app/settings.json` (zoom, sounds, font) is copied to `~/.config/herdr-app/settings.json` as a writable file on every activation, because the app writes it too (zoom keys, the Settings screen): in-app changes last until the next switch, so copy any you want to keep into the repo. The rest of `~/.config/herdr-app` is app-owned.

- [Rex](https://superlogical.com) comes from the `rex` flake input (the snapshot channel at `pkgs.superlogical.com`) on Linux profiles, through `modules/platforms/linux/rex.nix`. It installs `rex`, its `xterm-rex` terminfo entry, and the ssh guard in `~/.ssh/config`, and runs your server as the systemd user service `rex` (log: `journalctl --user -u rex`). A switch never restarts that server, because a restart ends every session; run `systemctl --user restart rex` when you want the new build. `nix flake update rex` moves to the newest snapshot.
- On the personal Linux profile, that server is also reachable from your other machines as its own tailnet node, `rex-debian.<tailnet>.ts.net`, and only the Tailscale account that enrolled it can connect. The first start needs a one-time sign-in: open the link that `rex server status` prints. The server stops at logout unless lingering is on (`loginctl enable-linger`, once per machine).

Current hidden runtime dependencies are also declared, including `jq`.

### Private work Homebrew

The public flake intentionally does not name private Homebrew taps or casks. For work-only taps, set `DOTFILES_WORK_HOMEBREW_TAPS` to a colon-separated list of tap names. For private taps that should clone through SSH or another explicit Git URL, set `DOTFILES_WORK_HOMEBREW_TAP_CLONE_TARGETS` to a semicolon-separated list of `tap=clone_target` entries. For work-only casks, set `DOTFILES_WORK_HOMEBREW_CASKS` to a colon-separated list of cask tokens.

When using bootstrap, put the value in the ignored repo-local file `.dotfiles-private.env`:

```bash
DOTFILES_WORK_HOMEBREW_TAPS=owner/tap
DOTFILES_WORK_HOMEBREW_TAP_CLONE_TARGETS=owner/tap=git@github.com:owner/homebrew-tap.git
DOTFILES_WORK_HOMEBREW_CASKS=private-cask
```

`./bootstrap.sh work` loads that file, trusts the private taps as the Homebrew activation user, and forwards the variables across the final `sudo` apply. If you run `darwin-rebuild` directly, set the variables in the shell for that command and run `brew trust` for private taps yourself. The personal role ignores these variables. If a tap is listed in both `DOTFILES_WORK_HOMEBREW_TAPS` and `DOTFILES_WORK_HOMEBREW_TAP_CLONE_TARGETS`, the clone-target entry wins.

## Managed vs unmanaged files

This repo manages a curated subset of `~/.codex` and `~/.claude`.

All skills live in a single canonical `skills/` tree in this repo and are copied to each agent's skill directory. Shared skills (`adversarial-review`, `atlas`, `blood`, `bro`, `create-formal-verification-skill`, `dense-tables`, `frontend-design`, `gh-address-comments`, `gh-fix-ci`, `gh-pr-description`, `handoff`, `how`, `improve-codebase-architecture`, `linear-claim-work`, `linear-reporting`, `maintain-formal-verification-skill`, `notion-knowledge-capture`, `notion-read`, `observe`, `perf-trace`, `programming`, `slack-writing`, `sql-read`, `statechart`, `teach`, `technical-writing`, `test-audit`, `unslop`, `why`) deploy to both agents.

Each agent has its own `design-variations` and `spawn-orchestrator` skills. For `design-variations`, [Codex](skills/codex/design-variations/SKILL.md) uses a private ChatGPT Site with movable artboards, Shift-click and Shift-drag comments, and review on request in chat. [Claude](skills/claude/design-variations/SKILL.md) uses an artifact artboard. Both let you compare five interactive designs per screen and combine your favorites.

Codex additionally gets `generate-sprite-sheets`, `gh-pr-body`, and `ultragoal`. Claude additionally gets `gh-manage-pr` and `root-orchestrator`, which watches every orchestrator session on a repository, posts a health summary every 10 minutes, and flags stalled, hung, or dead orchestrators.

### Codebase improvement skills

These shared skills adapt [Theo's ten prompts](https://x.com/theo/status/2136193752117252340). Use `$name` in Codex or `/name` in Claude Code, followed by the scope and desired outcome. For example, try `$tool-call-wins last 30 days in this repo` or `/tool-call-wins last 30 days in this repo`.

| Skill | Example request |
| --- | --- |
| [agent-retention](skills/shared/agent-retention/SKILL.md) | Check whether both profiles keep six months of agent history. |
| [compute-wins](skills/shared/compute-wins/SKILL.md) | Find what exhausts RAM when three worktrees build at once. |
| [tool-call-wins](skills/shared/tool-call-wins/SKILL.md) | Rank commands by how much time I could save per session. |
| [10x-hunt](skills/shared/10x-hunt/SKILL.md) | Look for a 10× speedup when opening a large project. |
| [history-evals](skills/shared/history-evals/SKILL.md) | Turn repeated agent mistakes into reproducible local evals. |
| [slop-audit](skills/shared/slop-audit/SKILL.md) | Review every source and test file in this package for unnecessary code. |
| [cost-wins](skills/shared/cost-wins/SKILL.md) | Estimate how much we could save by batching dashboard queries. |
| [backlog-triage](skills/shared/backlog-triage/SKILL.md) | Preview duplicate and resolved issues and pull requests. |
| [test-prune](skills/shared/test-prune/SKILL.md) | Find redundant tests while protecting those that caught regressions. |
| [ci-wins](skills/shared/ci-wins/SKILL.md) | Find ways to halve release time and estimate monthly runner costs. |

Ask explicitly for implementation or publication when you want it. `slop-audit` only reports findings. `backlog-triage` previews the proposed closures for approval and checks for new activity before acting.

### Blood

The [Blood skill](skills/shared/blood/SKILL.md), references and examples come from [anomalyco/blood@5acfa5e](https://github.com/anomalyco/blood/tree/5acfa5e1b0812020c46f0ab8471ccbb98ed141da/skills/blood) under the [MIT license](skills/shared/blood/LICENSE.txt). The three maintenance scripts require a Blood source checkout and stay upstream.

Home Manager copies the skill to both agents. On `personal` and `work`, bootstrap also installs the latest [Blood toolchain](https://github.com/anomalyco/blood#get-started) into `~/.blood` the first time it runs, using upstream's installer pinned to a reviewed commit, and puts `~/.blood/bin` on PATH. On Linux it installs `clang` and `clang++` from nixpkgs too, because Blood needs Clang 16+ to link, and leaves `cc` alone; macOS uses the Xcode Command Line Tools' clang. Later bootstraps leave an existing install alone: run `blood update` to upgrade and `blood --version` to check.

### Skills vendored from pstack

`bro`, `how`, `teach`, `technical-writing`, `unslop`, `why`, `create-formal-verification-skill`, `maintain-formal-verification-skill`, and `statechart` are copied from Lauren Tan's [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin for Cursor, licensed under the MIT License, at [`cursor/plugins@236e548`](https://github.com/cursor/plugins/tree/236e5481d05cbadc315b374a5de54971858c27bb/pstack/skills). Local changes on top:

- an `agents/openai.yaml` per skill so Codex also requires explicit invocation, matching the `disable-model-invocation: true` frontmatter upstream sets for Claude;
- the Grok default in `how` and `why` (`grok-4.7-xhigh-fast`) replaced with ChatGPT Astra at xhigh reasoning (`gpt-6-astra-xhigh`);
- `statechart/scripts/test`, the tool's own 3.6 MB test corpus, left out because the skill does not need it at run time.

To refresh them, re-copy the nine directories from upstream (keeping each local `agents/` directory and skipping `statechart/scripts/test`), reapply the model swap, and bump the pinned commit here.

`how` and `why` read per-role models from Cursor's `pstack-models.mdc` rule and pick reasoning levels per pstack's `poteto-mode` skill. Neither is vendored, so both skills fall back to their stated defaults; the model names are Cursor slugs that Claude Code and Codex map onto their own subagent tools, not settings this repo manages. The formal verification skills point at `statechart` for reading TLA+ results. `statechart` runs on Node 22.18+, Bun, or Deno, and on first use installs TLC and Java through `mise`.

Managed agent files include:

- `~/.codex/skills/*` and `~/.claude/skills/*` from the canonical `skills/` tree
- `~/.codex/AGENTS.md`
- `~/.codex/rules/base.rules`
- `~/.claude/CLAUDE.md`
- `~/.claude/README.md`
- `~/.claude/settings.json`
- `~/.claude/statusline-command.sh`, `~/.claude/hooks/herdr-agent-state.sh`, and `~/.claude/hooks/session_state.py`

Darwin profiles additionally manage `~/.codex/skills/atlas` and `~/.claude/skills/atlas`. The work profile also manages the `observe` and `slack-writing` skills under `~/.codex/skills/` and `~/.claude/skills/`. On the personal profile, files in `skills/claude-personal/<name>` overlay `skills/claude/<name>`: the Claude `spawn-orchestrator` there always runs fully parallel, has workers open ready-for-review PRs and merge them after verification, and has workers add no new tests and verify manually. On both profiles, the Claude and Codex `spawn-orchestrator` skills send mostly-frontend issues to Opus 5.5 at high effort and mixed or backend issues to Codex `gpt-6.3-astra` at `xhigh` on the normal service tier; the Codex skill runs its Opus workers as background Claude Code sessions (`claude --bg`).

Personal and work default Codex CLI to **Approve for me**. Activation fills in missing approval and sandbox settings in `~/.codex/config.toml`. Explicit settings and named permission profiles take precedence. The sandbox role leaves the file alone.

Activation merges the remote MCP servers in `dotfiles.agentMcpServers` into both agents' configs. Personal and work declare `linear` (`https://mcp.linear.app/mcp`). Work also declares `notion` (`https://mcp.notion.com/mcp`). Sandbox declares none. The Codex merge sets `mcp_servers.<name>.url` and removes the obsolete `features.rmcp_client` flag. The Claude merge writes `mcpServers.<name>` (an HTTP server) into `~/.claude/.claude.json`, the same file `claude mcp add -s user` writes.

On Darwin, Claude also receives the local `codex-threads` stdio MCP server. It wraps the public Codex app-server protocol with persistent GPT-6.3 Astra/xhigh thread lifecycle tools while leaving worktree creation to Claude's outer agent. It launches the app-server binary bundled with Codex Desktop (`/Applications/ChatGPT.app/Contents/Resources/codex`, then `Codex.app`) so both write the same thread store format, falling back to `codex` on `PATH`; set `CODEX_THREAD_MANAGER_CODEX` to override. Codex records these threads with the same interactive source as the Desktop's own (`vscode`), so the Desktop lists them under chronological sort or search, but not in the by-project sidebar, which only groups threads the Desktop itself created. The Desktop re-scans the thread store when its window regains focus. The managed Claude settings select Opus as the default model and enable OpenAI's `codex@openai-codex` plugin from the `openai/codex-plugin-cc` marketplace. On Darwin, Home Manager installs the `codex` CLI into `~/.local/bin` with OpenAI's standalone installer on first switch, and `codex update` keeps it current. The work role additionally enables Anthropic's `slack@claude-plugins-official` plugin through `dotfiles.claudeEnabledPlugins`, which merges into `enabledPlugins` of the managed settings. The personal role adds auto mode classifier rules through `dotfiles.claudeAutoMode` (`autoMode.environment` and `autoMode.allow`, each keeping Claude Code's built-in `$defaults`): this hub's stacks are the user's own, so restarting or redeploying them, killing their stuck processes, and clearing agent-created scratch caches no longer get blocked. Other roles deploy `home/.claude/settings.json` unchanged.

The merges intentionally touch only those keys — other servers, settings, and OAuth state stay local. On a new machine, authenticate once per agent: `codex mcp login <name>`, and `/mcp` in Claude Code.

These managed `.codex` and `.claude` paths are copied into place as regular files and directories during Home Manager activation. They are intentionally not left as symlinks so Codex and Claude can discover local skills and prompts reliably.

Packaged helper commands such as `atlas-cli`, `codex-thread-manager`, `fetch-comments`, `classify-ci-log`, and `sql-read` are built from `pkgs/` and exposed on `PATH` by the active profile. PR media uploads use `gh`'s built-in `--attach` flag (gh 2.99.0+) rather than a packaged helper.

Examples of intentionally unmanaged local state:

- `~/.codex/config.toml` and `~/.claude/.claude.json`, except for the Codex defaults and MCP merges above
- `~/.codex/auth.json`
- `~/.codex/rules/default.rules`
- `~/.codex/history.jsonl`
- `~/.codex/sessions/**`
- `~/.codex/worktrees/**`
- `~/.codex/sqlite/**`
- `~/.codex/log/**`
- machine-local Claude/Codex runtime state

`~/.codex/rules/base.rules` is the tracked Nix baseline. `~/.codex/rules/default.rules` is left as a normal local file so Codex can append execpolicy amendments without fighting the Nix-managed path.

## Where changes go

- role-specific policy: `modules/roles/`
- platform-specific policy: `modules/platforms/`
- shared Home Manager behavior: `modules/shared/`
- raw config payloads: `home/`

## Verification

Fast local checks:

```bash
bash tests/nvim-external-write-merge-smoke.sh
bash tests/nvim-monorepo-routing-smoke.sh
bash scripts/test-skill-helpers.sh
```

The Neovim checks expect the relevant lazy.nvim plugin checkouts to already exist under `~/.local/share/nvim/lazy`. `scripts/test-skill-helpers.sh` expects Rust and the helper crates' offline dependencies to be available.

Once Nix is available on the target machine, run:

```bash
nix flake check --impure
nix build --impure .#darwinConfigurations.personal.system
nix build --impure .#darwinConfigurations.personal-overwrite.system
nix build --impure .#darwinConfigurations.work.system
nix build --impure .#darwinConfigurations.work-overwrite.system
nix build --impure .#homeConfigurations.personal-linux.activationPackage
nix build --impure .#homeConfigurations.work-linux.activationPackage
nix build --impure .#homeConfigurations.sandbox-aarch64-darwin.activationPackage
nix build --impure .#homeConfigurations.sandbox-aarch64-linux.activationPackage
nix build --impure .#homeConfigurations.sandbox-x86_64-linux.activationPackage
```

`flake.lock` pins upstream flake inputs, so update it intentionally when you want to move those revisions.

## Docker smoke tests

Ubuntu LTS smoke tests are available through Docker and validate the Linux Home Manager profiles in a fresh `ubuntu:24.04` container:

```bash
./tests/run-linux-docker-smoke.sh
```

By default the runner tests the three logical Linux roles, `personal`, `work`, and `sandbox`, and maps each one to the correct Linux output for the container architecture.

You can also target specific roles:

```bash
./tests/run-linux-docker-smoke.sh personal
./tests/run-linux-docker-smoke.sh work
./tests/run-linux-docker-smoke.sh sandbox
```

The Docker harness installs Nix inside the container, evaluates the Linux Home Manager profile that corresponds to the requested role and container architecture, and asserts key managed files, package selections, and profile-specific behavior such as Oh My Zsh being present on `personal` and `work` but absent on `sandbox`.

If you want to force full activation as well, set `FULL_ACTIVATE=1`:

```bash
FULL_ACTIVATE=1 ./tests/run-linux-docker-smoke.sh
```

Full activation pulls a much larger Nix closure and can exceed typical Docker Desktop disk budgets. Docker does not cover `nix-darwin`, Homebrew integration, or the macOS bootstrap path.

## Visible dataflow research

This human-facing bibliography preserves the research behind the repository's named-stage dataflow guidance without adding it to the programming skill's required context.

See the [Visible Dataflow forward-test evidence](docs/skill-evaluations/programming/visible-dataflow.md) for the human-only prompts, raw outputs, rubric, and iteration record.

### Foundations and architecture

- [McIlroy, Pinson, and Tague, “UNIX Time-Sharing System: Foreword” (1978)](https://doi.org/10.1002/j.1538-7305.1978.tb02135.x): connect small tools through a shared input/output convention; the connector and protocol matter more than the glyph.
- [Backus, “Can Programming Be Liberated from the von Neumann Style?” (1978)](https://doi.org/10.1145/359576.359579): build programs with combining forms rather than reasoning primarily through mutable stores and statement sequences.
- [Hughes, “Why Functional Programming Matters” (1989)](https://doi.org/10.1093/comjnl/32.2.98): use higher-order functions and laziness as modularity glue, not merely as alternative syntax.
- [Garlan and Shaw, “An Introduction to Software Architecture,” §3.1](https://www.sei.cmu.edu/documents/1119/1994_005_001_16331.pdf): distinguish streaming pipes and filters from batch-sequential processing and document the style's architectural limits.
- [Parnas, “On the Criteria To Be Used in Decomposing Systems into Modules” (1972)](https://doi.org/10.1145/361598.361623): prefer information-hiding module boundaries over automatically decomposing a system by processing step.
- [Lee and Parks, “Dataflow Process Networks” (1995)](https://ptolemy.berkeley.edu/publications/papers/95/processNets/): treat runtime dataflow as a formal network model with actors, FIFO channels, and execution semantics, not as a visual synonym for a chain.

### Program comprehension evidence

- [Heltweg, Schwarz, and Riehle, “Can a domain-specific language improve program structure comprehension of data pipelines?” (2026)](https://link.springer.com/article/10.1007/s10664-025-10746-7): an explicit pipeline DSL improved structural correctness, but not speed or perceived difficulty, for 57 non-professional programmers.
- [Alharbi and Kolovos, “Exploring the Impact of Source Code Linearity...” (2024)](https://eprints.whiterose.ac.uk/id/eprint/218768/1/ICPC_2024_ERA_Paper.pdf): locally linear Java API examples generally reduced response time in a 61-participant experiment without a broad correctness advantage.
- [Cates, Yunik, and Feitelson, “Does Code Structure Affect Comprehension?” (2021)](https://arxiv.org/abs/2103.11008): meaningful intermediate variables helped most in the hardest case; meaningless temporaries could add noise.
- [Salvaneschi et al., “An Empirical Study on Program Comprehension with Reactive Programming” (2014)](https://programming-group.com/assets/pdf/papers/2014_An-Empirical-Study-on-Program-Comprehension-with-Reactive-Programming.pdf): explicit reactive dependencies outperformed callback-oriented Observer implementations in a small student experiment.
- [Hofmeister, Siegmund, and Holt, “Shorter Identifier Names Take Longer to Comprehend” (2019)](https://www.se.cs.uni-saarland.de/publications/docs/HoSeHo17.pdf): 72 professional C# developers located defects about 19% faster with full-word identifiers than with letters or abbreviations.
- [Schankin et al., “Descriptive Compound Identifier Names Improve Source Code Comprehension” (2018)](https://brains-on-code.github.io/descriptive-compound-identifier-names.pdf): 88 Java developers found semantic defects about 14% faster with descriptive names; the effect disappeared for syntax-error search.
- [Börstler and Paech, “The Role of Method Chains and Comments...” (2016)](https://doi.org/10.1109/TSE.2016.2527791): a 104-student experiment found no overall readability or comprehension advantage from method chaining.
- [Zid et al., “A Study on the Pythonic Functional Constructs' Understandability” (2024)](https://mdipenta.github.io/files/ICSE24_funcExperiment.pdf): results for lambdas, comprehensions, and map/reduce/filter varied by construct and complexity; functional syntax was not inherently clearer.
- [Tempero et al., “On the Comprehensibility of Functional Decomposition” (2024)](https://juholeinonen.com/assets/pdf/tempero2024comprehensibility.pdf): decomposition helped one studied Java operation and hurt another, arguing against universal tiny-function rules.
- [Pennington, “Stimulus Structures and Mental Representations...” (1987)](https://www.cs.kent.edu/~jmaletic/cs69995-PC/papers/pennington87.pdf): professional programmers formed control-flow and later functional/dataflow representations according to the task.
- [Green, “Cognitive Dimensions of Notations” (1989)](https://www.cl.cam.ac.uk/~afb21/CognitiveDimensions/papers/Green1989.pdf): use visibility, hidden dependencies, viscosity, and related dimensions as tradeoff vocabulary, not causal proof.
- [Busjahn et al., “Eye Movements in Code Reading: Relaxing the Linear Order” (2015)](https://doi.org/10.1109/ICPC.2015.36): expert code reading was less linear than novice reading, cautioning against equating source order with actual navigation.
- [Wyrich, Bogner, and Wagner, “40 Years of Designing Code Comprehension Experiments” (2022)](https://arxiv.org/abs/2206.11102): comprehension experiments vary widely in tasks, measures, materials, and participants; generalize individual findings cautiously.

### Language and API traditions

- [Syme, “The Early History of F#,” §9.1](https://fsharp.org/history/hopl-final/hopl-fsharp.pdf) and [F# function documentation](https://learn.microsoft.com/en-us/dotnet/fsharp/language-reference/functions/): distinguish applying a value with `|>` from constructing a new function with composition.
- [Clojure Threading Macros Guide](https://clojure.org/guides/threading_macros): expose first-, last-, flexible-, optional-, and conditional-threading policies as different forms.
- [Elixir Enumerables and Streams](https://elixir.hexdocs.pm/enumerable-and-streams.html): distinguish eager `Enum` pipelines that materialize intermediates from lazy `Stream` pipelines.
- [R Forward Pipe Operator](https://stat.ethz.ch/R-manual/R-devel/RHOME/library/base/html/pipeOp.html) and [magrittr design tradeoffs](https://magrittr.tidyverse.org/articles/tradeoffs.html): see how pipe implementations affect laziness, evaluation count, lexical effects, stack shape, and debugging.
- [TC39 Pipeline Operator proposal](https://github.com/tc39/proposal-pipeline-operator): study the tradeoff between unary-function F# pipes and arbitrary-expression Hack pipes; neither adds runtime pipeline semantics.
- [Fowler, “Fluent Interface”](https://martinfowler.com/bliki/FluentInterface.html): design the entire call sequence as a domain-specific language; do not confuse fluency with chaining alone.

### Production semantics

- [Java Stream package documentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/package-summary.html): keep stream behaviors stateless and non-interfering; side effects may be reordered, run on different threads, or be elided.
- [Go, “Concurrency Patterns: Pipelines and cancellation”](https://go.dev/blog/pipelines): propagate cancellation so early downstream termination does not strand upstream goroutines.
- [Wlaschin, “Railway Oriented Programming”](https://fsharpforfunandprofit.com/rop/) and [“Against Railway-Oriented Programming”](https://fsharpforfunandprofit.com/posts/against-railway-oriented-programming/): compose expected domain failures while retaining exceptions and diagnostics for cases where `Result` is the wrong model.
- [Reactive Streams](https://www.reactive-streams.org/): make non-blocking backpressure part of the contract between asynchronous stages.
- [Enterprise Integration Patterns, “Pipes and Filters”](https://www.enterpriseintegrationpatterns.com/patterns/messaging/PipesAndFilters.html): compose independent message-processing steps behind a simple connector interface.
- [AWS, “Making retries safe with idempotent APIs”](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): treat ambiguous completion and duplicate effects as first-class concerns across network boundaries.
- [Microsoft, “Saga distributed transactions pattern”](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga): model a cross-service sequence as durable local transactions, retries, and compensations rather than false atomicity.
- [Coutts, Leshchinskiy, and Stewart, “Stream Fusion” (2007)](https://doi.org/10.1145/1291151.1291199): composition may allocate intermediates unless the runtime or compiler deliberately fuses them.
