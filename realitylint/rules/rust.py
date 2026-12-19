from __future__ import annotations

import fnmatch
import re
import shlex
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

from ..models import Finding
from .common import version_requirement, display_path, extract_commands, resolve_inside

def _cargo_options(command: str) -> list[str]:
    try:
        tokens = shlex.split(command, posix=True)
    except ValueError:
        # An incomplete quoted command is ambiguous; skip option checks.
        return []
    return tokens[:tokens.index("--")] if "--" in tokens else tokens


def _option_values(tokens: list[str], names: set[str]) -> list[str]:
    values: list[str] = []
    for i, token in enumerate(tokens):
        name, sep, value = token.partition("=")
        if name in names:
            if sep:
                values.append(value)
            elif i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
                values.append(tokens[i + 1])
    return values


RUST_CLAIM_RE = re.compile(r"\bRust\s+(?:version\s+)?v?(\d+\.\d+(?:\.\d+)?)\+?", re.I)


def _manifest(root: Path, base: Path) -> tuple[dict | None, str | None]:
    path = base / "Cargo.toml"
    try:
        resolved = path.resolve(strict=False)
        resolved.relative_to(root.resolve(strict=False))
        path = resolved
        if not path.is_file():
            return None, "Cargo.toml not found"
        if path.stat().st_size > 2 * 1024 * 1024:
            return None, "Cargo.toml is larger than 2 MiB"
        data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, RuntimeError, ValueError, tomllib.TOMLDecodeError) as exc:
        return None, f"cannot parse Cargo.toml: {exc.__class__.__name__}"
    return data if isinstance(data, dict) else {}, None


