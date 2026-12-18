"""A local declarative context for the next Markdown shell fence."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .rules.catalog import RULES

_CONTEXT_RE = re.compile(r"^\s*<!--\s*realitylint-context\s+(.+?)\s*-->\s*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\n]*)$")
_SHELL_LANGS = {"", "bash", "sh", "shell", "shell-session", "console", "zsh", "fish", "powershell", "pwsh"}


@dataclass(frozen=True)
class SnippetContext:
    cwd: Path
    compose_files: tuple[Path, ...] = ()
    rules: frozenset[str] | None = None
    valid: bool = True

    def allows(self, rule: str) -> bool:
        return self.valid and (self.rules is None or rule in self.rules)


def _path(root: Path, base: Path, value: object) -> Path:
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 or c in "*?{}[]" for c in value):
        raise ValueError("paths must be nonempty literal relative paths")
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", value):
        raise ValueError("absolute paths are not allowed")
    path = (base / value.replace("\\", "/")).resolve(strict=False)
    if not path.is_relative_to(root):
        raise ValueError("path escapes the repository")
    return path


def _parse(root: Path, raw: str) -> SnippetContext:
    if len(raw) > 8192:
        raise ValueError("context exceeds 8 KiB")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or set(obj) - {"cwd", "compose_files", "rules"}:
        raise ValueError("expected an object with cwd, compose_files and/or rules")
    cwd = _path(root, root, obj.get("cwd", "."))
    if not cwd.is_dir():
        raise ValueError("cwd is not an existing directory")
    files = obj.get("compose_files", [])
    if not isinstance(files, list) or len(files) > 16:
        raise ValueError("compose_files must be an array of at most 16 paths")
    compose_files = tuple(_path(root, cwd, name) for name in files)
    rules = obj.get("rules")
    if rules is not None and (
        not isinstance(rules, list) or not rules
        or any(not isinstance(rule, str) or rule not in RULES or rule == "RL023" for rule in rules)
    ):
        raise ValueError("rules must be a nonempty array of known rule IDs")
    return SnippetContext(cwd, compose_files, frozenset(rules) if rules else None)


def snippet_contexts(root: Path, text: str) -> tuple[dict[int, SnippetContext], list[tuple[int, str]]]:
    """Map shell-fence opening/body lines to one-shot context; report malformed directives."""
    root = root.resolve(strict=False)
    contexts: dict[int, SnippetContext] = {}
    errors: list[tuple[int, str]] = []
    pending: tuple[int, SnippetContext] | None = None
    fence: str | None = None
    active: SnippetContext | None = None
    for line, content in enumerate(text.splitlines(), 1):
        if fence is not None:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}\s*", content):
                fence = None
                active = None
            elif active is not None:
                contexts[line] = active
            continue
        match = _FENCE_RE.match(content)
        if match:
            fence = match.group(1)
            info = match.group(2).strip()
            lang = info.split(None, 1)[0].lower() if info else ""
            if pending is not None:
                if lang in _SHELL_LANGS:
                    active = pending[1]
                    contexts[line] = active
                else:
                    errors.append((pending[0], "context must precede a shell code fence"))
                pending = None
            continue
        directive = _CONTEXT_RE.match(content)
        if directive:
            if pending:
                errors.append((pending[0], "context must precede one shell code fence"))
            try:
                pending = (line, _parse(root, directive.group(1)))
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append((line, str(exc)))
                pending = (line, SnippetContext(root, valid=False))
        elif content.strip() and pending:
            errors.append((pending[0], "context must precede one shell code fence"))
            pending = None
    if pending:
        errors.append((pending[0], "context must precede one shell code fence"))
    return contexts, errors

