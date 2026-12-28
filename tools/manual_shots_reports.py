#!/usr/bin/env python3
"""Os números dos Gráficos e do Relatório do GerencIA e do EconomIA, que na demonstração não têm servidor: as contas de verdade de cada app.
Quem chama é o tools/manual_shots.py (o dos três apps em Node é o manual_shots_reports.mjs).

    python tools/manual_shots_reports.py gerencia < os dados do exemplo      a página do Relatório
    python tools/manual_shots_reports.py economia                            o que o /api/graficos responderia, com compras inventadas"""
import json
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

APPS = Path(__file__).resolve().parents[1] / "apps"


def day(n):
    return (date.today() - timedelta(days=n)).isoformat()


def gerencia():
    data = json.load(sys.stdin.buffer)
    sys.path.insert(0, str(APPS / "gerencia" / "app"))
    from reports import wealth
    return wealth.gerar_relatorio(data, "escuro", wealth.bens_relatorio(data), False, "", True)


def economia():
    sys.path.insert(0, str(APPS / "economia" / "app"))
    from services import graficos_economia as graficos
    sun, moon, star = "Mercado Sol", "Mercado Lua", "Mercado Estrela"
    paid = {"cafe": [[day(70), 18.9, sun], [day(40), 21.5, moon], [day(8), 18.5, star]], "arroz": [[day(35), 27.0, sun], [day(6), 26.5, sun]],
            "leite": [[day(50), 5.2, sun], [day(20), 4.9, star], [day(3), 4.7, star]]}
    prices = {"cafe": {"nome": "Café Serra Azul", "dias": {day(70): [18.9, sun, 20.5], day(40): [19.5, sun, 21.5], day(8): [18.5, star, 19.9]}},
              "arroz": {"nome": "Arroz Doce Lar", "dias": {day(35): [27.0, sun, 30.0], day(6): [26.5, sun, 29.0]}},
              "leite": {"nome": "Leite Campo Bom", "dias": {day(50): [5.0, moon, 5.6], day(20): [4.9, star, 5.5], day(3): [4.7, star, 5.4]}}}
    spent = {"dias": {day(n): [{"loja": shop, "total": value, "fonte": "nota"}] for n, shop, value in
                      ((3, star, 212.4), (8, sun, 148.9), (20, moon, 96.3), (35, sun, 320.5), (48, star, 180.0), (66, sun, 410.2), (95, moon, 365.7), (125, sun, 298.4), (150, star, 342.1))}}
    restock = [{"nome": "Café", "cada": 30, "unidade": "dia"}, {"nome": "Detergente", "cada": 2, "unidade": "semana"}, {"nome": "Ração", "cada": 1, "unidade": "mes"}]
    bought = {"cafe": [day(70), day(40), day(8)], "detergente": [day(44), day(29), day(12)], "racao": [day(95), day(62), day(30)]}
    first = date.today().replace(day=1)
    months = [(first - timedelta(days=30 * k)).isoformat()[:7] for k in (3, 2, 1, 0)]
    fuel = {"cidade": "Exemplópolis", "meses": {m: {"gasolina": [g, 12], "etanol": [e, 9]} for m, g, e in zip(months, (6.05, 6.12, 6.24, 6.19), (4.10, 4.15, 4.32, 4.28))}}
    items = [{"produto": "Café Serra Azul", "loja": star, "preco": 18.5}, {"produto": "Leite Campo Bom", "loja": star, "preco": 4.7}]
    data = graficos.dados(paid, prices, spent, restock, bought, day(0), comb=fuel, lista=items, hora_de_repor=1, para_repor=1)
    return json.dumps(graficos.para_tela(data, "318"), ensure_ascii=False).encode()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(GERENCIA_DATA=tmp, GERENCIA_SHARE=tmp, OFERTAS_DATA=tmp)
        sys.stdout.buffer.write({"gerencia": gerencia, "economia": economia}[sys.argv[1]]())
