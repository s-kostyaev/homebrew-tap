# s-kostyaev/homebrew-tap

Prebuilt Homebrew formulas (no OCaml toolchain required) for agent-first CLI
tools by Sergey Kostyaev:

| Formula | Description |
|---|---|
| `ixtty` | `libvterm`-backed PTY and TUI inspection CLI for AI agents (static `libvterm`, zero runtime deps) |
| `ixprobe` | Native OCaml CDP browser inspection and UI verification CLI for AI agents |
| `sandwalk` | Deterministic research harness (`sandwalk` + `swq` + adapters + skills) |
| `oq` | Agent-first CLI for deterministic Org-mode querying |
| `texiq` | Agent-first CLI for deterministic GNU Info manual querying |

## Install

```console
brew tap s-kostyaev/tap
# Newer Homebrew versions may require trusting third-party taps once:
brew trust s-kostyaev/tap
brew install ixtty ixprobe sandwalk oq texiq
```

Or install any single tool directly:

```console
brew install s-kostyaev/tap/ixtty
brew install s-kostyaev/tap/ixprobe
brew install s-kostyaev/tap/sandwalk
brew install s-kostyaev/tap/oq
brew install s-kostyaev/tap/texiq
```

Bundled agent skills for all five tools (`ixtty`, `ixprobe`, `sandwalk`, `oq`,
and `texiq`) are installed under `$(brew --prefix)/share/<tool>/skills/`.

## Runtime dependencies

- `oq`, `texiq`, `ixtty`: standalone binaries (no extra packages required; `ixtty serve` uses `srt` if installed).
- `ixprobe`: requires Chrome or Chromium.
- `sandwalk`: installs `jq` and `pandoc` automatically via Homebrew; optional adapters use `python3`, `docling` (or `xberg`), `poppler` (`pdftoppm`), LibreOffice (`soffice`), Docker (managed SearXNG) or search API keys, `ugrep`, `qmd`, `yt-dlp`, and `ixprobe`.

## Release sync & CI

- `.github/workflows/sync-formulas.yml` runs every 6 hours (and on manual `workflow_dispatch`) using the repository's built-in `GITHUB_TOKEN` (no cross-repo PATs). It checks upstream GitHub Releases for every `Formula/*.rb`, cross-checks GitHub API asset digests with `.sha256` sidecars, verifies changed formulas with `brew install` + `brew test` on `macos-15`, and opens or updates a PR on `automation/sync-formulas`.
- `.github/workflows/ci.yml` runs unit tests, `ruby -c`, `python3 scripts/sync_formulas.py --check`, and (on PRs touching `Formula/*.rb`) `brew install` + `brew test` on `macos-15`.
- Local check: `python3 scripts/sync_formulas.py --check` (or `--write` to update formulas locally).
