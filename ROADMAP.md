# RealityLint roadmap

> [English](README.md) · [Русский](README.ru.md)

RealityLint grows through **small deterministic rules** rather than trying to become a general-purpose shell or natural-language interpreter.

## v0.5 — Project Truth

- [x] Multi-document scanning.
- [x] Docker Compose file/service/env-file/profile/nearby-port verification.
- [x] Environment-variable documentation drift.
- [x] Go `go run` local-target and version-claim checks.
- [x] Rust/Cargo manifest, binary, feature and MSRV-claim checks.
- [x] `.realitylint.toml` docs/severity configuration.
- [x] Ignore directives for intentional examples.
- [x] Baseline mode for incremental adoption.
- [x] `init`, `rules`, `explain` CLI commands.
- [x] pre-commit metadata.
- [x] JUnit output.

## v0.6 — Deeper ecosystem facts

- [x] Declarative per-snippet working directory and rule allowlists.
- [x] Ordered Compose file context, explicit overlays and static merged service checks.
- [x] Cargo resolution for one explicitly selected literal workspace package or manifest.
- [x] Context-aware command checks for monorepos.
- [ ] Go module-path claims and deeper workspace/module discovery.
- [ ] Docker Compose runtime interpolation and full merge semantics.
- [ ] Environment-variable ownership by service/subproject instead of project-wide union.

## v0.7 — Developer workflow

- [x] CLI flag verification using generated `--help` snapshots.
- [x] Richer SARIF rule help and end-column locations.
- [x] Optional changed-files mode for very large repositories.
- [x] [Rule documentation](docs/rules.md) with good and bad examples.
- [x] Baseline pruning/refresh commands.

## v0.8 — Supported ecosystems

- [x] Maven and Gradle build inputs.
- [x] Composer manifests and scripts.
- [x] .NET projects and solutions.
- [x] Bundler Gemfiles.
- [x] Dockerfiles.
- [x] GitHub Actions workflows referenced in documentation.
- [x] Kubernetes manifests referenced in documentation.

## v1.0 criteria

- Stable rule IDs and config schema.
- Cross-platform CI coverage on supported Python versions.
- Low false-positive rate validated on a representative public-repository fixture set.
- Stable GitHub Action and pre-commit contracts.
- Clear migration policy for rule behavior changes.

## Non-goals

- Executing arbitrary commands from documentation.
- Using an LLM as the source of truth for findings.
- Claiming a project "works" based only on documentation text.
- Replacing ecosystem-specific linters or test suites.

