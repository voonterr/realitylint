from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from realitylint.cli import main
from realitylint.engine import scan_project


class V051RegressionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name: str, text: str) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args: str) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([str(self.root), *args])
        return code, output.getvalue()

    def test_baseline_does_not_hide_new_duplicate_finding(self):
        self.write("README.md", "[Old](missing.md)\n")
        self.assertEqual(self.cli("--write-baseline")[0], 0)
        self.write("README.md", "[Old](missing.md)\n[New](missing.md)\n")
        code, output = self.cli("--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(output)["findings"]), 1)

    def test_baseline_remembers_existing_duplicate_count(self):
        self.write("README.md", "[First](missing.md)\n[Second](missing.md)\n")
        self.assertEqual(self.cli("--write-baseline")[0], 0)
        self.assertEqual(self.cli()[0], 0)
        self.write("README.md", "[First](missing.md)\n[Second](missing.md)\n[Third](missing.md)\n")
        code, output = self.cli("--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(output)["findings"]), 1)

    def test_action_summary_respects_auto_baseline(self):
        self.write("README.md", "[Old](missing.md)\n")
        self.assertEqual(self.cli("--write-baseline")[0], 0)
        summary = self.root / "summary.md"
        action = Path(__file__).resolve().parents[1] / "scripts" / "action.py"
        env = dict(os.environ, GITHUB_STEP_SUMMARY=str(summary), PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(action), str(self.root)],
            capture_output=True, text=True, encoding="utf-8", env=env, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("::error", proc.stdout)
        self.assertIn("No verifiable documentation drift found.", summary.read_text(encoding="utf-8"))

    def test_optional_docker_env_file_is_not_required(self):
        self.write("README.md", "```bash\ndocker compose up web\n```\n")
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n    env_file:\n      - path: .env.local\n        required: false\n")
        self.assertNotIn("RL013", {f.rule for f in scan_project(self.root)})

    def test_required_docker_env_file_is_still_checked(self):
        self.write("README.md", "```bash\ndocker compose up web\n```\n")
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n    env_file:\n      - path: .env.local\n        required: true\n")
        self.assertIn("RL013", {f.rule for f in scan_project(self.root)})

    def test_go_program_arguments_are_not_targets(self):
        self.write("README.md", "```bash\ngo run . ./config.json\n```\n")
        self.write("go.mod", "module example.com/demo\ngo 1.22\n")
        self.write("main.go", "package main\nfunc main() {}\n")
        self.write("config.json", "{}")
        self.assertNotIn("RL015", {f.rule for f in scan_project(self.root)})

    def test_go_multiple_source_files_are_checked(self):
        self.write("README.md", "```bash\ngo run main.go missing.go ./config.json\n```\n")
        self.write("main.go", "package main\nfunc main() {}\n")
        findings = [f for f in scan_project(self.root) if f.rule == "RL015"]
        self.assertEqual(len(findings), 1)
        self.assertIn("missing.go", findings[0].message)

    def test_go_value_flag_does_not_hide_missing_target(self):
        self.write("README.md", "```bash\ngo run -tags debug ./missing\n```\n")
        self.assertIn("RL015", {f.rule for f in scan_project(self.root)})

    def test_rust_automatic_binary_is_recognized(self):
        self.write("README.md", "```bash\ncargo run --bin tool\n```\n")
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\nedition="2021"\n')
        self.write("src/bin/tool.rs", "fn main() {}")
        self.assertNotIn("RL017", {f.rule for f in scan_project(self.root)})

    def test_rust_automatic_binary_when_disabled_is_not_recognized(self):
        self.write("README.md", "```bash\ncargo run --bin tool\n```\n")
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\nautobins=false\n')
        self.write("src/bin/tool.rs", "fn main() {}")
        self.assertIn("RL017", {f.rule for f in scan_project(self.root)})

    def test_rust_nested_automatic_binary_is_recognized(self):
        self.write("README.md", "```bash\ncargo run --bin tool\n```\n")
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\nedition="2021"\n')
        self.write("src/bin/tool/main.rs", "fn main() {}")
        self.assertNotIn("RL017", {f.rule for f in scan_project(self.root)})

    def test_rust_quoted_feature_list_is_recognized(self):
        self.write("README.md", '```bash\ncargo build --features "feat1 feat2"\n```\n')
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\n[features]\nfeat1=[]\nfeat2=[]\n')
        self.assertNotIn("RL018", {f.rule for f in scan_project(self.root)})

    def test_rust_missing_quoted_feature_is_reported(self):
        self.write("README.md", '```bash\ncargo build --features="feat1, missing"\n```\n')
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\n[features]\nfeat1=[]\n')
        findings = [f for f in scan_project(self.root) if f.rule == "RL018"]
        self.assertEqual(len(findings), 1)
        self.assertIn('"missing"', findings[0].message)

    def test_rust_flags_after_argument_separator_are_not_cargo_features(self):
        self.write("README.md", "```bash\ncargo run -- --features external\n```\n")
        self.write("Cargo.toml", '[package]\nname="app"\nversion="0.1.0"\n')
        self.assertNotIn("RL018", {f.rule for f in scan_project(self.root)})


if __name__ == "__main__":
    unittest.main()

