import tempfile
import unittest
from pathlib import Path

from realitylint.engine import scan_project


class EcosystemTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def verify(self, cases, files, expected):
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        (self.root / "README.md").write_text(
            "".join(f"{chr(96)}{case}{chr(96)}\n" for case in cases), encoding="utf-8"
        )
        self.assertEqual([(f.rule, f.line, f.severity) for f in scan_project(self.root)],
                         [(rule, line, "warning") for rule, line in expected])

    def test_java(self):
        self.verify(["mvn -f java test", "mvn --file=wrong.xml verify", "gradle -p gr test",
                     "gradle -p missing build", "mvn -f invalid.xml test"],
                    {"java/pom.xml": "<project/>", "gr/settings.gradle.kts": "", "invalid.xml": "<other/>"},
                    [("RL025", 2), ("RL025", 4), ("RL025", 5)])

    def test_composer(self):
        self.verify(["composer run lint", "composer run-script missing", "composer validate invalid.json",
                     "composer validate composer.json", "composer run-script remote --working-dir other"],
                    {"composer.json": '{"scripts":{"lint":"php lint.php"}}', "invalid.json": "{"},
                    [("RL026", 2), ("RL026", 3)])

    def test_dotnet(self):
        self.verify(["dotnet build app.csproj", "dotnet run --project=wrong.csproj", "dotnet test root.sln",
                     "echo dotnet build bogus.csproj"], {"app.csproj": "<Project/>"},
                    [("RL027", 2), ("RL027", 3)])

    def test_bundler(self):
        self.verify(["bundle check --gemfile Gemfile.dev", "BUNDLE_GEMFILE=Gemfile.test bundle check",
                     "bundle install"], {"Gemfile.dev": ""}, [("RL028", 2)])

    def test_docker(self):
        self.verify(["docker build -f Dockerfile .", "docker buildx build --file=broken.Dockerfile .",
                     "docker build -f remote.Dockerfile https://example.com/repo.git", "docker build -f - ."],
                    {"Dockerfile": "# comment\nARG BASE=alpine\nFROM alpine\n", "broken.Dockerfile": "RUN cd /\n"},
                    [("RL029", 2)])

    def test_actions(self):
        self.verify(["gh workflow run ci.yml", "gh workflow view invalid.yml", "gh workflow run missing.yml",
                     "gh workflow run other.yml --repo org/repo", "gh workflow view old.yml --ref old"],
                    {".github/workflows/ci.yml": "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n",
                     ".github/workflows/invalid.yml": "name: Empty\n"}, [("RL030", 2), ("RL030", 3)])

    def test_kubernetes(self):
        self.verify(["kubectl apply -f resources/app.yaml", "kubectl apply --filename=invalid.yaml",
                     "kubectl apply -f resources", "kubectl apply -f missing.yaml", "kubectl apply -f $FILE",
                     "kubectl apply -f ../outside.yaml", "kubectl apply -f https://example.org/app.yaml"],
                    {"resources/app.yaml": "apiVersion: v1\nkind: Service\n---\napiVersion: apps/v1\nkind: Deployment\n",
                     "invalid.yaml": "data: test\n"}, [("RL031", 2), ("RL031", 4)])

    def test_command_context_and_non_shell_fences(self):
        (self.root / "app").mkdir()
        (self.root / "app/app.csproj").write_text("<Project/>")
        (self.root / ".realitylint.toml").write_text('[severity]\nRL027 = "error"\n')
        (self.root / "README.md").write_text(
            "~~~text\n dotnet build fake.csproj\n~~~\n~~~sh\ncd app\ndotnet build app.csproj\n"
            "dotnet build missing.csproj\n~~~\n", encoding="utf-8"
        )
        self.assertEqual([(f.rule, f.line, f.severity) for f in scan_project(self.root)], [("RL027", 7, "error")])
