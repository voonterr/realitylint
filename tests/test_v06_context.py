from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from realitylint.engine import scan_project


class V06ContextTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name: str, content: str):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def findings(self):
        return scan_project(self.root)

    def test_context_cwd_applies_only_to_next_block(self):
        self.write("README.md", '<!-- realitylint-context {"cwd":"apps/web"} -->\n\n```bash\nnpm run dev\n```\n\n```bash\nnpm run dev\n```\n')
        self.write("apps/web/package.json", '{"scripts":{"dev":"serve"}}')
        findings = [f for f in self.findings() if f.rule == "RL001"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 8)

    def test_context_cwd_is_shared_by_go_and_cargo_rules(self):
        self.write("README.md", '<!-- realitylint-context {"cwd":"services/tool"} -->\n```bash\ngo run .\ncargo run --bin tool\n```\n')
        self.write("services/tool/main.go", "package main")
        self.write("services/tool/Cargo.toml", '[package]\nname="tool"\nversion="0.1.0"\n')
        self.write("services/tool/src/main.rs", "fn main() {}")
        self.assertFalse({"RL015", "RL016", "RL017"} & {f.rule for f in self.findings()})

    def test_compose_file_context_selects_alternative_model(self):
        self.write("README.md", '<!-- realitylint-context {"compose_files":["compose.local.yml"]} -->\n```powershell\ndocker compose up mongodb\n```\n')
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n")
        self.write("compose.local.yml", "services:\n  mongodb:\n    image: mongo\n")
        self.assertNotIn("RL012", {f.rule for f in self.findings()})

    def test_explicit_compose_file_overrides_context(self):
        self.write("README.md", '<!-- realitylint-context {"compose_files":["compose.local.yml"]} -->\n```bash\ndocker compose -f compose.yml up web\n```\n')
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n")
        self.write("compose.local.yml", "services:\n  mongodb:\n    image: mongo\n")
        self.assertFalse({"RL011", "RL012"} & {f.rule for f in self.findings()})

    def test_invalid_context_is_reported_without_using_outside_cwd(self):
        self.write("README.md", '<!-- realitylint-context {"cwd":"../outside"} -->\n```bash\nnpm run dev\n```\n')
        self.assertIn("RL023", {f.rule for f in self.findings()})

    def test_invalid_context_json_is_reported(self):
        self.write("README.md", '<!-- realitylint-context {bad json} -->\n```bash\nnpm run dev\n```\n')
        self.assertIn("RL023", {f.rule for f in self.findings()})

    def test_context_rules_whitelist_does_not_hide_unrelated_findings(self):
        self.write("README.md", '<!-- realitylint-context {"rules":["RL012"]} -->\n```bash\ndocker compose up fake\n```\n\n[Outside](missing.md)\n')
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n    env_file: .env.missing\n")
        rules = {f.rule for f in self.findings()}
        self.assertIn("RL012", rules)
        self.assertIn("RL002", rules)
        self.assertNotIn("RL013", rules)

    def test_multiple_compose_files_merge_services_and_profiles(self):
        self.write("README.md", "```bash\ndocker compose -f deploy/base.yml -f overrides/dev.yml --profile extra up web db\n```\n")
        self.write("deploy/base.yml", "services:\n  web:\n    image: nginx\n    env_file: local.env\n")
        self.write("deploy/local.env", "MODE=dev\n")
        self.write("overrides/dev.yml", "services:\n  db:\n    image: postgres\n    profiles: [extra]\n")
        self.assertFalse({"RL011", "RL012", "RL013", "RL019"} & {f.rule for f in self.findings()})

    def test_multiple_compose_files_preserve_unmodified_service_fields(self):
        self.write("README.md", "```bash\ndocker compose -f first.yml -f second.yml up web\n```\n\nVisit http://localhost:8080\n")
        self.write("first.yml", 'services:\n  web:\n    image: nginx\n    ports: ["8080:80"]\n')
        self.write("second.yml", "services:\n  web:\n    image: nginx:latest\n    ports: [\"8081:81\"]\n")
        self.assertNotIn("RL020", {f.rule for f in self.findings()})

    def test_missing_first_compose_file_is_not_ignored(self):
        self.write("README.md", "```bash\ndocker compose -f missing.yml -f compose.yml up web\n```\n")
        self.write("compose.yml", "services:\n  web:\n    image: nginx\n")
        self.assertIn("RL011", {f.rule for f in self.findings()})

    def test_default_compose_override_is_used(self):
        self.write("README.md", "```bash\ndocker compose up db\n```\n")
        self.write("compose.yaml", "services:\n  web:\n    image: nginx\n")
        self.write("compose.override.yaml", "services:\n  db:\n    image: postgres\n")
        self.assertNotIn("RL012", {f.rule for f in self.findings()})

    def test_workspace_package_selection_uses_member_manifest(self):
        self.write("README.md", "```bash\ncargo run -p tool --bin tool --features foo\n```\n")
        self.write("Cargo.toml", '[workspace]\nmembers=["crates/*"]\n')
        self.write("crates/tool/Cargo.toml", '[package]\nname="tool"\nversion="0.1.0"\n[features]\nfoo=[]\n')
        self.write("crates/tool/src/main.rs", "fn main() {}")
        self.assertFalse({"RL016", "RL017", "RL018"} & {f.rule for f in self.findings()})

    def test_workspace_known_member_still_checks_nonexistent_binary(self):
        self.write("README.md", "```bash\ncargo run --package tool --bin missing\n```\n")
        self.write("Cargo.toml", '[workspace]\nmembers=["crates/tool"]\n')
        self.write("crates/tool/Cargo.toml", '[package]\nname="tool"\nversion="0.1.0"\n')
        self.write("crates/tool/src/main.rs", "fn main() {}")
        self.assertIn("RL017", {f.rule for f in self.findings()})

    def test_manifest_path_selects_nested_package(self):
        self.write("README.md", "```bash\ncargo run --manifest-path crates/tool/Cargo.toml --bin tool\n```\n")
        self.write("crates/tool/Cargo.toml", '[package]\nname="tool"\nversion="0.1.0"\n')
        self.write("crates/tool/src/main.rs", "fn main() {}")
        self.assertFalse({"RL016", "RL017"} & {f.rule for f in self.findings()})


if __name__ == "__main__":
    unittest.main()

