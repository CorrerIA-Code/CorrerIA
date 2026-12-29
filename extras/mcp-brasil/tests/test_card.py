"""O que o MCP Brasil deixa para o CorrerIA e o que o contêiner dele pode, só com a biblioteca padrão do Python."""
import json
import re
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FOLDER))
import card  # noqa: E402
import catalog  # noqa: E402
import run  # noqa: E402

read = lambda name: (FOLDER / name).read_text(encoding="utf-8")


class TheFile(unittest.TestCase):
    def test_says_where_it_answers_and_has_no_secret(self):
        with tempfile.TemporaryDirectory() as share:
            folder = run.prepare(share)
            self.assertEqual(folder, Path(share) / "mcp_brasil")
            file = card.announce(folder, "http://mcp-brasil:8099", "http://172.30.33.9:8099")
            data = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual([p.name for p in folder.iterdir()], ["integracao.json"], "sem temporário sobrando")
        self.assertEqual({k: data[k] for k in ("app", "nome", "url", "ip_url", "versao")},
                         {"app": "mcp_brasil", "nome": "MCP Brasil", "url": "http://mcp-brasil:8099", "ip_url": "http://172.30.33.9:8099", "versao": card.version()})
        self.assertEqual(set(data) - {"app", "nome", "assunto", "resumo", "versao", "url", "ip_url", "gravado_em"}, set())
        self.assertTrue(len(data["assunto"]) <= 200 and len(data["resumo"]) <= 120 and len(data["nome"]) <= 40, "o CorrerIA corta o que passa disso")

    def test_the_address(self):
        with mock.patch.object(card.socket, "gethostname", return_value="a1-mcp-brasil"), mock.patch.object(card.socket, "gethostbyname", return_value="172.30.33.9"):
            self.assertEqual(card.address(8099), ("http://a1-mcp-brasil:8099", "http://172.30.33.9:8099"))
        with mock.patch.object(card.socket, "gethostname", return_value="x"), mock.patch.object(card.socket, "gethostbyname", side_effect=OSError):
            self.assertEqual(card.address(8099), ("http://x:8099", None))

    def test_stops_being_root_before_anything_else(self):
        did = []
        fake = lambda name: lambda *a, **k: did.append((name, *a[-1:]))
        with tempfile.TemporaryDirectory() as share, mock.patch.multiple(run.os, create=True, getuid=lambda: 0, chown=fake("chown"), setgroups=fake("setgroups"), setgid=fake("setgid"), setuid=fake("setuid")):
            run.prepare(share)
        self.assertEqual(did, [("chown", 1000), ("setgroups", []), ("setgid", 1000), ("setuid", 1000)])
        code = read("run.py")
        self.assertLess(code.index("folder = prepare("), code.index("import server"), "o código de terceiro só carrega depois")
        for name in ("run.py", "card.py", "catalog.py"):
            self.assertNotRegex(read(name), r"(?m)^(?:import|from) (?:fastmcp|httpx|mcp|uvicorn|starlette|outbound|server)\b", name)


class TheContainer(unittest.TestCase):
    def test_the_store_card(self):
        text = read("config.yaml")
        self.assertRegex(text, r"(?m)^slug: mcp_brasil$")
        self.assertRegex(text, r"(?m)^image: ghcr\.io/correria-code/mcp-brasil$")
        for power in ("ports:", "ingress:", "privileged:", "hassio_api:", "homeassistant_api:", "host_network:", "full_access:", "docker_api:", "devices:", "auth_api:", "hassio_role:"):
            self.assertNotRegex(text, rf"(?m)^{power}", "não abre porta, tela nem poder nenhum")
        self.assertEqual(re.findall(r"- type: (\w+)", text), ["share"])

    def test_everything_from_outside_is_pinned(self):
        self.assertRegex(read("Dockerfile"), r"(?m)^FROM python:3\.13-alpine@sha256:[0-9a-f]{64}$")
        self.assertIn("--no-deps --require-hashes --only-binary :all:", read("Dockerfile"))
        packages = re.findall(r"(?m)^([\w.-]+)==([\w.]+) \\\n((?:    --hash=sha256:[0-9a-f]{64}(?: \\)?\n)+)", read("requirements.txt") + "\n")
        self.assertEqual(len(packages), len(re.findall(r"(?m)^\w", read("requirements.txt"))), "todo pacote tem o resumo")
        names = {n for n, _, _ in packages}
        self.assertIn(re.search(r"(?m)^mcp-brasil==(\S+)$", read("requirements.in"))[1], [v for n, v, _ in packages if n == "mcp-brasil"])
        self.assertEqual(names & {"anthropic", "duckdb", "openpyxl", "lxml", "beautifulsoup4", "pydantic-monty"}, set(), "nem IA por fora, nem base grande em disco")

    def test_copies_every_program(self):
        copied = set(re.search(r"(?m)^COPY (card\.py .+) /app/$", read("Dockerfile"))[1].split())
        self.assertEqual(copied, {p.name for p in FOLDER.glob("*.py")} | {"config.yaml"})

    def test_the_protection_opens_only_its_folder(self):
        text = read("apparmor.txt")
        self.assertEqual(re.findall(r"(?m)^  (/share\S*) (\w+),$", text), [("/share/", "r"), ("/share/mcp_brasil/{,**}", "rwkl")])
        self.assertNotRegex(text, r"(?m)^  /(?:data|media|ssl|config)")
        self.assertEqual(set(re.findall(r"(?m)^  capability (\w+),$", text)), {"chown", "setgid", "setuid"})

    def test_credits(self):
        for name in ("README.md", "DOCS.md"):
            self.assertIn("https://github.com/Mcp-Brasil/mcp-brasil", read(name), name)
        for part, source in catalog.SOURCES.items():
            for link in re.findall(r"https://[^\s,]+", source):
                self.assertIn(link, read("DOCS.md"), f"{part}: a fonte vai no manual")
        self.assertIn("mcp-brasil", (FOLDER.parents[1] / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"))


class TheCatalog(unittest.TestCase):
    def test_every_part_has_a_source_and_every_tool_a_name(self):
        self.assertEqual(set(catalog.SOURCES), set(catalog.OFFERED))
        self.assertEqual(set(catalog.PARTS_LEFT_OUT) & set(catalog.OFFERED), set())
        titles = [title for tools in catalog.OFFERED.values() for title, _ in tools.values()]
        self.assertEqual(len(titles), len(set(titles)))
        self.assertTrue(all(t and len(t) <= 60 for t in titles))

    def test_fixes(self):
        city = catalog.FIXES["saude_buscar_por_tipo"]
        self.assertEqual([city({"codigo_municipio": c})["codigo_municipio"] for c in ("3548500", "354850", 3548500, None)], ["354850", "354850", "354850", None])
        self.assertEqual(catalog.FIXES["ibge_consultar_agregado"]({"indicador": "populacao", "periodos": "-6"}), {"indicador": "populacao", "periodos": "-1"})


if __name__ == "__main__":
    unittest.main()
