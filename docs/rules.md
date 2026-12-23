# RealityLint rules

Each rule checks a specific claim against local repository files.

## RL000

**Repository/README availability**

The repository and requested documentation file must be readable.

- **Finding example.** README.md is missing.
- **Passing example.** Add a readable README.md or pass a valid --readme path.

## RL001

**Package script exists**

Documented npm/yarn/pnpm/bun scripts must exist in package.json.

- **Finding example.** npm run deploy with no deploy script.
- **Passing example.** Define deploy in scripts or document an existing script.

## RL002

**Local link exists**

Relative Markdown links must resolve to files inside the repository.

- **Finding example.** [Setup](setup.md) when setup.md is absent.
- **Passing example.** [Setup](docs/setup.md) when that file exists.

## RL003

**Environment template exists**

Documented .env.example/.env.sample copy sources must exist.

- **Finding example.** cp .env.example .env when the template is absent.
- **Passing example.** Commit .env.example before documenting the copy command.

## RL004

**Package manager matches lockfile**

Documented package-manager commands should match the repository lockfile family.

- **Finding example.** npm ci with only a yarn.lock file.
- **Passing example.** Use yarn install for a checkout that tracks yarn.lock.

## RL005

**Python entry file exists**

Documented Python entry files must exist.

- **Finding example.** python scripts/start.py when that entry point is absent.
- **Passing example.** Point Python to the existing scripts/serve.py.

## RL006

**Make target exists**

Documented Make targets must exist in the working directory Makefile.

- **Finding example.** make deploy when Makefile has no deploy target.
- **Passing example.** Declare deploy in Makefile or document an existing target.

## RL007

**Self-install version matches**

Pinned installs of the current Python package must match pyproject.toml.

- **Finding example.** pip install demo==1.0 while pyproject.toml declares demo 2.0.
- **Passing example.** Use the declared version when documenting a pinned self-install.

## RL008

**License claim has license file**

A documented license claim should have a LICENSE/COPYING file.

- **Finding example.** An MIT License claim with no recognized license file.
- **Passing example.** Commit the appropriate LICENSE file.

## RL009

**Inline repository path exists**

Obvious inline repository paths should still exist.

- **Finding example.** The inline path scripts/setup.sh is missing.
- **Passing example.** Use scripts/install.sh when that file exists.

## RL010

**Metadata is parseable**

Metadata required to verify documentation should be readable and structurally valid.

- **Finding example.** package.json contains an unclosed object.
- **Passing example.** Write valid JSON with an object for scripts.

## RL011

**Docker Compose file exists**

Documented docker compose commands require a readable Compose file.

- **Finding example.** docker compose up with no Compose file.
- **Passing example.** Commit compose.yaml or pass an existing file with -f.

## RL012

**Docker Compose service exists**

Services named in docker compose commands must exist in the Compose model.

- **Finding example.** docker compose up worker when Compose only defines web.
- **Passing example.** Use docker compose up web.

## RL013

**Compose env_file exists**

env_file paths referenced by Compose services must exist.

- **Finding example.** A Compose service names env_file: worker.env but it is missing.
- **Passing example.** Provide the referenced file or update env_file.

## RL014

**Environment variable is represented**

Environment variables explicitly documented by name should exist in .env templates.

- **Finding example.** Documentation lists APP_PORT but the environment template omits it.
- **Passing example.** Include APP_PORT in the appropriate template.

## RL015

**Go run target exists**

Local packages/files passed to go run must exist and contain Go source.

- **Finding example.** go run ./cmd/server when the directory has no Go source.
- **Passing example.** Point go run to a package with Go source.

## RL016

**Cargo manifest exists**

Documented Cargo commands require a readable Cargo.toml in the working directory.

- **Finding example.** cargo build with no Cargo.toml in the working directory.
- **Passing example.** Run Cargo from the crate directory.

## RL017

**Cargo binary exists**

A binary named with cargo run --bin must be defined by the package.

- **Finding example.** cargo run --bin api when only server is defined.
- **Passing example.** Run cargo run --bin server.

## RL018

**Cargo feature exists**

Features passed to Cargo must exist in Cargo.toml [features].

- **Finding example.** cargo build --features tls when Cargo.toml does not define tls.
- **Passing example.** Declare tls or use an existing feature.

## RL019

**Docker Compose profile exists**

Profiles passed with --profile should be declared by Compose services.

- **Finding example.** docker compose --profile debug up without a debug profile.
- **Passing example.** Select a profile present in the Compose model.

## RL020

**Documented localhost port is published**

Nearby localhost ports in Compose setup docs should match published host ports.

- **Finding example.** Compose publishes host port 8080 but docs say localhost:9000.
- **Passing example.** Document localhost:8080 for that setup.

## RL021

**Go version claim matches go.mod**

Human-readable Go version claims should stay aligned with the go.mod language directive.

- **Finding example.** Requires Go 1.20 while go.mod declares go 1.23.
- **Passing example.** Align the stated minimum with the module directive.

## RL022

**Rust version claim matches MSRV**

Human-readable Rust version claims should stay aligned with Cargo package.rust-version.

- **Finding example.** Requires Rust 1.75 while Cargo.toml declares rust-version 1.80.
- **Passing example.** Document the declared minimum supported Rust version.

## RL023

**Snippet context is valid**

A realitylint-context directive must specify safe repository paths and known rules for the next shell fence.

- **Finding example.** A snippet context declares cwd outside the repository.
- **Passing example.** Use an existing repository-relative working directory.

## RL024

**CLI flag exists in saved help**

Explicit options should match a saved CLI help snapshot.

- **Finding example.** tool serve --verbsoe while saved help lists --verbose.
- **Passing example.** Use tool serve --verbose and keep its help snapshot current.