def _workspace_package(root: Path, base: Path, name: str) -> tuple[Path, dict] | None:
    """Resolve a literal package name in a local Cargo workspace, without running Cargo."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        return None
    root = root.resolve(strict=False)
    current = base.resolve(strict=False)
    while current.is_relative_to(root):
        data, _error = _manifest(root, current)
        if data:
            package = data.get("package")
            if isinstance(package, dict) and package.get("name") == name:
                return current, data
            workspace = data.get("workspace")
            if isinstance(workspace, dict):
                members = workspace.get("members", [])
                excludes = workspace.get("exclude", [])
                if not isinstance(members, list):
                    return None
                matches: dict[Path, dict] = {}
                count = 0
                for pattern in members:
                    if not isinstance(pattern, str) or Path(pattern).is_absolute() or ".." in Path(pattern.replace("\\", "/")).parts:
                        continue
                    try:
                        for member in current.glob(pattern):
                            count += 1
                            if count > 256:
                                return None
                            member = member.resolve(strict=False)
                            if not member.is_relative_to(current):
                                continue
                            rel = member.relative_to(current).as_posix()
                            if isinstance(excludes, list) and any(isinstance(exp, str) and fnmatch.fnmatch(rel, exp) for exp in excludes):
                                continue
                            member_data, _ = _manifest(root, member)
                            package = member_data.get("package") if member_data else None
                            if isinstance(package, dict) and package.get("name") == name:
                                matches[member] = member_data
                    except (OSError, RuntimeError, ValueError):
                        continue
                return next(iter(matches.items())) if len(matches) == 1 else None
        if current == root:
            break
        current = current.parent
    return None


def _bins(root: Path, base: Path, data: dict) -> set[str]:
    result: set[str] = set()
    raw_bins = data.get("bin")
    if isinstance(raw_bins, list):
        for item in raw_bins:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                result.add(item["name"])
    package = data.get("package")
    if isinstance(package, dict) and package.get("autobins", True) is not False:
        try:
            main = base / "src/main.rs"
            if isinstance(package.get("name"), str) and main.resolve().is_relative_to(root) and main.is_file():
                result.add(package["name"])
            bins = base / "src/bin"
            if bins.resolve().is_relative_to(root):
                for candidate in bins.iterdir() if bins.is_dir() else ():
                    if not candidate.resolve().is_relative_to(root):
                        continue
                    if candidate.suffix == ".rs" and candidate.is_file():
                        result.add(candidate.stem)
                    elif candidate.is_dir():
                        entry = candidate / "main.rs"
                        if entry.resolve().is_relative_to(root) and entry.is_file():
                            result.add(candidate.name)
        except (OSError, RuntimeError, ValueError):
            pass
    return result


def _major_minor(version: str) -> tuple[int, int] | None:
    parts = version.split(".")
    try:
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return None


def scan_rust_drift(root: Path, doc_path: Path) -> list[Finding]:
    try:
        text = doc_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    doc = display_path(root, doc_path)
    findings: list[Finding] = []
    commands = extract_commands(root, doc_path, text, (r"\bcargo\s+(?:run|build|test)\b",))
    manifests: list[tuple[Path, dict]] = []
    for command in commands:
        if command.source == "inline" and not re.search(r"--bin|--features|-F(?:=|\s)", command.text):
            continue
        tokens = _cargo_options(command.text)
        package_base = command.base
        manifest_paths = _option_values(tokens, {"--manifest-path"})
        if manifest_paths:
            manifest_path = resolve_inside(root, command.base, manifest_paths[-1])
            if manifest_path is None or manifest_path.name != "Cargo.toml":
                findings.append(Finding("RL016", "error", "Documented Cargo manifest path cannot be verified.", doc, command.line))
                continue
            package_base = manifest_path.parent
        data, error = _manifest(root, package_base)
        if error:
            findings.append(Finding(
                "RL016", "error", f"Documented Cargo command cannot be verified: {error}.",
                doc, command.line,
                suggestion="Add/fix Cargo.toml or document the correct working directory.",
            ))
            continue
        assert data is not None
        packages = _option_values(tokens, {"-p", "--package"})
        if packages:
            # Several packages, nonliteral specs, and implicit workspace members
            # are ambiguous without Cargo; do not make unsupported assertions.
            if len(packages) != 1:
                continue
            selected = _workspace_package(root, package_base, packages[0])
            if selected is None:
                continue
            package_base, data = selected
        elif isinstance(data.get("workspace"), dict) and not isinstance(data.get("package"), dict):
            # Virtual workspace with no explicit package selection.
            continue
        manifests.append((package_base, data))
        bin_names = _option_values(tokens, {"--bin"})
        for name in bin_names:
            available = _bins(root, package_base, data)
            if name not in available:
                findings.append(Finding(
                    "RL017", "error", f'Documented Cargo binary "{name}" is not defined.',
                    doc, command.line,
                    evidence=f"Available binaries: {', '.join(sorted(available)) or '(none)'}",
                    suggestion="Use a defined binary name or add [[bin]] metadata/source.",
                ))
        features = data.get("features") if isinstance(data.get("features"), dict) else {}
        for raw in _option_values(tokens, {"--features", "-F"}):
            for feature in [part for part in re.split(r"[,\s]+", raw) if part and part not in {"default", "all"}]:
                if feature not in features:
                    findings.append(Finding(
                        "RL018", "error", f'Documented Cargo feature "{feature}" is not defined in Cargo.toml.',
                        doc, command.line,
                        evidence=f"Available features: {', '.join(sorted(features)) or '(none)'}",
                        suggestion="Use an existing feature or add it to [features].",
                    ))

    # If there were no Cargo command examples, a Rust version claim can still be
    # verified against a root Cargo.toml when present.
    if not manifests:
        data, _error = _manifest(root, root)
        if data is not None:
            manifests.append((root, data))
    for match in RUST_CLAIM_RE.finditer(text):
        if not version_requirement(text, match):
            continue
        documented = match.group(1)
        actual: str | None = None
        for _base, data in manifests:
            package = data.get("package")
            if isinstance(package, dict) and isinstance(package.get("rust-version"), str):
                actual = package["rust-version"]
                break
        if actual and _major_minor(documented) != _major_minor(actual):
            findings.append(Finding(
                "RL022", "warning", f'Documented Rust version {documented} differs from Cargo rust-version {actual}.',
                doc, text.count("\n", 0, match.start()) + 1,
                suggestion="Confirm the intended MSRV and keep docs/Cargo.toml aligned.",
            ))
            break
    return findings

