"""Verify explicit local build and deployment references in documentation."""
from itertools import islice
import json
from pathlib import Path
import re
import shlex
import xml.etree.ElementTree as ET

import yaml

from .common import resolve_inside
from .docker import _LimitedSafeLoader

TOOLS = {
    "mvn": "RL025", "mvnw": "RL025", "gradle": "RL025", "gradlew": "RL025",
    "composer": "RL026", "dotnet": "RL027", "bundle": "RL028",
    "docker": "RL029", "gh": "RL030", "kubectl": "RL031",
}
COMMAND_PATTERN = r"^(?:BUNDLE_GEMFILE=\S+\s+)?(?:\.[\\/])?(?:" + "|".join(TOOLS) + r")(?:\.cmd|\.bat|\.exe)?(?=\s|$)"
PROJECT_SUFFIXES = {".sln", ".slnx", ".csproj", ".fsproj", ".vbproj"}
FILE_LIMIT = 1024 * 1024


def _options(args: list[str], names: set[str]) -> list[str]:
    values = []
    for index, arg in enumerate(args):
        if arg == "--":
            break
        name, equals, attached = arg.partition("=")
        if name in names:
            if equals:
                values.append(attached)
            elif index + 1 < len(args) and not args[index + 1].startswith("-"):
                values.append(args[index + 1])
    return values


def _literal_path(root: Path, base: Path, token: str) -> Path | None:
    if token in {"", "-"} or re.search(r"[$~<>:*?{}\[\]@%|]", token):
        return None
    return resolve_inside(root, base, token)


def _content(path: Path) -> str | None:
    try:
        if path.stat().st_size <= FILE_LIMIT:
            return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        pass
    return None


def _manifest_problem(kind: str, text: str) -> str | None:
    if kind == "Maven POM":
        if re.search(r"<!DOCTYPE", text, re.I):
            return None
        try:
            if ET.fromstring(text).tag.rsplit("}", 1)[-1] == "project":
                return None
        except ET.ParseError:
            pass
        return "expected a Maven project XML document"
    if kind == "Dockerfile":
        for line in text.splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                if not re.match(r"^\s*(?:ARG|FROM)\s+\S", line, re.I):
                    return "expected ARG or FROM as the first instruction"
                return None
        return "no build instructions"
    if kind in {"workflow", "Kubernetes manifest"}:
        # Helm templates are processed by Helm before they can be parsed as YAML.
        if kind == "Kubernetes manifest" and "{{" in text:
            return None
        try:
            docs = list(islice(yaml.load_all(text, Loader=_LimitedSafeLoader), 65))
        except (yaml.YAMLError, RecursionError, ValueError):
            return "invalid or unsupported YAML"
        if len(docs) > 64:
            return None
        docs = [doc for doc in docs if doc is not None]
        if kind == "workflow":
            if len(docs) != 1 or not isinstance(docs[0], dict) or not isinstance(docs[0].get("jobs"), dict) or not docs[0]["jobs"]:
                return "expected a workflow with a jobs mapping"
        elif not docs or any(
            not isinstance(doc, dict) or not all(isinstance(doc.get(key), str) and doc[key] for key in ("apiVersion", "kind"))
            for doc in docs
        ):
            return "expected apiVersion and kind in each resource"
    return None


