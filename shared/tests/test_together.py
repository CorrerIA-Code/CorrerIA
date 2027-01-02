"""A trava do que muda junto (tools/together.py): versão, teste, manual, imagem e a Conferência final."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
spec = importlib.util.spec_from_file_location("together", TOOLS / "together.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

MANIFEST = {"files": {"python": {"pdf.py": ["gerencia", "correria"]}, "web/parts": {"about.js": ["odisseia"]}}}
SCREEN = "apps/gerencia/web/screens/pay.js"
TEST, TOPIC, IMAGE = "apps/gerencia/tests/test_pay.py", "docs/topics/gerencia/pay.md", "apps/gerencia/docs/pagar.webp"


def missing(*files, reasons=(), bumped=("gerencia",)):
    return T.missing(files, dict.fromkeys(reasons, "o motivo"), set(bumped), MANIFEST)


class WhatIsMissing(unittest.TestCase):
    def test_a_screen_with_everything_passes(self):
        self.assertEqual(missing(SCREEN, TEST, TOPIC, IMAGE), [])
        self.assertEqual(missing(SCREEN, TEST, "docs/topics/common/ai.md", IMAGE), [], "o assunto que é de vários também vale")

    def test_each_one_forgotten_is_named(self):
        self.assertEqual(missing(SCREEN, TEST, TOPIC, IMAGE, bumped=()), ["gerencia: o código mudou e a versão do config.yaml não subiu"])
        self.assertEqual(missing(SCREEN, TOPIC, IMAGE), ["gerencia: o código mudou sem nenhum teste junto"])
        self.assertEqual(missing(SCREEN, TEST, IMAGE), ["gerencia: a tela mudou e o manual não (docs/topics/gerencia)"])
        self.assertEqual(len(missing(SCREEN, TEST, TOPIC)), 1)
        self.assertIn("imagem", missing(SCREEN, TEST, TOPIC)[0])

    def test_a_test_or_topic_of_another_app_does_not_count(self):
        self.assertEqual(len(missing(SCREEN, "apps/economia/tests/test_x.py", "docs/topics/economia/x.md", "apps/economia/docs/x.webp")), 3)

    def test_the_written_reason_frees_only_its_own(self):
        self.assertEqual(missing(SCREEN, TEST, reasons=("manual", "imagem")), [])
        self.assertEqual(len(missing(SCREEN, reasons=("manual", "imagem"))), 1)

    def test_the_server_asks_no_manual(self):
        self.assertEqual(missing("apps/gerencia/app/services/pay.py", TEST), [])

    def test_shared_reaches_every_app_that_uses_it(self):
        self.assertEqual([x.split(":")[0] for x in missing("shared/python/pdf.py", "shared/tests/test_pdf.py")], ["correria"], "o gerencia já subiu")
        self.assertEqual(missing("shared/web/parts/about.js", "shared/tests/test_x.py", bumped=("odisseia",)), [])
        self.assertEqual(missing("shared/web/parts/about.js", bumped=("odisseia",)), ["shared/: o código mudou sem nenhum teste junto"])

    def test_the_image_and_the_card_ask_a_version(self):
        """A base nova que o Dependabot põe no Dockerfile ficava parada até a próxima versão do módulo, sem ninguém saber."""
        for name in ("Dockerfile", "Dockerfile.amd64", "apparmor.txt", "config.yaml"):
            self.assertEqual([x.split(":")[0] for x in missing(f"apps/economia/{name}")], ["economia"], name)
            self.assertEqual(missing(f"apps/economia/{name}", bumped=("economia",)), [], name)
            self.assertEqual(missing(f"apps/economia/{name}", reasons=("versão",)), [], name)
        self.assertEqual(missing("apps/gerencia/app/x.py", TEST, "apps/gerencia/Dockerfile", bumped=()), ["gerencia: o código mudou e a versão do config.yaml não subiu"], "uma vez só")
        self.assertEqual(missing("apps/economia/DOCS.md", "apps/economia/icon.png"), [])

    def test_an_extra(self):
        code = "extras/mcp-brasil/server.py"
        self.assertEqual(missing(code), ["mcp-brasil: o código mudou e a versão do config.yaml não subiu", "mcp-brasil: o código mudou sem nenhum teste junto"])
        self.assertEqual(missing(code, "extras/mcp-brasil/tests/test_server.py", bumped=("mcp-brasil",)), [])
        self.assertEqual(len(missing("extras/mcp-brasil/requirements.txt")), 1, "um pacote novo muda a imagem")
        self.assertEqual(missing("extras/mcp-brasil/DOCS.md", "extras/mcp-brasil/icon.png", "extras/mcp-brasil/tools/make_logo.py", "extras/mcp-brasil/tests/test_card.py"), [])

    def test_docs_and_tests_alone_ask_nothing(self):
        self.assertEqual(missing(TEST, TOPIC, IMAGE, "README.md", bumped=()), [])

    def test_the_reason_needs_words(self):
        self.assertEqual([m[1] for m in T.REASON.finditer("Título\n\nSem teste: ok\nSem manual: só o nome de uma função")], ["manual"])


class FinalCheck(unittest.TestCase):
    """Uma mudança grande só sai com o resultado de cada conferência escrito."""

    def test_a_small_change_asks_nothing(self):
        self.assertEqual(T.unchecked(T.BIG, set()), [])

    def test_a_big_one_names_each_one_forgotten(self):
        [text] = T.unchecked(T.BIG + 1, set(T.CHECKS) - {"security", "docs"})
        self.assertIn("501 linhas", text)
        self.assertIn("o resultado de security, docs.", text)
        self.assertEqual(T.unchecked(9999, set(T.CHECKS)), [])

    def test_only_code_counts(self):
        rows = ["10\t5\tapps/gerencia/app/pay.py", "1\t0\tshared/web/lit/shell.js", "2\t0\tsite/app/server.py", "4\t0\tandroid/phone/src/Main.kt"]
        self.assertEqual(T.code_lines("\n".join(rows)), 22)
        others = [f"900\t0\t{f}" for f in (TEST, TOPIC, "shared/testing/house.py", "shared/tests/test_x.py", "shared/vendor/lit.js", "apps/gerencia/CHANGELOG.md", "tools/check.py")]
        self.assertEqual(T.code_lines("\n".join([*others, f"-\t-\t{IMAGE}"])), 0)

    def test_the_result_needs_words(self):
        text = "Fecha\n\nConferência data: ok\nConferência security: as 3 rotas novas pedem quem administra\nConferência docs:"
        self.assertEqual([m[1] for m in T.FINAL.finditer(text)], ["security"])

    def test_the_skill_explains_every_one(self):
        """Quem lê o nome que o GitHub cobrou acha na skill o que fazer."""
        skills = TOOLS.parent / ".agents" / "skills"
        text = (skills / "release" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual([name for name in T.CHECKS if f"| `{name}` |" not in text], [])
        outside = {"design-critique", "code-review"}  # de fora do repositório: a tabela diz o que fazer sem elas
        self.assertEqual([name for name in T.CHECKS if name not in outside and not (skills / name / "SKILL.md").exists()], [])


class AgainstMain(unittest.TestCase):
    """Num repositório de verdade, com o main publicado e um commit a mais."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(mock.patch.object(T, "ROOT", self.root))
        self.git("init", "-q", "-b", "main")
        self.write("shared/manifest.json", '{"files": {}}')
        self.write("apps/gerencia/config.yaml", 'version: "1.0.0"\n')
        self.write(SCREEN, "a\n")
        self.commit("Começo")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=ana@exemplo.com", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def run_it(self, **env):
        with mock.patch.dict(os.environ, env), mock.patch("builtins.print") as out:
            code = T.main([])
        return code, " ".join(str(c.args[0]) for c in out.call_args_list if c.args)

    def test_from_forgotten_to_complete(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual(self.run_it()[0], 0, "o próprio publicado")
        self.write(SCREEN, "b\n")
        self.commit("Muda a tela")
        code, text = self.run_it()
        self.assertEqual(code, 1)
        self.assertEqual(text.count("gerencia:"), 4, text)
        self.write("apps/gerencia/config.yaml", 'version: "1.0.1"\n')
        self.write(TEST, "x\n")
        self.commit("Fecha\n\nSem manual: a tela diz o mesmo que dizia\nSem imagem: a tela diz o mesmo que dizia")
        self.assertEqual(self.run_it()[0], 0)

    def test_a_big_change_waits_for_the_final_check(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.write("apps/gerencia/app/pay.py", "x = 1\n" * 501)
        self.write("apps/gerencia/config.yaml", 'version: "1.1.0"\n')
        self.write(TEST, "x\n")
        self.commit("Pagar tudo")
        code, text = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("Conferência final: a mudança tem 501 linhas", text)
        self.write(TEST, "y\n")
        self.commit("Conferência final\n\n" + "\n".join(f"Conferência {name}: olhei tudo o que mudou, nada a mudar" for name in T.CHECKS))
        self.assertEqual(self.run_it()[0], 0)

    def test_without_main_github_refuses(self):
        self.assertEqual(self.run_it(GITHUB_ACTIONS="true")[0], 1)
        with mock.patch.dict(os.environ):
            os.environ.pop("GITHUB_ACTIONS", None)
            self.assertEqual(self.run_it()[0], 0)


if __name__ == "__main__":
    sys.exit(unittest.main())
