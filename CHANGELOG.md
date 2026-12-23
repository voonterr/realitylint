# Changelog

## 0.8.0

- Add local checks for Maven, Gradle, Composer, .NET and Bundler commands.
- Verify documented Dockerfile, GitHub Actions workflow and Kubernetes manifest references.

## 0.7.0

- Validate CLI options with opt-in local help snapshots.
- Include rule help, documentation links and available source columns in SARIF.
- Scan changed Markdown files with --changed-since.
- Document every rule with practical examples.
- Prune stale baseline entries or refresh the baseline from the current scan.

## 0.6.2

- Distinguish toolchain requirements from release history, feature dates and wrapped examples.
- Check command positions for Make and Python, recognize Makefile templates and British license names.
- Exclude consumer launch examples, hypothetical Compose placeholders and npm operations unrelated to installing dependencies.
- Resolve inline commands under explicit Markdown folder instructions until dedent.
- Add 32 paired regression tests with exact rule and line assertions.

## 0.6.1

- Separate inline code from Markdown links and require stronger evidence for repository paths.
  RL009 recognizes literal entries in root and adjacent .gitignore files, without glob expansion.
- Distinguish named tutorial files, generated apps, external directories, console output and
  package installs from commands intended for the checkout.
- Recognize common split license filenames and skip bare inline Docker Compose mentions.
- Exclude historical Go references, benchmark environments and requirements for other module majors.
- Add regression tests pairing ambiguous documentation with actual drift.

## 0.6.0

- Add one-shot, declarative Markdown snippet context: repository-relative `cwd`, ordered `compose_files`, and an optional rule allowlist.
- Add RL023 for malformed, unsafe, or unattached snippet context directives.
- Verify multiple explicit Docker Compose files and conventional default overrides; combine services, profiles, ports and env-file references for static checks.
- Resolve explicitly selected Cargo workspace packages and manifest paths for binary and feature checks.
- Add 14 regression tests for snippet isolation, path containment, selective checks, Compose overlays and Cargo workspace resolution.

## 0.5.1

- Fix baseline filtering to preserve occurrence counts and report new duplicate findings. Legacy version 1 baselines suppress one occurrence per fingerprint; review remaining findings and regenerate the baseline when needed.
- Unify GitHub Action annotations, exit status, and job summary so they use the same filtered findings and scan only once.
- Respect optional Docker Compose env files (RL013).
- Distinguish Go run targets from application arguments (RL015).
- Recognize automatically discovered Cargo binaries and parse quoted/combined Cargo feature lists (RL017, RL018).
- Add 14 regression and compatibility tests for these cases.

## 0.5.0

- Add project-wide multi-document scanning with `--all-docs` and custom documentation globs.
- Add Docker Compose drift checks (`RL011`-`RL013`, `RL019`-`RL020`) for files, services, env files, profiles and nearby documented host ports.
- Add documented environment-variable drift (`RL014`).
- Add Go `go run` local-target and Go-version claim checks (`RL015`, `RL021`).
- Add Rust/Cargo manifest, binary, feature, and MSRV claim checks (`RL016`-`RL018`, `RL022`).
- Add `.realitylint.toml` docs scope and severity overrides.
- Add inline ignore/disable/enable directives for intentional examples.
- Add baseline generation and automatic baseline filtering.
- Add `realitylint init`, `realitylint rules`, and `realitylint explain` commands.
- Add JUnit XML output and pre-commit hook metadata.
- Expand GitHub Action inputs for project-wide scans.
- Promote package metadata from alpha to beta.

## 0.1.3

- Fix Windows/GitHub Actions CLI crashes when the console uses a legacy code page such as cp1252.
- Force UTF-8 safely for stdout/stderr when the Python stream supports reconfiguration.
- Add a regression test for legacy Windows stdout encoding.
- Add an external `voonterr/realitylint@v1` smoke-test workflow.

## 0.1.2

- Branded package, CLI, GitHub Action, metadata, license, and repository links as **@voonterr**.
- Added CLI author banner while keeping JSON/SARIF machine-readable.
- Added author/repository metadata to JSON and SARIF output.
- Hardened Markdown job-summary rendering against raw HTML from untrusted findings.
- Added package-manager working-directory support for `npm --prefix`, `yarn --cwd`, `pnpm --dir` / `pnpm -C`, and `bun --cwd`.
- Added `make -C` / `make --directory` target verification.
- Improved common Windows CMD and POSIX shell-prompt parsing.
- Added metadata/branding regression tests and CODEOWNERS.

## 0.1.1

- Hardened README path containment and symlink handling.
- Prevented shell injection through composite Action inputs.
- Escaped GitHub workflow annotations safely.
- Added README/metadata size limits and fail-safe parsing.
- Fixed `yarn run <script>` parsing and missing-package-script edge cases.
- Added monorepo-aware `cd` command context.
- Fixed nested README relative links, URL-encoded paths, link titles, and parentheses.
- Added `bun.lock`, `GNUmakefile`, and lowercase `makefile` support.
- Replaced regex-based pyproject metadata extraction with TOML parsing.
- Added malformed metadata diagnostics (`RL010`).
- Expanded regression/security test suite and packaging verification.