def verify_command(root: Path, base: Path, command: str) -> list[tuple[str, str]]:
    if re.match(COMMAND_PATTERN, command) is None:
        return []
    try:
        shell = shlex.shlex(command, posix=True)
        shell.whitespace_split = True
        shell.escape = ""
        words = list(shell)
    except ValueError:
        return []
    if not words or any(word in {"|", "||", "&", "&&", "<", ">", ">>", ";"} for word in words):
        return []
    gemfile = None
    if words[0].startswith("BUNDLE_GEMFILE="):
        gemfile = words.pop(0).partition("=")[2]
    tool = re.sub(r"\.(?:cmd|bat|exe)$", "", words[0].replace("\\", "/").rsplit("/", 1)[-1])
    args = words[1:]
    if tool not in TOOLS or not args or any(arg in {"--help", "-h", "--version"} for arg in args):
        return []
    if gemfile is not None and tool != "bundle":
        return []
    rule = TOOLS[tool]
    findings = []

    def check(token: str, kind: str, *, directory: bool = False) -> Path | None:
        path = _literal_path(root, base, token)
        if path is None:
            return None
        if directory and path.is_dir():
            return path
        if not path.is_file():
            findings.append((rule, f'Documented {kind} "{token}" does not exist in the checkout.'))
        elif kind in {"Maven POM", "Dockerfile", "workflow", "Kubernetes manifest"} and (
            (content := _content(path)) is not None and (problem := _manifest_problem(kind, content))
        ):
            findings.append((rule, f'Documented {kind} "{token}" has a problem: {problem}.'))
        return path

    if tool in {"mvn", "mvnw"}:
        files = _options(args, {"-f", "--file"})
        if not files and tool == "mvnw" and (base / words[0]).is_file():
            files = ["pom.xml"]
        for token in files:
            path = _literal_path(root, base, token)
            if path is not None and path.is_dir():
                token = token.rstrip("/") + "/pom.xml"
            check(token, "Maven POM")
    elif tool in {"gradle", "gradlew"}:
        files = _options(args, {"-b", "--build-file"})
        for token in files:
            check(token, "Gradle build file")
        if not files:
            for token in _options(args, {"-p", "--project-dir"}):
                path = _literal_path(root, base, token)
                if path is not None and not any(
                    (candidate := resolve_inside(root, path, name)) is not None and candidate.is_file()
                    for name in ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts")
                ):
                    findings.append((rule, f'Documented Gradle project "{token}" has no build or settings file.'))
    elif tool == "composer" and args[0] in {"validate", "run-script", "run"}:
        if any(arg == "-d" or arg.startswith(("-d", "--working-dir")) for arg in args[1:]):
            return findings
        if args[0] == "validate" and len(args) > 1 and args[1].endswith(".json"):
            path = check(args[1], "Composer manifest")
        else:
            path = _literal_path(root, base, "composer.json")
            if path is not None and not path.is_file():
                return findings
        if path is not None and path.is_file() and (content := _content(path)) is not None:
            try:
                data = json.loads(content)
            except (ValueError, RecursionError):
                data = None
            if not isinstance(data, dict):
                findings.append((rule, "The documented Composer command requires a JSON object in its manifest."))
            elif args[0] in {"run-script", "run"} and len(args) > 1 and re.fullmatch(r"[\w:-]+", args[1]):
                scripts = data.get("scripts", {})
                if not isinstance(scripts, dict) or args[1] not in scripts:
                    findings.append((rule, f'Documented Composer script "{args[1]}" is absent from composer.json.'))
    elif tool == "dotnet" and args[0] in {"build", "test", "restore", "pack", "publish", "run"}:
        tokens = _options(args, {"--project"}) if args[0] == "run" else args[1:2]
        for token in tokens:
            if Path(token).suffix.lower() in PROJECT_SUFFIXES and not token.startswith("-"):
                check(token, ".NET project or solution")
    elif tool == "bundle" and args[0] in {"check", "install", "exec", "lock"}:
        files = _options(args, {"--gemfile"})
        if files or gemfile is not None:
            check(files[-1] if files else gemfile, "Bundler Gemfile")
    elif tool == "docker" and (args[0] == "build" or args[:2] == ["buildx", "build"]):
        if _literal_path(root, base, args[-1]) is not None:
            for token in _options(args, {"-f", "--file"}):
                check(token, "Dockerfile")
    elif tool == "gh" and len(args) >= 3 and args[:2] in (["workflow", "run"], ["workflow", "view"]):
        if not any(arg == "-R" or arg.startswith(("-R", "--repo", "--ref")) for arg in args[3:]) and re.fullmatch(r"[\w.-]+\.ya?ml", args[2]):
            base = root
            check(".github/workflows/" + args[2], "workflow")
    elif tool == "kubectl" and args[0] in {"apply", "create", "delete", "replace", "diff"}:
        for token in _options(args, {"-f", "--filename"}):
            if "," not in token:
                check(token, "Kubernetes manifest", directory=True)
    return findings
