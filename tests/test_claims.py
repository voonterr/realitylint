"""Paired non-claims and broken repository claims. Assert exact rules and lines."""
import tempfile
import unittest
from pathlib import Path

from realitylint.scanner import scan
from realitylint.rules.docker import scan_docker_drift
from realitylint.rules.go import scan_go_drift
from realitylint.rules.rust import scan_rust_drift


class ClaimTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.doc = self.root / "README.md"

    def check(self, text, expected, files=None):
        for name, body in (files or {}).items():
            (self.root / name).write_text(body, encoding="utf8")
        self.doc.write_text(text, encoding="utf8")
        findings = scan(self.root)
        for rule in (scan_go_drift, scan_rust_drift, scan_docker_drift):
            findings.extend(rule(self.root, self.doc))
        self.assertCountEqual([(f.rule, f.line) for f in findings], expected)

    def test_make_arguments_and_help(self):
        self.check("```sh\nPlease make sure it works\nmake PREFIX=/tmp\nsudo make deploy\n```", [("RL006", 4)])

    def test_generated_makefile(self):
        self.check("`make install`", [], {"Makefile.am": "bin_PROGRAMS = cli", "configure.ac": ""})

    def test_real_makefile_beats_template(self):
        self.check("`make wrong`", [("RL006", 1)], {"Makefile.in": "", "Makefile": "build:\n"})

    def test_benchmarks_are_data(self):
        self.check("`bench 'make clean'`\n`bench 'python task.py'`\n`make clean`\n`python task.py`",
                   [("RL006", 3), ("RL005", 4)])

    def test_python_example_is_scoped(self):
        self.check("## A simple example\n```python\nprint(1)\n```\n`python demo.py`\n## Build\n`python demo.py`",
                   [("RL005", 7)])

    def test_python_wrappers(self):
        self.check("`dotenv run -- python foo.py`\n`uv run python scripts/real.py`", [("RL005", 2)])

    def test_consumer_app(self):
        self.check("In your app (`npm start`, in this example)\n## Development\n`npm start`",
                   [("RL001", 3)], {"package.json": "{}"})

    def test_package_operations(self):
        self.check("`deno add npm:lib`\n`npm link`\n`npm test`\n`npm ci`", [("RL004", 4)],
                   {"pnpm-lock.yaml": "", "package.json": '{"scripts":{"test":"node test.js"}}'})

    def test_british_license(self):
        self.check("MIT license", [], {"LICENCE-MIT": ""})

    def test_generic_license_unrelated(self):
        self.check("MIT license", [("RL008", 1)], {"LICENCE-NOTES": ""})

    def test_go_history_then_requirement(self):
        self.check("Go 1.8 added support.\nFeature (Go 1.22+).\nRequires Go 1.24+.",
                   [("RL021", 3)], {"go.mod": "module sample\ngo 1.23\n"})

    def test_previous_releases(self):
        self.check("From 0.6.1 onward, Go 1.12+ is required.\nMinimum Go 1.20",
                   [("RL021", 2)], {"go.mod": "module sample\ngo 1.23\n"})

    def test_rust_examples_and_feature_dates(self):
        self.check("For example, crate 1.0 requires Rust 1.20.\nSince Rust 1.70.0.\nRequires Rust 1.81.",
                   [("RL022", 3)], {"Cargo.toml": '[package]\nname="app"\nrust-version="1.80"\n'})

    def test_explicit_version_in_requirements(self):
        self.check("## Prerequisites\n- Go 1.25+\n- Rust 1.79+", [("RL021", 2), ("RL022", 3)],
                   {"go.mod": "module sample\ngo 1.23\n", "Cargo.toml": '[package]\nname="app"\nrust-version="1.80"\n'})

    def test_docker_hypothetical(self):
        self.check("Maybe a service is down. I could try `docker compose logs myservice`.\nRun `docker compose up myservice`.",
                   [("RL012", 2)], {"compose.yaml": "services:\n  web:\n    image: test\n"})

    def test_wrapped_version_examples(self):
        text = ("For example, if version 1.0 requires\nRust 1.20, it will also require Rust\n"
                "1.20 or newer.\n\nThis feature requires a nightly\ncompiler with Rust 1.72 or newer.\n\n"
                "This project requires\nRust 1.81.")
        self.check(text, [("RL022", 9)], {"Cargo.toml": '[package]\nname="app"\nrust-version="1.80"\n'})

    def test_repo_example_file(self):
        self.check("## Examples\nRun `python shipped.py` from this repository.", [("RL005", 2)])

    def test_python_quoted_target(self):
        self.check("`python 'scripts/not_here.py'`", [("RL005", 1)])

    def test_explicit_cwd_and_external_example(self):
        self.check("Run `python scripts/serve.py`.\nRun `make -C src test`.",
                   [("RL005", 1), ("RL006", 2)])

    def test_go_requirement_in_markdown(self):
        self.check("## Requirements\n- **Go 1.24**", [("RL021", 2)], {"go.mod":"module demo\ngo 1.22\n"})

    def test_embedded_example_then_real_make(self):
        self.check("```console\n$ echo 'make clean'\nmake clean\n$ make clean\n```", [("RL006", 4)])

    def test_alternative_installation_versions(self):
        text = "### Go version < 1.18\n`go get org/tool`\n### Go 1.18+\n`go install org/tool`\n## Build (requires Go 1.23+)"
        self.check(text, [("RL021", 5)], {"go.mod":"module demo\ngo 1.22\n"})

    def test_real_build_requirement(self):
        self.check("### Build (requires Go 1.21+)", [("RL021", 1)], {"go.mod":"module demo\ngo 1.25\n"})

    def test_version_heading_in_requirements(self):
        self.check("## Requirements\n### Go 1.21+", [("RL021", 2)], {"go.mod":"module demo\ngo 1.25\n"})

    def test_command_is_not_make_output(self):
        self.check("```sh\nmake test\n```", [("RL006", 2)], {"Makefile": "build:\n"})

    def test_placeholder_is_not_always_an_example(self):
        self.check("Start `docker compose up myservice`.", [("RL012", 1)],
                   {"compose.yaml": "services:\n  web:\n    image: test\n"})

    def test_platform_qualifier_is_not_project_requirement(self):
        text = "For the hosted runtime (Go 1.11 and above), skip this.\nGo 1.21 or higher is required."
        self.check(text, [("RL021", 2)], {"go.mod":"module demo\ngo 1.25\n"})

    def test_install_from_source(self):
        self.check("If you have Rust 1.56 or higher, install from source.", [("RL022", 1)],
                   {"Cargo.toml": '[package]\nname="app"\nrust-version="1.80"\n'})

    def test_inline_environment_requirement(self):
        self.check("Install the Go toolchain (Go 1.18 or higher is required).", [("RL021", 1)],
                   {"go.mod":"module demo\ngo 1.25\n"})

    def test_scoped_directory_and_dedent(self):
        ui = self.root / "ui"
        ui.mkdir()
        (ui / "package.json").write_text('{"scripts":{"build":"vite"}}')
        text = "1. In the `ui` folder:\n    1. Run `npm run build`.\n\n    2. Run `npm run gone`.\n2. Run `npm run build`."
        self.check(text, [("RL001", 4), ("RL001", 5)])

    def test_nonexistent_directory_does_not_hide_error(self):
        self.check("In the `missing` directory:\n  Run `npm start`.", [("RL001", 2)])

    def test_directory_cannot_escape_repository(self):
        self.check("In the `../` directory:\n  Run `npm run absent`.", [("RL001", 2)])
