"""Read Git paths and saved CLI help without executing documented commands."""
from pathlib import Path
import os
import re
import shlex
import subprocess

from .models import Finding
from .rules.common import extract_commands, resolve_inside
from .scanner import INLINE_CODE_RE, _mask_and_extract_fences

OPTION = re.compile(r"--[A-Za-z0-9][A-Za-z0-9-]*|-[A-Za-z0-9]")
DECLARATION = re.compile(r"^\s*(-{1,2}[A-Za-z0-9][\w-]*[^\n]*?)(?:\s{2,}|\t|$)")


def changed_paths(root: Path, ref: str) -> set[str]:
    def git(*args: str) -> bytes:
        result = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, timeout=30
        )
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        return result.stdout

    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("--changed-since requires the Git repository root")
    base = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    tracked = git("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", "--diff-filter=ACMT", base, "--")
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", "--")
    return {os.fsdecode(name) for name in (tracked + untracked).split(b"\0") if name}


def load_help(root: Path, specifications: list[str]) -> dict[str, set[str]]:
    snapshots = {}
    for specification in specifications:
        command, separator, filename = specification.partition("=")
        words = tuple(command.split())
        if not separator or not words or any(not re.fullmatch(r"[\w.-]+", word) for word in words):
            raise ValueError("use --help-snapshot 'COMMAND=PATH'")
        path = resolve_inside(root, root, filename)
        if path is None or not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError(f"invalid help snapshot path: {filename}")
        key = " ".join(words)
        if key in snapshots:
            raise ValueError(f"duplicate help snapshot command: {key}")
        options = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            match = DECLARATION.match(line)
            if match:
                for option in re.split(r"[\s,|=/]+", match[1]):
                    if OPTION.fullmatch(option):
                        options.add(option)
        if not options:
            raise ValueError(f"no option declarations found in {filename}")
        snapshots[key] = options
    return snapshots


def scan_flags(root: Path, doc: Path, snapshots: dict[str, set[str]]) -> list[Finding]:
    if not snapshots or doc.stat().st_size > 5 * 1024 * 1024:
        return []
    text = doc.read_text(encoding="utf-8", errors="replace")
    patterns = tuple(r"^\s*" + r"\s+".join(map(re.escape, name.split())) + r"(?=\s|$)" for name in snapshots)
    prose, _ = _mask_and_extract_fences(text)
    commands = [c for c in extract_commands(root, doc, text, patterns) if c.source == "fence"]
    snippets = [(c.text, c.line) for c in commands]
    snippets.extend((m[1], prose.count("\n", 0, m.start()) + 1)
                    for m in INLINE_CODE_RE.finditer(prose))
    prefixes = sorted((name.split() for name in snapshots), key=len, reverse=True)
    findings = []
    for snippet, line in snippets:
        try:
            tokens = shlex.split(snippet, comments=True)
        except ValueError:
            continue
        for prefix in prefixes:
            if tokens[:len(prefix)] != prefix:
                continue
            name = " ".join(prefix)
            for token in tokens[len(prefix):]:
                if token == "--" or not token.startswith("-"):
                    break
                flag = token.partition("=")[0]
                if OPTION.fullmatch(flag) and flag not in snapshots[name]:
                    findings.append(Finding(
                        "RL024", "warning", f'Flag "{flag}" is absent from the saved help for "{name}".',
                        doc.relative_to(root).as_posix(), line,
                        suggestion="Check the flag or refresh the help snapshot.",
                    ))
            break
    return findings
