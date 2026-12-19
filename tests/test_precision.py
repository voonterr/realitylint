"""Regression cases for README examples and corresponding repository claims."""
import tempfile
import unittest
from pathlib import Path

from realitylint.scanner import scan
from realitylint.rules.docker import scan_docker_drift
from realitylint.rules.go import scan_go_drift


class PrecisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def rules(self, text, files=()):
        for name in files:
            (self.root / name).write_text("{}", encoding="utf-8")
        doc = self.root / "README.md"
        doc.write_text(text, encoding="utf-8")
        findings = scan(self.root) + scan_go_drift(self.root, doc) + scan_docker_drift(self.root, doc)
        return [(f.rule, f.line) for f in findings]

    def test_inline_ambiguity(self):
        text = "`async/await` `application/json` `-P/--pcre2` `ctrl-/` `org/tool.vim`\n`src/missing.py`"
        self.assertEqual(self.rules(text), [("RL009", 2)])

    def test_signature_and_link_on_same_line(self):
        self.assertEqual(self.rules("`fn[opt](string, args)` [`API`](gone.md)"), [("RL002", 1)])

    def test_dual_license(self):
        self.assertEqual(self.rules("MIT License", ["LICENSE-MIT", "LICENSE-APACHE"]), [])

    def test_missing_license(self):
        self.assertEqual(self.rules("MIT License"), [("RL008", 1)])

    def test_consumer_install(self):
        text = "`yarn add lib` `pnpm add lib` `bun add lib` `npm i lib`\n`yarn install`"
        self.assertEqual(self.rules(text, ["package-lock.json"]), [("RL004", 2)])

    def test_python_creation_order(self):
        text = "`python main.py`\nCreate a file `main.py` with:\n`uv run python main.py`\n`python other.py`"
        self.assertEqual(self.rules(text), [("RL005", 1), ("RL005", 4)])

    def test_go_creation(self):
        text = "Save as `main.go`\n`go run main.go`\n`go run missing.go`"
        self.assertEqual(self.rules(text), [("RL015", 3)])

    def test_external_directory(self):
        text = "```sh\ncd /usr/ports/example && make install\n```\n`make deploy`"
        self.assertEqual(self.rules(text), [("RL006", 4)])

    def test_generated_application(self):
        text = "Create the app:\n```sh\ntool /tmp/foo && cd /tmp/foo\n```\n```sh\nnpm start\n```\n## Development\n`npm start`"
        self.assertEqual(self.rules(text), [("RL001", 9)])

    def test_console_output(self):
        text = "```console\n$ just build\nmake web\n$ make deploy\n```"
        self.assertEqual(self.rules(text), [("RL006", 4)])

    def test_compose_mention(self):
        self.assertEqual(self.rules("Use `docker compose`.\n`docker compose up`"), [("RL011", 2)])

    def test_go_history(self):
        (self.root / "go.mod").write_text("module demo\ngo 1.22\n")
        self.assertEqual(self.rules("Introduced in Go 1.7\nRequires Go 1.24+"), [("RL021", 2)])

    def test_tutorial_steps_end_at_development(self):
        text = "## Example\nCreate a file `main.py`\n### Run\n`python main.py`\n## Development\n`python main.py`"
        self.assertEqual(self.rules(text), [("RL005", 6)])

    def test_ignored_local_file(self):
        folder = self.root / "data"
        folder.mkdir()
        (folder / ".gitignore").write_text("config.php\n")
        self.assertEqual(self.rules("`data/config.php`\n`data/example.php`"), [("RL009", 2)])

    def test_go_benchmark_and_previous_release(self):
        (self.root / "go.mod").write_text("module example.org/app/v5\ngo 1.24\n")
        text = "Results with Go 1.15.5\nApp v4 requires Go 1.21\nApp v5 requires Go 1.23"
        self.assertEqual(self.rules(text), [("RL021", 3)])

    def test_go_save_example(self):
        self.assertEqual(self.rules("Save the code above as `demo.go`\n`go run demo.go`"), [])

    def test_editor_arguments(self):
        self.assertEqual(self.rules("`vim first.py second.py`\n`py second.py`"), [("RL005", 2)])

    def test_make_other_source_tree(self):
        text = "Compare [another source tree](https://example.org)\n(after running `make prepare`)\n\n## Build\n`make build`"
        self.assertEqual(self.rules(text), [("RL006", 5)])

    def test_console_output_multiple_rules(self):
        text = "```console\n$ echo commands\ngo run main.go\ndocker compose up\n$ go run app.go\n```"
        self.assertEqual(self.rules(text), [("RL015", 5)])

    def test_explicit_repository_install(self):
        self.assertEqual(self.rules("`npm install --frozen-lockfile`", ["yarn.lock"]), [("RL004", 1)])

    def test_section_does_not_hide_unrelated_link(self):
        text = "Create a file `main.py`.\nRun `python main.py`. See [docs](missing.md)."
        self.assertEqual(self.rules(text), [("RL002", 2)])

    def test_explicit_file_location(self):
        self.assertEqual(self.rules("Config lives at `custom/settings.ini`."), [("RL009", 1)])
