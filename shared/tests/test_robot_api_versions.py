"""A conferência semanal das versões das APIs, com as páginas de cada serviço de mentira."""
import contextlib
import io
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import api_versions as robot  # noqa: E402
import fetch  # noqa: E402
import by_hand  # noqa: E402
import update  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", "api-versions.json"), encoding="utf-8") as _file:
    DATA = json.load(_file)["data"]
with open(os.path.join(ROOT, "shared", "tables", "service-addresses.json"), encoding="utf-8") as _file:
    ADDRESSES = json.load(_file)["data"]
SHOWN = {  # como cada página escreve a versão de hoje, com {} no lugar dela
    "google_login": '"authorization_endpoint": "https://accounts.google.com/o/oauth2/{}/auth",', "microsoft_login": "<code>POST https://login.microsoftonline.com/<b>{{tenant}}</b>/oauth2/{}/devicecode</code>",
    "anthropic": "(`POST /{}/messages`)", "openai": 'curl "https://api.openai.com/{}/responses"', "openrouter": "fetch('https://openrouter.ai/api/{}/chat/completions'", "airlabs": "<p>Latest version of the API is <b>{}</b> . Please…",
    "football_data": "http://api.football-data.org/{}/matches", "pluggy_transactions": "- [GET /transactions](x): List by Page (deprecated)\n- [GET /{}/transactions](y): List",
    "tomtom_search": "<code>https://api.tomtom.com/search/{}/geocode/Rua</code>", "tomtom_routing": "https://api.tomtom.com/routing/{}/calculateRoute/1,2", "tomtom_orbis_geocode": 'curl "x" -H "TomTom-Api-Version:{}"', "tomtom_orbis_routing": "https://api.tomtom.com/maps/orbis/routing/routes/calculate?apiVersion={}", "brave_search": "https://api.search.brave.com/res/{}/web/search",
    "tmdb": "<h1>Getting Started</h1> Welcome to version {} of The Movie Database (TMDB) API.", "igdb": "The base URL is: <a>https://api.igdb.com/{}</a>", "movie_of_the_night": "servers:\n  - url: https://api.movieofthenight.com/{}\n",
    "open_meteo": "paths:\n  /{}/forecast:\n", "open_meteo_air": "paths:\n  /{}/air-quality:\n", "open_meteo_geocoding": 'action="https://geocoding-api.open-meteo.com/{}/search"', "weatherapi": "https://api.weatherapi.com/{}/current.json",
    "ckan": "http://demo.ckan.org/api/{}/action/package_list", "ubisoft_sessions": '"https://public-ubiservices.ubi.com/{}/profiles/sessions"', "ubisoft_games": '"https://public-ubiservices.ubi.com/{}/profiles/me/uplay/graphql"',
    "psn_sign_in": "https://ca.account.sony.com/api/{}/ssocookie", "psn_login": "https://ca.account.sony.com/api/authz/{}/oauth", "psn_purchases": "https://web.np.playstation.com/api/graphql/{}/op",
    "psn_trophies": '"/{}/users/:accountId/trophyTitles"', "psn_profile": '"https://m.np.playstation.com/api/userProfile/{}/internal/users"', "psn_games": '"https://m.np.playstation.com/api/gamelist/{}/users"',
    "alexa_lists": 'URI_TODO_BASE = "alexashoppinglists/api/{}/lists"', "brasilapi_postal_code": '"/cep/v1/{{cep}}":{{}},"/cep/{}/{{cep}}":{{}}', "brasilapi_holidays": '"/feriados/{}/{{ano}}":{{}}', "brasilapi_banks": '"/banks/{}":{{}}',
    "brasilapi_books": '"/isbn/{}/{{isbn}}":{{}}', "brasilapi_fipe_lists": '"/fipe/marcas/{}/{{vehicleType}}":{{}}', "fipe": '"/fipe/preco/{}/{{fipeCode}}":{{}}', "fipe_spare": 'href="https://deividfortuna.github.io/fipe/{}"', "bcb_ptax": "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/{}/documentacao",
    "itad_lookup": "/lookup/id/title/{0} /lookup/id/shop/{{shopId}}/{0}", "itad_overview": "/games/overview/{}", "openweather": "https://api.openweathermap.org/data/{0}/weather?lat https://api.openweathermap.org/data/{0}/forecast?lat"}


