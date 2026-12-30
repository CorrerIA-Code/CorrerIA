"""O CorrerIA da demonstração: o servidor de verdade com os sete apps de mentira das capturas do README e os números inventados dos testes
(Ana e Beto). Quem liga é o record.py, com a porta na variável PORTA. Nada sai para a internet."""
import json
import os
import sys
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from unittest import mock

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "apps", "correria")
sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools")]
import readme_shots as P  # noqa: E402  a casa das capturas (importa o servidor numa pasta temporária)
from tests import test_indicators as I  # noqa: E402

S, hoje = P.S, datetime.now()
dia = lambda n: (hoje + timedelta(days=n)).strftime("%Y-%m-%d")  # noqa: E731


def mes(n):
    a, m = divmod(hoje.year * 12 + hoje.month - 1 - n, 12)
    return f"{a}-{m + 1:02d}"


def numeros(app):
    """Os números dos testes, com os meses e os dias de agora."""
    d = {"gerencia": I.gerencia, "cronologia": I.cronologia, "odisseia": I.odisseia}[app]()
    d["em"] = dia(0)
    n = len(d["mensal"])
    for i, m in enumerate(d["mensal"]):
        m["mes"] = mes(n - 1 - i)
    for g in d.get("graficos", []):
        for i, x in enumerate(g["serie"]):
            if "mes" in x:
                x["mes"] = mes(len(g["serie"]) - 1 - i)
    for i, x in enumerate(d.get("saldo_previsto", {}).get("dias", [])):
        x["dia"] = dia(i * 6)
    if "pessoas" in d and app == "odisseia":
        d["pessoas"] = {"Ana": {"fila": 4, "em_andamento": 2}, "Beto": {"fila": 3}}
    return d


AGORA = {
    "cronologia": [("Dentista da Ana", "hoje, 15:00", "hoje", "compromisso"), ("Regar as plantas", "hoje", "hoje", "rotina")],
    "gerencia": [("Conta de luz", "R$ 182,40, vence hoje", "hoje", "conta")],
    "resolvia": [("Trocar a lâmpada do abajur", "venceu ontem", "atrasado", "tarefa"), ("Limpar o ar-condicionado", "hoje", "hoje", "tarefa")],
    "economia": [("Café e detergente", "2 itens na lista", "", "compra")],
}
for app, (_nome, _assunto, lista, respostas) in P.APPS.items():
    if app in AGORA:
        lista.append(P.ferr("agora"))
        respostas["agora"] = {"linhas": [{k: v for k, v in zip(("texto", "detalhe", "tom", "tipo"), x) if v} for x in AGORA[app]], "total": len(AGORA[app])}
    if app in ("gerencia", "cronologia", "odisseia"):
        lista.append(I.IND_F)
        respostas["indicadores"] = numeros(app)



def topics():
    """Os assuntos acompanhados: um que trouxe novidade hoje e outro sem nada novo. Os mods e os livros são inventados."""
    hour = lambda n, h: datetime(hoje.year, hoje.month, hoje.day, *h) + timedelta(days=n)  # noqa: E731
    one = lambda topic_id, subject, n, **more: {"id": topic_id, "assunto": subject, "cada": 15, "dia": None, "hora": "10:00", "recebe": ["person.ana"], "onde": "celular", "desde": dia(-15),  # noqa: E731
                                                "buscado": hour(n, (10, 0)).timestamp(), "proxima": hour(n + more.get("cada", 15), (10, 0)).timestamp(), "contou_desde": dia(n - 15), **more}
    found = [("Farol de City 17", "Campanha nova de quatro horas, com dublagem e fases abertas.", "mods.exemplo.com/farol-de-city-17", 0, -4, ""),
             ("Ravenholm ao Amanhecer", "Refaz a parte mais assustadora do jogo de dia, com quebra-cabeças novos.", "mods.exemplo.com/ravenholm", 0, -7, "gostei"),
             ("Texturas em 4K da Costa", "Deixa a estrada da praia com cara de jogo novo, sem pedir um computador melhor.", "jogos.exemplo.com/texturas-4k", 0, -9, ""),
             ("Laboratório Lambda", "Um mapa curto para jogar em dupla.", "mods.exemplo.com/lambda", -15, -20, "")]
    return {"ligado": True,
            "assuntos": [one("a1", "mods novos de Half-Life 2", 0, interessa="só os que já dá para baixar", sites=[{"nome": "moddb", "endereco": "moddb.com"}, {"nome": "nexus", "endereco": "nexusmods.com"}], trouxe=3),
                         one("a2", "concursos abertos na minha cidade", -3, cada=7, hora="08:00")],
            "novidades": [{"id": f"0000000{i}", "assunto": "a1", "nome": name, "porque": why, "link": f"https://{link}", "quando": dia(out), "em": hour(told, (10, 0)).isoformat(), "gosto": taste}
                          for i, (name, why, link, told, out, taste) in enumerate(found)]}


if __name__ == "__main__":
    # sem o que depende de uma conta de fora: o WhatsApp e as IAs conectadas ficam como numa casa nova
    with mock.patch.object(S, "salvar_config"):
        P.preparar()
    S.salvar_config({"rondas_on": True, "quadros_on": True, "cor_dia": False})
    S.gravar_config({**S.ler_config(), "verificacao": "exemplo-de-verificacao"})
    S.gravar_arquivo(S.TOPICS_FILE, topics())
    S.ESTADO.update(conta=None, conta_em=None, ultimo_webhook=None)
    pessoas = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}]
    with mock.patch.object(S, "APPS", P.apps.Apps(S.SHARE_DIR, S.log, cache=0)), mock.patch.object(S, "pessoas_ha", return_value=pessoas):
        srv = ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORTA"])), S.Tela)
        srv.daemon_threads = True
        print(json.dumps({"dados": S.DATA_DIR}), flush=True)
        srv.serve_forever()
