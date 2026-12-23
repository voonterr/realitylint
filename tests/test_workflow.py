import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from realitylint.cli import main
from realitylint.rules.catalog import RULES


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.write("README.md", "[bad](missing.md)\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = main([str(self.root), *args])
        return code, out.getvalue(), err.getvalue()

    def test_sarif_links_and_columns(self):
        code, out, _ = self.invoke("--format", "sarif", "--fail-on", "never")
        self.assertEqual(code, 0)
        run = json.loads(out)["runs"][0]
        self.assertEqual(run["results"][0]["locations"][0]["physicalLocation"]["region"],
                         {"startLine": 1, "startColumn": 5, "endColumn": 17})
        self.assertTrue(run["tool"]["driver"]["rules"][0]["helpUri"].endswith("#rl002"))

    def test_help_snapshot_uses_longest_command(self):
        self.write("README.md", "`tool serve --known --typo=value -- --literal`\n")
        self.write("tool.txt", "Options:\n  --root  Set root\n")
        self.write("serve.txt", "Options:\n  -k, --known  Use known mode\n")
        code, out, _ = self.invoke("--help-snapshot", "tool=tool.txt",
                                   "--help-snapshot", "tool serve=serve.txt", "--format", "json")
        self.assertEqual(code, 0)
        findings = json.loads(out)["findings"]
        self.assertEqual([f["rule"] for f in findings], ["RL024"])
        self.assertIn("--typo", findings[0]["message"])

    def test_invalid_snapshot_fails(self):
        self.assertEqual(self.invoke("--help-snapshot", "tool=missing.txt")[0], 2)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_changed_docs(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        git("init")
        git("add", "README.md")
        git("-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
            "commit", "-m", "Initial")
        options = ("--changed-since", "HEAD", "--format", "json", "--fail-on", "never")
        self.assertEqual(json.loads(self.invoke(*options)[1])["findings"], [])
        self.write("docs/new space.md", "[bad](absent.md)\n")
        self.write("docs/excluded.md", "[bad](absent.md)\n")
        self.write(".realitylint.toml", '[realitylint]\nexclude = ["docs/excluded.md"]\n')
        self.assertEqual([f["file"] for f in json.loads(self.invoke(*options)[1])["findings"]],
                         ["docs/new space.md"])
        self.assertEqual(self.invoke("--changed-since=--not-a-ref")[0], 2)

    def test_prune_preserves_only_existing_occurrences(self):
        path = self.root / "custom.json"
        options = ("--baseline", path.name)
        self.assertEqual(self.invoke(*options, "--refresh-baseline")[0], 0)
        data = json.loads(path.read_text())
        data["fingerprints"] += [data["fingerprints"][0], "stale"]
        path.write_text(json.dumps(data))
        self.write("README.md", "[bad](missing.md)\n[other](new.md)\n")
        self.assertEqual(self.invoke(*options, "--prune-baseline")[0], 0)
        self.assertEqual(len(json.loads(path.read_text())["fingerprints"]), 1)
        self.assertEqual(self.invoke(*options)[0], 1)
        self.assertEqual(self.invoke(*options, "--refresh-baseline")[0], 0)
        self.assertEqual(self.invoke(*options)[0], 0)

    def test_invalid_baseline_is_preserved(self):
        self.write(".realitylint-baseline.json", "{")
        self.assertEqual(self.invoke("--prune-baseline")[0], 2)
        self.assertEqual((self.root / ".realitylint-baseline.json").read_text(), "{")

    def test_rule_documentation_is_complete(self):
        docs = (Path(__file__).resolve().parents[1] / "docs/rules.md").read_text(encoding="utf-8")
        for rule in RULES:
            self.assertIn(f"## {rule}\n", docs)