class RobotApiVersionsTest(unittest.TestCase):
    def setUp(self):
        self.asked = []
        self.pages = {robot.MICROSOFT: "<p>The <b>current version</b> of Microsoft Graph is v1.0. These APIs…</p>", robot.SPOTIFY: "servers:\n  - url: https://api.spotify.com/v1\npaths:\n",
                      robot.NOTEBOOK.format("v1"): '{"title": "API"}', robot.NOTEBOOK.format("v2"): fetch.FetchError("o site respondeu 404"),
                      robot.GEMINI.format("v1beta"): '{"title": "API"}', robot.GEMINI.format("v2"): fetch.FetchError("o site respondeu 404"), robot.GEMINI.format("v2beta"): fetch.FetchError("o site respondeu 404"),
                      robot.ROUTES.format("v2"): "<h1>computeRoutes</h1>", robot.ROUTES.format("v3"): fetch.FetchError("o site respondeu 404")}
        for service in robot.PAGES:
            self.shows(service, robot.ours_of(service, DATA, ADDRESSES)[0])
        steam = {}
        for service, (interface, method) in robot.STEAM_METHODS.items():
            steam.setdefault(interface, {})[method] = {"version": int(DATA[service][1:])}
        self.pages[robot.STEAM] = json.dumps(steam)
        for service, sample in robot.IBGE_SAMPLES.items():
            now = int(DATA[service][1:])
            self.pages[robot.IBGE.format(f"v{now}") + sample], self.pages[robot.IBGE.format(f"v{now + 1}") + sample] = '[{"id": 1}]', fetch.FetchError("o site respondeu 404")
        for service, (api, _, notes) in robot.GOOGLE.items():
            self.catalog(api, DATA[service])
            self.pages[notes] = "<p>Nothing about versions.</p>"

    def catalog(self, api, *versions):
        self.pages[robot.DIRECTORY.format(api)] = json.dumps({"items": [{"version": v} for v in versions]})

    def shows(self, service, *versions):
        """A página do serviço passa a mostrar estas versões. A da BrasilAPI e a do IsThereAnyDeal dizem a de vários."""
        for url in {url for url, _ in robot.PAGES[service]}:
            self.pages[url] = str(self.pages.get(url, "")) + "\n".join(SHOWN[service].format(v) for v in versions) + "\n"

    def get(self, url):
        self.asked.append(url)
        page = self.pages[url]
        if isinstance(page, Exception):
            raise page
        return page

    def run_it(self, due=lambda _name: True):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "api-versions.json"), json.dumps({"data": DATA}))
            update.write(os.path.join(folder, "service-addresses.json"), json.dumps({"data": ADDRESSES}))
            return update.run_api_versions(folder, "2026-12-30", True, due, review=lambda *now: robot.review(*now, get=self.get))

    def test_nothing_new(self):
        self.catalog("drive", "v2", "v3")
        self.catalog("calendar", "v3", "v4beta", "v4alpha1")
        self.assertEqual(self.run_it(), ([], [], ""), "a de antes e a de teste não contam")

    def test_a_new_version_is_one_issue(self):
        self.catalog("safebrowsing", "v4", "v5", "v6")
        self.pages[robot.MICROSOFT] = "The current version of Microsoft Graph is v2.0."
        self.pages[robot.SPOTIFY] = "servers:\n  - url: https://api.spotify.com/v1\n  - url: https://api.spotify.com/v2\n"
        self.pages[robot.NOTEBOOK.format("v2")] = '{"title": "API"}'
        issues, failed, _ = self.run_it()
        self.assertEqual([(x["mark"], x["title"]) for x in issues],
                         [("api-versions new safe_browsing v6", "Google Safe Browsing: saiu a versão v6 da API"), ("api-versions new gemini_notebook v2", "Gemini Notebook: saiu a versão v2 da API"),
                          ("api-versions new microsoft_graph v2.0", "Microsoft Graph: saiu a versão v2.0 da API"), ("api-versions new spotify v2", "Spotify: saiu a versão v2 da API")])
        self.assertEqual(failed, [])
        self.assertIn("`safe_browsing` em `tables/api-versions.json`", issues[0]["body"])
        self.assertIn("na linha `safe_browsing`, troque `v5` por `v6`", issues[0]["body"])

    def test_the_ones_told_version_by_version(self):
        """O Gemini usa a de teste: a de teste seguinte conta como nova. As Rotas, pelo manual de cada versão."""
        self.pages[robot.GEMINI.format("v2beta")] = '{"title": "API"}'
        self.pages[robot.ROUTES.format("v3")], self.pages[robot.ROUTES.format("v2")] = "<h1>computeRoutes</h1>", fetch.FetchError("o site respondeu 404")
        self.assertEqual([x["title"] for x in self.run_it()[0]], ["Gemini: saiu a versão v2beta da API", "Google Routes: saiu a versão v3 da API", "Google Routes: a versão v2 da API vai sair do ar"])
        self.assertLess(robot.rank("v1beta"), robot.rank("v1"))
        self.assertLess(robot.rank("v1"), robot.rank("v2beta"))

    def test_the_end_of_ours(self):
        notes = {service: x[2] for service, x in robot.GOOGLE.items()}
        self.pages[notes["google_sheets"]] = "<li>Google <b>Sheets API v4</b> will be turned down on August 2, 2030. For more information…</li>"
        self.pages[notes["safe_browsing"]] = "Warning: The Safe Browsing APIs (v5) are deprecated. Visit the migration guide."
        self.catalog("tasks", "v2")
        self.assertEqual([x["mark"] for x in self.run_it()[0]], ["api-versions new google_tasks v2", "api-versions end google_tasks v1", "api-versions end google_sheets v4", "api-versions end safe_browsing v5"])
        self.assertIn("turned down on August 2, 2030", self.run_it()[0][2]["body"])

    def test_the_end_of_something_else(self):
        for text in ("Google Sheets API v3 is turned down.", "The enforceExpansiveAccess parameter is now deprecated for all methods (v2 and v4).", "Versions v4 of the Sheets Postmaster API are deprecated.",
                     "Sheets API v4 is now available. The old one is deprecated.", "Sheets API v40 is deprecated."):
            self.assertEqual(robot.says_the_end(text, "Sheets", "v4"), "", text)

    def test_a_page_that_changed_or_did_not_answer_does_not_hide_the_others(self):
        self.pages[robot.DIRECTORY.format("gmail")] = "{}"
        self.pages[robot.MICROSOFT] = "Outra página"
        self.pages[robot.SPOTIFY] = fetch.FetchError("o site respondeu 503")
        self.catalog("youtube", "v3", "v4")
        issues, failed, _ = self.run_it()
        self.assertEqual([x["title"] for x in issues], ["Versões das APIs: não entendi a página do Gmail", "YouTube: saiu a versão v4 da API", "Versões das APIs: não entendi a página do Microsoft Graph"])
        self.assertEqual(failed, ["Versões das APIs, Spotify: o site respondeu 503"])

    def test_a_new_version_of_each_service(self):
        """A página que passa a mostrar a seguinte abre uma issue, com o nome da tabela onde a nossa está."""
        for service in robot.PAGES.keys() - robot.PROOFS.keys():
            ours, table = robot.ours_of(service, DATA, ADDRESSES)
            newer = f"{'v' if ours[0] == 'v' else ''}{robot.number(ours)[0] + 1}" + (".0" if "." in ours else "")
            with self.subTest(service):
                self.setUp()
                self.shows(service, newer)
                issues, failed, _ = self.run_it(lambda name, service=service: name == robot.reading(service))
                self.assertEqual(([x["mark"] for x in issues], failed), ([f"api-versions new {service} {newer}"], []))
                self.assertIn(f"Os módulos usam a {ours} (`{service}` em `tables/{table}.json`)", issues[0]["body"])
                self.check_steps(issues[0]["body"], service, ours, newer, table)

    def check_steps(self, text, service, ours, newer, table):
        self.assertRegex(text, r"(?ms)^### 1\. .+\n1\. .+^### 2\. .+\n1\. .+^### No fim\n- ", "um passo a passo numerado")
        self.assertIn(f"Em `shared/tables/{table}.json`, na linha `{service}`, troque `{ours}` por `{newer}`", text)
        self.assertRegex(pathlib.Path(ROOT, "shared", "tables", f"{table}.json").read_text(encoding="utf-8"), rf'(?m)"{service}": ?"[^"\n]*{re.escape(ours)}', "a linha que o passo manda mudar existe")
        for part in ("](https://", f"/edit/main/tables/{table}.json", f"git grep -lw {service} -- apps site/app/lib", "python3 tools/test.py <módulo>", "**Vai esperar:** feche esta issue", "peça à IA", "**A página não abriu ou não diz:**"):
            self.assertIn(part, text)
        for path in re.findall(r"(?<![\w./-])(?:tools|shared|site|\.agents)/[\w./-]*\w", text):
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"{path} não existe no repositório")

    def test_a_new_version_that_can_be_asked_is_proved_first(self):
        """A v3 do CEP saiu e falhava em quase tudo: o robô só avisa quando ela responde a todas as amostras, e então a issue é outra."""
        whole, address = {"state": "SP", "city": "São Paulo", "street": "Praça da Sé"}, "https://brasilapi.com.br/api/cep/v3/{}"
        samples = robot.PROOFS["brasilapi_postal_code"][1]

        def ask(good):
            def get(url):
                if url == robot.BRASILAPI:
                    return '"/cep/v2/{cep}" "/cep/v3/{cep}"'
                sample = next(x for x in samples if url == address.format(x))
                if samples.index(sample) >= good:
                    raise fetch.FetchError("o site respondeu 404")
                return json.dumps(whole if good > 1 else {**whole, "city": ""})
            return robot.review(DATA, ADDRESSES, services=("brasilapi_postal_code",), get=get)

        for good, said in ((0, "0 de 5"), (1, "0 de 5"), (4, "4 de 5")):
            issues, read, silent = ask(good)
            self.assertEqual((issues, silent), ([], {}), said)
            self.assertIn(f"respondeu {said} pedidos de prova", read[0])
        issues, _, _ = ask(5)
        self.assertEqual([i["mark"] for i in issues], ["api-versions works brasilapi_postal_code v3"], "uma marca nova: a issue fechada antes não a cala")
        self.assertIn("respondeu a todos", issues[0]["body"])
        self.check_steps(issues[0]["body"], "brasilapi_postal_code", "v2", "v3", "api-versions")

    def test_the_new_one_of_ibge_and_steam(self):
        newer = f"v{int(DATA['ibge_maps'][1:]) + 1}"
        self.pages[robot.IBGE.format(newer) + robot.IBGE_SAMPLES["ibge_maps"]] = '[{"id": 1}]'
        self.pages[robot.STEAM] = self.pages[robot.STEAM].replace('"GetWishlist": {"version": 1}', '"GetWishlist": {"version": 2}')
        self.assertEqual([x["title"] for x in self.run_it()[0]], [f"IBGE (o mapa): saiu a versão {newer} da API", "Steam (a lista de desejos): saiu a versão v2 da API"])
        self.pages[robot.STEAM] = "{}"
        self.assertIn("Versões das APIs: não entendi a página do Steam (a loja)", [x["title"] for x in self.run_it()[0]])

    def test_the_end_in_the_page_of_the_service(self):
        for service, text in (("igdb", "Version v4 will be discontinued on June 1, 2030."), ("airlabs", "This API version is great. API v9 has been deprecated, please move."), ("openai", "This endpoint is deprecated.")):
            with self.subTest(service):
                self.setUp()
                self.pages[robot.PAGES[service][0][0]] += text
                self.assertEqual([x["mark"] for x in self.run_it()[0]], [f"api-versions end {service} {DATA[service]}"])
        for text in ("The built-in geocoder has been deprecated.", "v40 is deprecated.", "v3 is deprecated. Use v4.", "The storeResult parameter has been deprecated.", "GET /v4/games/old is now deprecated", "v4 is now available"):
            self.assertEqual(robot.the_page_says_the_end(text, "v4"), "GET /v4/games/old is now deprecated" if "old" in text else "", text)
        self.assertEqual([bool(robot.the_page_says_the_end(text, "2")) for text in ("Windows 2 is deprecated.", "API version 2 is deprecated.", "/2/geocode has been deprecated.", "Version 20 is deprecated.")], [False, True, True, False], "só o número")
        self.assertEqual(robot.the_page_says_the_end("While v4 will be shut down soon.", "v4"), "While v4 will be shut down soon")

    def test_a_page_that_lost_our_version(self):
        """A que só mostra a nova é o aviso da nova; a que voltou atrás ou não mostra nenhuma também não passa calada."""
        place = robot.PAGES["tmdb"][0][0]
        for text, marks in (("Welcome to version 4 of The Movie Database", ["api-versions new tmdb 4"]), ("Welcome to version 2 of The Movie Database", ["api-versions end tmdb 3"]), ("Outra página", ["api-versions page tmdb"])):
            self.pages[place] = text
            self.assertEqual([x["mark"] for x in self.run_it()[0]], marks, text)

    def test_a_newer_api_at_another_address(self):
        """A TomTom faz assim: a página diz que há outra, e o número da nossa não muda."""
        notice = "<p>2026.09.01</p> A newer version of this API is available <a>here</a>. We recommend the latest one."
        self.pages[robot.PAGES["tomtom_search"][0][0]] += notice
        self.assertEqual(self.run_it()[0], [], "a que já é só a reserva não avisa")
        self.pages[robot.PAGES["tomtom_orbis_geocode"][0][0]] += notice
        issue, = self.run_it()[0]
        self.assertEqual((issue["mark"], issue["title"]), ("api-versions other tomtom_orbis_geocode", "TomTom Orbis (o endereço): a página indica uma API mais nova, em outro endereço"))
        self.assertIn("```\nA newer version of this API is available here", issue["body"])

    def test_only_what_did_not_answer_is_tried_again_and_each_page_once(self):
        self.pages[robot.BRASILAPI] = fetch.FetchError("sem resposta (TimeoutError)")
        failed = self.run_it()[1]
        self.assertEqual(sorted(failed), sorted(f"{robot.reading(x)}: sem resposta (TimeoutError)" for x in robot.PAGES if x.startswith("brasilapi") or x == "fipe"))
        self.assertEqual(len(self.asked), len(set(self.asked)))
        self.asked = []
        waiting = {x.partition(": ")[0] for x in failed}
        self.run_it(waiting.__contains__)
        self.assertEqual(self.asked, [robot.BRASILAPI])
        self.assertEqual(self.run_it(lambda _name: False), ([], [], ""), "no dia a dia, só o que ficou para trás")

    def test_every_service_has_who_watches(self):
        self.assertEqual({*robot.READ, *robot.BY_HAND} - set(robot.IN_ADDRESSES), set(DATA))
        self.assertTrue(all(service in ADDRESSES for service in robot.IN_ADDRESSES))
        self.assertEqual(set(robot.NAMES), set(robot.READ))
        self.assertEqual({path for _, _, compare, _ in by_hand.STEPS[robot.TABLE][1] for _, path in compare}, set(robot.BY_HAND), "as que só uma pessoa vê")
        self.assertTrue(all(fetch.allowed(url) for url in [*self.pages, *map(robot.page_of, robot.READ)]))


if __name__ == "__main__":
    unittest.main()
