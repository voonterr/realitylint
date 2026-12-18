# RealityLint v0.6.0 — Context-aware documentation

RealityLint verifies concrete documentation claims against local repository files without executing commands or using an LLM.

## What's new

- A one-shot Markdown context applies to the next shell fence: `cwd`, ordered `compose_files`, and an optional `rules` allowlist.
- RL023 reports malformed directives and paths escaping the repository.
- Compose checks support multiple `-f` flags, context-provided files, conventional default overrides, and merged static service information.
- Cargo binary and feature checks resolve a single explicitly selected workspace package or a manifest path.
- 14 new regression tests complement the existing suite.

## Example

````markdown
<!-- realitylint-context {"cwd":"apps/web","compose_files":["compose.dev.yml"],"rules":["RL011","RL012","RL019"]} -->
```bash
docker compose up web
```
````

The directive assumes that `apps/web` and its Compose file exist in the repository. Explicit Compose CLI flags override the declared files.

## Compatibility and scope

Existing zero-config scans remain supported. Context is local to one shell fence; it does not change Markdown link resolution elsewhere. Compose verification is intentionally not a complete Compose interpreter: it does not evaluate runtime interpolation or custom YAML merge tags. Cargo resolution is bounded to one explicitly selected package or manifest rather than resolving the entire dependency graph. See also the [changelog](CHANGELOG.md) for v0.5.1 fixes included in this release.

## Try it

```bash
python -m pip install --upgrade realitylint
realitylint . --all-docs
```
