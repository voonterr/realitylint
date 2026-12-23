# Developer workflow

## Saved CLI help

Save help output for the executable and subcommand you document. For example, generate `docs/tool-serve-help.txt` separately using `tool serve --help`, then run:

~~~sh
realitylint . --help-snapshot "tool serve=docs/tool-serve-help.txt"
~~~

Repeat `--help-snapshot` for other commands. Each file must be UTF-8 and contain conventional option declaration lines such as `  -v, --verbose  Enable logging`. Paths are relative to the repository. RealityLint reads saved output. It does not launch the documented tools. RL024 checks individual options at the beginning of matching literal commands. Checking stops at the first positional argument or `--`. Use the complete command prefix when a subcommand has separate help. Treat each snapshot as the full option list for that prefix.

## Changed Markdown files

~~~sh
realitylint . --changed-since HEAD
realitylint . --changed-since origin/main --format sarif
~~~

Run against a Git repository root. The mode compares the working tree with the specified commit and includes untracked Markdown files that Git does not ignore. It skips deleted documents and respects configured exclusions. It selects documents independently of the usual README and glob options. Changes to source files can invalidate unchanged docs, so run a full scan for repository-wide verification.

## Baselines

~~~sh
realitylint . --all-docs --prune-baseline
realitylint . --all-docs --refresh-baseline
realitylint . --all-docs --baseline docs-baseline.json --prune-baseline
~~~

Use the same document, config and help snapshot options that you used to create the baseline. Prune removes stale fingerprints and preserves the number of matching occurrences. Refresh records all current findings, including new ones. The default file is `.realitylint-baseline.json`. Changed-file scans cannot write a baseline.

## SARIF

Use `--format sarif` for rule help and links to the [rule reference](rules.md). Local Markdown link findings include one-based source columns with an exclusive end column. Other findings include line locations.
