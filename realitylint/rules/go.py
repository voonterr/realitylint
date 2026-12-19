from __future__ import annotations

import re
import shlex
from pathlib import Path

from ..models import Finding
from .common import display_path, extract_commands, resolve_inside, tutorial_files

GO_CLAIM_RE = re.compile(r"\bGo\s+(?:version\s+)?v?(\d+\.\d+(?:\.\d+)?)\+?", re.I)
GO_DIRECTIVE_RE = re.compile(r"(?m)^go\s+(\d+\.\d+(?:\.\d+)?)\s*$")
GO_RUN_VALUE_FLAGS = {
    "-asmflags", "-buildmode", "-compiler", "-covermode", "-coverpkg", "-exec",
    "-gccgoflags", "-gcflags", "-installsuffix", "-ldflags", "-mod", "-modfile",
    "-overlay", "-p", "-pgo", "-pkgdir", "-tags", "-toolexec",
}


def _tokens(command: str) -> list[str]:
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return command.split()


def _go_run_targets(tokens: list[str]) -> list[str]:
    """Return the package argument or consecutive Go source files, not program args."""
    i = 0
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "--":
            i += 1
            break
        i += 2 if tokens[i] in GO_RUN_VALUE_FLAGS else 1
    if i >= len(tokens):
        return []
    if not tokens[i].endswith(".go"):
        return [tokens[i]]
    start = i
    while i < len(tokens) and tokens[i].endswith(".go") and not tokens[i].startswith("-"):
        i += 1
    return tokens[start:i]


def _go_mod(root: Path, base: Path) -> tuple[str, str | None] | None:
    path = resolve_inside(root, base, "go.mod")
    if path is None:
        return None
    try:
        if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
            return None
        content = path.read_text(encoding="utf-8", errors="replace")
        match = GO_DIRECTIVE_RE.search(content)
        module = re.search(r"(?m)^module\s+\S+/v(\d+)\s*$", content)
    except OSError:
        return None
    return (match[1], module[1] if module else None) if match else None


def _major_minor(version: str) -> tuple[int, int] | None:
    parts = version.split(".")
    try:
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return None


def scan_go_drift(root: Path, doc_path: Path) -> list[Finding]:
    try:
        text = doc_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    doc = display_path(root, doc_path)
    findings: list[Finding] = []
    commands = extract_commands(root, doc_path, text, (r"\bgo\s+run\b",))
    bases: set[Path] = {command.base for command in commands} or {root}
    created = tutorial_files(text, {c.line for c in commands})
    for command in commands:
        tokens = _tokens(command.text)
        try:
            idx = next(i for i, token in enumerate(tokens) if token == "go" and i + 1 < len(tokens) and tokens[i + 1] == "run")
        except StopIteration:
            continue
        for token in _go_run_targets(tokens[idx + 2:]):
            if token.endswith(".go") or token in {".", ".."} or token.startswith(("./", "../")):
                if command.base == root and token.removeprefix("./") in created.get(command.line, ()):
                    continue
                target = resolve_inside(root, command.base, token)
                if target is None:
                    continue
                try:
                    exists = target.is_file() if token.endswith(".go") else target.is_dir()
                    if target.is_dir():
                        exists = any(target.glob("*.go"))
                except OSError:
                    exists = False
                if not exists:
                    findings.append(Finding(
                        "RL015", "error", f'Documented go run target "{token}" does not exist or contains no Go files.',
                        doc, command.line,
                        suggestion="Correct the go run target or add the documented package/files.",
                    ))

    # A human-readable Go version claim is compared with the go.mod language
    # version only when a go.mod exists. This stays a warning because projects
    # may intentionally require a newer toolchain than the language directive.
    metadata = next((value for base in sorted(bases) if (value := _go_mod(root, base))), None)
    if not metadata:
        return findings
    actual, major = metadata
    for match in GO_CLAIM_RE.finditer(text):
        prefix = text[text.rfind("\n", 0, match.start()) + 1:match.start()]
        if re.search(r"\b(?:introduced|added|available|since|appeared|released)(?:\s+in)?\s*$", prefix, re.I):
            continue
        if re.search(r"\b(?:results|benchmarks?|measured|tested)\b.*\b(?:with|using|on)\s*$", prefix, re.I):
            continue
        documented = match.group(1)
        release = re.search(r"\bv(\d+)\s+(?:requires?|supports?|needs?)\s*$", prefix, re.I)
        if major and release and release[1] != major:
            continue
        if actual and _major_minor(documented) != _major_minor(actual):
            findings.append(Finding(
                "RL021", "warning", f'Documented Go version {documented} differs from go.mod directive {actual}.',
                doc, text.count("\n", 0, match.start()) + 1,
                suggestion="Confirm the intended minimum Go version and keep docs/go.mod aligned.",
            ))
            break
    return findings

