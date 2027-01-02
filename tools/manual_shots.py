#!/usr/bin/env python3
"""Fotografa as telas da demonstração para o manual de cada app: apps/<app>/docs/<nome>.webp, no celular e no tema escuro.

    python tools/build.py && python site/demo/build.py <pasta>        a demonstração (os dados inventados)
    python tools/manual_shots.py <pasta> [app …] [app/nome …]          fotografa tudo, um app ou só algumas
    python tools/manual_shots.py <pasta> --look <app> ["os passos"]    mostra o que há na tela, para escrever os passos
    python tools/manual_shots.py --check                               toda imagem citada existe, e toda imagem existe por ser citada

A imagem fica escrita no assunto (docs/topics), logo depois do título, numa linha que começa com `<p `. Tela nova: ponha os passos na tabela
daqui, rode com app/nome, olhe a imagem, ponha a linha no assunto e rode o tools/build_docs.py. Pede o playwright, só para fotografar.

Os passos, separados por « › », como o manual escreve:
  Texto        toca no botão, na linha ou na aba com este nome (o texto dele, a primeira linha ou o rótulo)
  +Texto       liga a chave com este nome, se está desligada (+Texto#2: a segunda com o mesmo nome)
  ^Título      rola até o título ficar no alto; no fim, é a tela a partir dali
  [Título]     o último passo: só o cartão com este título, com o fundo da tela em volta
  Campo := x   escreve no campo com este nome ou exemplo
  =Escape      aperta a tecla
  ~900         espera, em milésimos (um gráfico que ainda não abriu)
  @relatorio   no GerencIA, põe na tela o Relatório que o servidor montaria
  @largo       a tela do computador, com a barra lateral
  css:…  js:…  toca no que o seletor acha; roda na página
  __stage      em js:__stage.nome(), arma uma cena do manual_shots_stages.js: uma resposta da IA, uma chave conferida
Sem [Título], a imagem é a tela inteira. As do site sem o Home Assistant (correria/site-…) são do manual_shots_site.py: saem numa volta só."""
import base64
import datetime
import functools
import http.server
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import manual_shots_site
from modules import module_id

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, SCALE = 390, 844, 4 / 3  # 520 px de largura: o dobro dos 260 do manual; mais do que isto só faria o repositório crescer
TALLEST = 900  # um cartão mais alto do que isto vira a tela a partir do título dele
JS = (ROOT / "tools" / "manual_shots_page.js").read_text(encoding="utf-8")
LIMIT = 60_000  # bytes: acima disto, a mesma imagem com menos qualidade
IMAGE = re.compile(r"apps/([a-z]+)/docs/([a-z0-9-]+\.(?:webp|png))")

# na página de cada app: os nomes em inglês e os das pessoas da prévia dão lugar aos do manual (Ana e Beto), e o que só a prévia diz, ao que a tela diria
SWAP = {
    "resolvia": {"HACS Update Available": "Atualizações", "Problem List": "Problemas", "Shopping list": "Lista de compras", "To-do list": "Lista de tarefas",
                 "Davi Souza": "Ana Exemplo", "Davi": "Ana", "Aurora": "Beto"},
    "gerencia": {"Na prévia, a fala é simulada.": "Transcreve com Home Assistant Cloud.", "Na prévia, a leitura por IA é simulada.": "Usando a IA padrão do Home Assistant."},
    "inventaria": {"Fala simulada da prévia": "Home Assistant Cloud", "Exemplo simulado na prévia": "IA padrão do Home Assistant", "Na prévia, a leitura é simulada.": "Lê fotos e PDF.",
                   "Exemplo simulado da prévia, com fotos do próprio inventário. ": "", "Exemplo simulado da prévia. ": "", "exemplo da prévia": "loja.exemplo.com",
                   "manages() && !PREVIEW && !(ACCESS": "manages() && !(ACCESS",
                   "Exemplo da prévia: no Home Assistant, a IA pesquisa as avaliações deste produto e diz se vale a pena.": "Quem comprou gostou: rende bastante e tem o cheiro suave."},
    "economia": {"Davi": "Beto", "Os preços desta aba são ilustrativos, só para mostrar como fica.": "", "GR = GR || {": "GR = window.__charts || {"},
    "cronologia": {"Aurora": "Ana", "Davi": "Beto", "Problem List": "Problemas", "Giveaways": "Jogos grátis", "Giveaway": "grátis"},
}

INTEG = "Mais › Configurações › Integrações"
OPTIONS = "Mais › Configurações › Opções"
# uma caixa de seleção do cartão Tempo do CronologIA: o nome do campo e o valor
PICK_WEATHER = ("js:((name, value, field = document.querySelector('cronologia-app').shadowRoot.querySelector(`#tempo [aria-label=${name}]`)) => "
                "(field.value = value, field.dispatchEvent(new Event('change')), 0))")
DATA = "Mais › Configurações › Dados"
# um botão do painel do CronologIA, dentro da Tela cheia do CorrerIA
PANEL = ("js:((title) => document.querySelector('#wall-panel').contentDocument.querySelector('cronologia-app').shadowRoot.querySelector(`[title=${title}]`).click())")
FULL = "@largo › Tela cheia › ~2500"
WHATSAPP = "js:__stage.whatsapp() › Mais › Configurações › WhatsApp"
# o EconomIA com o que só o servidor dele responde (o manual_shots_shop.js)
SHOP = "js:__stage.shop() › ~2500"
# o InventarIA com os outros módulos ligados, e uma nota fiscal inventada aberta nele
LINKED = "js:__stage.house('linked') › ~1800"
RECEIPT = f"{LINKED} › Adicionar › Nota fiscal › Cole aqui := {'4326'.ljust(44, '0')} › Abrir a nota › ~600"
# a mesma tela na casa sem o Home Assistant
NO_HOME_ASSISTANT = "((before = window.appsDoSite) => (window.appsDoSite = { ...before, site: () => true, casa: () => ({ ...before.casa(), ha: false, aparelhos: false }) }, 0))()"
# dois avisos do banco que o GerencIA não entendeu, com o dia de hoje
UNREAD_NOTICES = """() => { const T = GERENCIA_TESTE, day = T.iso(new Date());
  T.api._unread = [{ id: 'a1', banco: 'Banco Lua', pessoa: 'Ana', quando: `${day}T09:20:00`, loja: '', valor: 32.4, total: 32.4, vezes: 0, cartao: true, texto: 'Cartão usado · Passou R$ 32,40 no cartão final ••••: PADARIA EXEMPLO' },
    { id: 'a2', banco: 'Banco Sol', pessoa: 'Beto', quando: `${day}T08:05:00`, loja: '', valor: 58, total: 58, vezes: 0, cartao: false, texto: 'Movimentação · Saída de R$ 58,00 na conta ••••, Loja Exemplo' }];
  T.S.ui.tab = 'inicio'; T.loadEmails(); return 0; }"""

# dois celulares que contam o aviso do banco à casa
NOTICE_SENSORS = """() => { GERENCIA_TESTE.api._sensors = [{ ent: 'sensor.celular_da_ana_aviso', nome: 'Celular da Ana Última notificação', agora: 'Compra de R$ 25,90 APROVADA em PADARIA EXEMPLO', pessoa: 'Ana', sugestao: true },
    { ent: 'sensor.celular_do_beto_aviso', nome: 'Celular do Beto Última notificação', agora: 'Compra de R$ 58,00 APROVADA em LOJA EXEMPLO', pessoa: 'Beto', sugestao: true },
    { ent: 'sensor.impressora_estado', nome: 'Impressora', agora: 'Pronta', pessoa: '', sugestao: false }]; return 0; }"""

# os assuntos de docs/topics/common: cada app que recebe o assunto tem a sua imagem, com o mesmo nome
COMMON = {
    "computador": "@largo",
    "mais": "Mais",
    "conversar": "Conversar",
    "clipe": "Conversar › Anexar",
    "perguntas": "Conversar › Editar perguntas",
    "falar": "Falar › ~1500",
    "falar-ajustes": f"{INTEG} › [Falar]",
    "ia-ajustes": f"{INTEG} › [IA]",
    "memoria-ia": f"{INTEG} › [Memória da IA]",
    "uso-ia": f"{INTEG} › [Uso da IA]",
    "ligar-correria": f"{INTEG} › +Usar com o CorrerIA › [CorrerIA]",
    "ordem": "Ordem dos cartões",
    "exportar": f"{DATA} › [Exportar]",
    "backup": f"{DATA} › [Backup na pasta share]",
    "apagados": f"{DATA} › Ver apagados",
    "importar-dados": f"{DATA} › [Importar]",
    "versoes": f"{DATA} › Ver versões",
    "banco": f"{DATA} › [Onde ficam os dados]",
    "zero": f"{DATA} › [Começar do zero]",
    "quem-abre": f"{OPTIONS} › Só alguns › [Quem abre este módulo]",
    "aparencia": "Mais › Configurações › Aparência",
    "sobre": "Mais › Sobre",
    "procurar-ajustes": "Mais › Configurações › Procurar := memória",
    "atalho": f"{OPTIONS} › [Atalho no celular]",
    "sensores": f"{INTEG} › +Criar sensores › [Sensores no Home Assistant]",
}

# a Foto da NASA do dia num bloco da Tela cheia: o céu é desenhado aqui, e nada é pedido à NASA
NASA_BOARD = """() => {
  const c = document.createElement('canvas'), x = c.getContext('2d'); c.width = 1200; c.height = 800;
  const g = x.createRadialGradient(560, 380, 30, 600, 400, 640);
  [[0, '#ffe0b0'], [.22, '#d9607f'], [.55, '#3b2a78'], [1, '#060818']].forEach(([at, color]) => g.addColorStop(at, color));
  x.fillStyle = g; x.fillRect(0, 0, 1200, 800); x.fillStyle = '#fff';
  for (let i = 0; i < 320; i++) { x.globalAlpha = (i * 37 % 10) / 10; x.fillRect(i * 613 % 1200, i * 389 % 800, 2 + i % 2, 2 + i % 2); }
  const app = document.querySelector('#wall-panel').contentDocument.querySelector('cronologia-app');
  app._blocos = { ...app._blocos, nove: true, dir_meio: { foto: c.toDataURL('image/jpeg'), titulo: 'Foto da NASA do dia', n: 1, de: 1, legenda: { titulo: 'A nebulosa do Farol',
    texto: 'Uma nuvem de gás e poeira a 4 mil anos-luz daqui. A estrela do meio está no fim da vida e ilumina o que ela mesma soltou.', credito: 'Beto Exemplo' } } };
}"""
SHOTS = {
    "resolvia": {
        "comece": "[Comece por aqui]",
        "lembrar": "Tarefas › Levar o carro na revisão › Lembrar alguém",
        "mudancas": "Mais › Listas › Personalizar Casa › Azul › =Escape",
        "tarefas": "Tarefas",
        "tempinho": f"{OPTIONS} › +Tenho um tempinho › Agora › 20 min › [Quanto tempo você tem?]",
        "paradas": f"{OPTIONS} › +Rever as paradas › Agora › [Ainda vale?]",
        "no-agora": f"{OPTIONS} › +Rever as paradas › [No Agora]",
        "selecionar": "Tarefas › Selecionar › Pagar conta de luz › Trocar filtro",
        "dividir": f"{OPTIONS} › +Dividir as tarefas › Tarefas › Selecionar › Pagar conta de luz › Trocar filtro › Levar o carro › Dividir",
        "novo-item": "Adicionar › O que precisa := Trocar a lâmpada da varanda",
        "data-no-nome": "Adicionar › O que precisa := Ligar para o dentista sexta às 10h",
        "passos": "Tarefas › Levar o carro na revisão › Adicionar passo › ^Passos",
        "personalizar": "Mais › Listas › Personalizar Casa",
        "colar": "Adicionar › Mais detalhes › Colar mensagem",
        "aviso-prazos": f"{OPTIONS} › +Avisar o que vence hoje › [Prazos]",
        "outra-data": "Adicionar › Outra data",
        "repetir": "Tarefas › Levar o carro na revisão › Dias da semana › ^Repete",
        "anexos": "Tarefas › Levar o carro na revisão › ^Anexos",
        "servico": "Tarefas › Levar o carro na revisão › Serviço externo › ^Quem faz",
        "consertos": f"{OPTIONS} › +Quem consertou › Mais › Consertos",
        "comodos": f"{INTEG} › +Usar cômodos › +Usar equipamentos › [InventarIA]",
        "pontos": f"{INTEG} › [CronologIA]",
        "tabelas": f"{DATA} › [Tabelas]",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório",
        "quando-chegar": "js:__stage.places() › Adicionar › O que precisa := Comprar pilhas › Mais detalhes › Mercado › ^Quando chegar em",
        "comecar": "js:__stage.empty('resolvia') › [Vamos começar]",
        "sem-conexao": "js:__stage.offline() › [Vai quando a conexão voltar]",
        "como-se-faz": f"js:__stage.pages('resolvia-panel') › {INTEG} › +Como se faz › Tarefas › Trocar filtro do ar-condicionado › ^Como se faz",
    },
    "cronologia": {
        "lembrar": "Lavar a louça › Lembrar alguém",
        "campos": "Adicionar › ^Começa",
        "etiqueta": "Mais › Rotinas › Editar Lavar a louça › ^Etiqueta de encostar",
        "mudancas": "Mais › Rotinas › Editar Lavar a louça › Noite › =Escape",
        "tela-cheia": "@largo › Tela cheia",
        "semana": "Calendário › Semana",
        "calendarios": "Mais › Calendários",
        "novo-evento": "Adicionar › Ex.: Dentista := Reunião da escola",
        "data-no-nome": "Adicionar › Ex.: Dentista := Dentista sexta às 15h",
        "horario-livre": f"Mais › Calendários › Personalizar Pessoal › A Ana › Salvar › {OPTIONS} › +Achar um horário livre › Agora › Adicionar › Achar um horário livre",
        "mandar": f"{OPTIONS} › +Mandar para quem é de fora › Calendário › Lista › Reunião de planejamento › Mandar",
        "contar-dias": f"{OPTIONS} › +Contar os dias › Calendário › Lista › Reunião de planejamento › Contar os dias",
        "colar": "Adicionar › Colar mensagem",
        "modelos": "Adicionar › Rotina",
        "revezar": "Mais › Rotinas › Editar Lavar a louça › Revezar › Ana › Beto › ^Quem faz",
        "periodo": "Mais › Rotinas › Editar Lavar a louça › Manhã › ^Horário",
        "partes-do-dia": f"{OPTIONS} › [Partes do dia]",
        "depois-de-feita": "Mais › Rotinas › Editar Lavar a louça › Depois de feita › ^Repete",
        "pular": "Lavar a louça",
        "rotinas-hoje": "[Rotina da casa]",
        "feriados": f"{OPTIONS} › [Feriados]",
        "esquecidas": "Mais › Rotinas › ^Esquecidas",
        "manutencao": "Adicionar › Manutenção",
        "remedios-hoje": "[Remédios de hoje]",
        "quanto-resta": "Mais › Rotinas › Editar Ômega 3 › ^Opções",
        "remedios-viagem": f"{OPTIONS} › +Remédios da viagem › [Família]",
        "medico": "Mais › Rotinas › Levar para o médico",
        "avisos-remedio": f"{OPTIONS} › [Avisos de remédio no celular]",
        "anexos": "Mais › Rotinas › Editar Conta de luz › ^Anexos",
        "familia": "Mais › Família",
        "ferias": "Mais › Família › +Ninguém em casa › [Dias fora]",
        "voos": f"{INTEG} › [Voos (AirLabs)]",
        "football": f"{INTEG} › js:document.querySelector('cronologia-app')._saveFootballKey('0123456789abcdef') › js:document.querySelector('cronologia-app')._pickFootballTeam('10') › ~4500 › [Futebol]",
        "vacinas": f"{OPTIONS} › +Vacinas › Mais › Família › [Vacinas]",
        "medidas": f"{OPTIONS} › +Peso, pressão e febre › Mais › Família › [Peso, pressão e febre]",
        "sensores-medidas": f"{OPTIONS} › +Peso, pressão e febre › +Trazer do celular › css:.cleaner-op .person-row:nth-of-type(2) › ~500",
        "noite": f"{INTEG} › +Mostrar no Agora quanto › css:#sono .person-row:nth-of-type(2) › ~500 › Usar as sugestões › ~300",
        "documentos": f"{OPTIONS} › +Documentos que vencem › Mais › Família › [Documentos que vencem]",
        "carro": f"{OPTIONS} › +Carro pelos quilômetros › Mais › Família › Novo carro",
        "diarista": f"{OPTIONS} › +Preparar a mensagem › [Dia da diarista]",
        "avisar-antes": "Adicionar › 1 hora › ^Avisar antes",
        "ja-avisa": "Mais › Calendários › Personalizar Pessoal › ^Mostrar na agenda",
        "hora-de-sair": f"{INTEG} › +Avisar a hora de sair › [Hora de sair]",
        "tempo": f"{INTEG} › +Mostrar o tempo nos compromissos › {PICK_WEATHER}('Estado', 'GO') › ~300 › {PICK_WEATHER}('Região', 'Centro Goiano') › ~500 › {PICK_WEATHER}('Cidade', '5208707') › ~300 › [Tempo]",
        "historico": "Recompensas › [Histórico]",
        "extrato": "Recompensas › [Extrato]",
        "demeritos": "Mais › Pontuação",
        "placar": f"{OPTIONS} › [Placar]",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório",
        "resolvia": f"{INTEG} › [Tarefas do ResolvIA]",
        "levar-resolvia": f"{INTEG} › ^Levar para o ResolvIA",
        "trazer-lista": f"{INTEG} › Trazer uma lista para o CronologIA",
        "preparar": f"{INTEG} › +Preparar festas e viagens › ^Preparar festas e viagens",
        "odisseia": f"{INTEG} › +Mostrar na agenda o que sai › [OdisseIA]",
        "memoria": "[MemorIA]",
        "como-se-faz": f"{INTEG} › +Como se faz › [MemorIA]",
        "comecar": "js:__stage.empty('cronologia') › [Vamos começar]",
        "amanha": "Limpar o ar-condicionado",
        "aparelho": "js:__stage.devices() › Mais › Rotinas › Editar Lavar a louça › css:[data-aparelho] button › Robô aspirador",
        "outro-aparelho": "js:__stage.devices() › Mais › Rotinas › Editar Lavar a louça › css:[data-aparelho] button › Outro aparelho › ~400 › Secadora › ~300 › Roupa seca › ^Quando",
        "comodos": "js:__stage.rooms() › Adicionar › Manutenção › Ex.: Trocar o filtro de água := Limpar o filtro do ar › Quarto › ^Cômodo",
    },
    "gerencia": {
        "cambio": "Mais › Bancos › Banco Lua › Global › css:[data-a=bc-global][data-k=debito_global] › ~500 › ^Quem tem conta neste banco",
        "cofrinhos": "Caixa › Fluxo › [Cofrinhos]",
        "mudancas": "Mais › Bancos › Banco Lua › Nome := Banco Lua Azul › =Escape",
        "nova-despesa": "Caixa › Adicionar › Ex.: Mercado := Mercado",
        "selecionar": "Caixa › Selecionar › Mercado › Internet",
        "categorias": "Caixa › Categorias",
        "fluxo": "Caixa › Fluxo",
        "fixos": "Mais › Fixos",
        "descontos": "Mais › Fixos › Salário › ^Descontos na fonte",
        "parcelas": "Caixa › Adicionar › Parcelado › ^Repetir",
        "a-vista": "Mais › Índices › Fazer a conta › Preço à vista := 120000 › Parcelas := 10 › Cada parcela := 13200",
        "codigo": "Caixa › Adicionar › Débito ou Pix › A pagar › Código do boleto ou do Pix › ^Código do boleto",
        "dividir": f"{OPTIONS} › +Dividir gastos › Caixa › Adicionar › +Dividir este gasto › ^Opções",
        "reembolsos": f"{OPTIONS} › +Reembolsos › Mais › Reembolsos",
        "imposto": "Caixa › Adicionar › Saúde › +Abate no imposto › ^Opções",
        "ajustar-saldo": "Caixa › Ajustar saldo",
        "atrasadas": "js:__stage.late() › Caixa › Filtros › A pagar e receber › Resolver várias atrasadas › Academia › Dentista",
        "dia-a-dia": "Caixa › Fluxo › ^Saldo em caixa",
        "fluxo-ajustes": f"{OPTIONS} › Num dia fixo › [Fluxo de caixa]",
        "aviso-contas": f"{OPTIONS} › +Avisar no celular#2 › ^O mês fecha",
        "bancos": "Mais › Bancos",
        "cartao": "Mais › Bancos › Banco Lua › Cartões",
        "indices": "Mais › Índices › [Índices de mercado]",
        "imposto-investimento": "Invest › LCI Coral › Imposto de renda › ^Aplicado em",
        "tabelas": f"{DATA} › [Tabelas]",
        "aporte": "Invest › [Aporte por mês]",
        "reserva": "Invest › [Reserva]",
        "financiamentos": f"{OPTIONS} › +Financiamentos › Mais › Financiamentos",
        "b3": f"{INTEG} › [Cotações da B3]",
        "funds": f"{INTEG} › +Acompanhar a cota › js:(Object.assign(GERENCIA_TESTE.S.fundos, {{ fundos: 2, dia: '2026-12-24' }}), GERENCIA_TESTE.render(), 1) › [Cota dos fundos]",
        "bens": f"{INTEG} › [Bens no InventarIA]",
        "ler-com-ia": "Adicionar › Ler com IA",
        "colar": "Caixa › Adicionar › Colar mensagem",
        "extrato": "Caixa › Adicionar › Trazer o extrato",
        "senhas": f"{INTEG} › Adicionar senha",
        "faturas-email": f"{INTEG} › +Ler as faturas do e-mail › [Faturas por e-mail]",
        "conta-de-email": f"js:{NO_HOME_ASSISTANT} › {INTEG} › +Ler as faturas do e-mail › E-mail := ana@gmail.com › ~300 › [Faturas por e-mail]",
        "compras-cartao": f"js:({NOTICE_SENSORS})() › {INTEG} › +Trazer as compras do aviso › ~300 › +Celular da Ana Última notificação › ~300 › [Compras do cartão]",
        "avisos-banco": f"{INTEG} › +Trazer as compras do aviso › js:({UNREAD_NOTICES})() › ~300 › css:[data-a=bank-notices] › ~400",
        "open-finance": f"{INTEG} › +Trazer o extrato sozinho › [Bancos pelo Open Finance]",
        "saldos": "Invest › Adicionar › Atualizar vários investimentos",
        "beneficios": "Mais › Benefícios",
        "procurar-beneficios": f"{OPTIONS} › +Procurar sozinho › [Benefícios]",
        "milhas": "Mais › Benefícios › Adicionar › Benefício › Milhas › ^Tipo",
        "ganhar-mais": "Mais › Benefícios › [Para ganhar mais]",
        "dicas": "[Dicas de economia]",
        "oportunidades": "Mais › Índices › ^Oportunidades",
        "promocoes": "Mais › Benefícios › [Assinaturas em promoção]",
        "luz": f"{INTEG} › ^Conta de luz",
        "luz-horario": f"{INTEG} › +Comparar com a luz por horário › ^Comparar com a luz",
        "salario-hora": f"{INTEG} › +Atualizar o fixo pelas horas › [Salário por hora]",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório › @relatorio",
        "outros-apps": f"{INTEG} › [Integrações com outros módulos]",
        "comecar": "js:__stage.empty('gerencia')",
        "compra-separada": "js:__stage.purchase() › Caixa › Procurar := 412,00 › ~400 › ^Saldo em caixa hoje",
        "previsto": "js:__stage.forecast() › [Gasto previsto no mês]",
        "reembolso-plano": f"{OPTIONS} › +Reembolsos › Caixa › Adicionar › Ex.: Mercado := Consulta no dentista › Saúde › +Vou pedir de volta › Plano de saúde › ^Opções",
        "tesouro-parado": "Mais › Índices › ~400 › js:__stage.staleRates() › ^IPCA+",
    },
    "inventaria": {
        "seguro": "Mais › Relatório › Filtros › Para o seguro",
        "mudancas": "Mais › Categorias › Eletrônicos › Azul › =Escape",
        "tipos": f"{OPTIONS} › [Inventário]",
        "zonas": f"{OPTIONS} › +Usar zonas › [Zonas]",
        "adicionar": "Adicionar",
        "novo-item": "Adicionar › Adicionar item › Ex.: Cafeteira := Batedeira planetária",
        "catalogar": "Adicionar › Catalogar itens com IA",
        "colar": "Adicionar › Adicionar item › Colar mensagem › Mensagem := Chegou a cafeteira, 350 reais, na cozinha",
        "ficha": "Mais › Itens › Geladeira frost free inox",
        "comodos": "Mais › Cômodos",
        "conferir": "Mais › Cômodos › Cozinha › Conferir",
        "etiqueta": "Mais › Cômodos › Cozinha › Imprimir etiqueta",
        "etiqueta-de-encostar": "Mais › Cômodos › Cozinha › Etiqueta de encostar",
        "buscar": "Buscar › Procurar := mesa",
        "juntar": "Mais › Itens › Selecionar › Mesa de jantar › Mesa bistrô › Juntar",
        "categorias": "Mais › Categorias",
        "bens": "Mais › Bens",
        "fipe": "Mais › Bens › Carro Exemplo › Editar › ^Tabela FIPE",
        "fipe-escolher": "Mais › Bens › Carro Exemplo › Editar › Escolher marca e modelo › ~400",
        "consumiveis": "Consumíveis",
        "consumivel": "Consumíveis › Pilhas AA",
        "gostos": "Consumíveis › Creme de barbear › Amei",
        "garantia": f"{OPTIONS} › +Avisar a garantia que vence › [Garantia]",
        "tabelas": f"{DATA} › [Tabelas]",
        "devolver": "Mais › Itens › Geladeira frost free inox › Editar › Comprei pela internet › Garantia até › ^Comprei pela internet",
        "quanto-dura": f"{OPTIONS} › [Quanto dura cada tipo]",
        "consertar": "Mais › Itens › Geladeira frost free inox › Consertar ou trocar?",
        "garantia-cartao": f"{INTEG} › +Valor de hoje › +Garantia do cartão › [GerencIA]",
        "nota-fiscal": "Adicionar › Nota fiscal",
        "nunca-controlar": f"{OPTIONS} › [Nota fiscal]",
        "anexos": "Mais › Itens › Geladeira frost free inox › ^Anexos",
        "vendas": "Mais › Itens › Bicicleta aro 29 › Pôr à venda › Preço de venda := 900 › Pôr à venda › =Escape › Mais › Vendas",
        "vender": "Mais › Itens › Bicicleta aro 29 › Pôr à venda",
        "emprestado": "Mais › Itens › Bicicleta aro 29 › Editar › Emprestado para › ^Emprestado para",
        "pesquisas": "Mais › Pesquisas da IA",
        "recursos": "Mais › Pesquisas da IA › Recursos",
        "precos": "Mais › Pesquisas da IA › Preços de mercado",
        "parecer": "Consumíveis › Creme de barbear › Avaliar com IA › ~3500 › ^Parecer da IA",
        "apps-celular": f"{OPTIONS} › +Usar os apps do celular › ~700 › css:label:has([data-sensor=\"sensor.celular_da_ana_app\"]) › ~500 › [Apps do celular]",
        "apps-computador": f"{OPTIONS} › [Apps do computador]",
        "manual-recall": f"{INTEG} › +Usar com o CorrerIA › ~300 › +Usar a busca com fonte › [Manual e recall]",
        "o-que-usa": f"{OPTIONS} › +Guardar as peças de cada item › Agora › Mais › Itens › Aspirador vertical › ^O que ele usa",
        "fotos-internet": f"{INTEG} › [SerpApi]",
        "aparelhos": f"{INTEG} › +Usar aparelhos do Home Assistant › ~700 › [Aparelhos do Home Assistant]",
        "relatorio": "Mais › Relatório",
        "comecar": "js:__stage.empty('inventaria') › ~1800",
        "novidades-item": "Mais › Itens › Smart TV › Buscar novidades › ~4000 › ^Novidades",
        "fotos-busca": "js:__stage.tables() › Mais › Itens › Mesa de jantar › Buscar na internet › ~4000",
        "tarefas-resolvia": f"{LINKED} › Mais › Itens › Geladeira frost free inox › ~400 › ^Tarefas no ResolvIA",
        "carro": f"{LINKED} › Mais › Bens › Carro Exemplo › ~400 › ^Carro no CronologIA",
        "compras-economia": f"{LINKED} › Consumíveis › Creme de barbear › ~400 › ^Compras no EconomIA",
        "nota-revisar": RECEIPT,
        "gasto-gerencia": f"{RECEIPT} › Prosseguir › ~600 › ^Conta / banco",
        "lista-comprada": f"{RECEIPT} › Prosseguir › ~600 › css:[data-nfce=salvar] › ~900",
    },
    "memoria": {
        "ordem": "Mais › Gráficos › Ordem dos cartões",
        "mudancas": "Blocos › Editar bloco › Azul › =Escape",
        "escrever": "Folhas › Semana › css:textarea.ink › Caixa de marcar › ~400",
        "links": "Folhas › Bolo de cenoura",
        "adicionar-link": "Opções da folha › Adicionar link",
        "wifi": "Folhas › Ideias para a casa › Opções da folha › Wi-Fi da visita › Nome da rede := Casa da Ana › Senha := bem-vindos",
        "caderno-aberto": "@largo › Tela cheia",
        "modo-de-ver": f"{OPTIONS} › [Modo de ver]",
        "procurar-fotos": f"{OPTIONS} › +Procurar nas fotos › [Procurar]",
        "abrir-sozinho": "Blocos › Editar bloco › ^Quando abrir sozinho",
        "periodos": f"{OPTIONS} › [Períodos do dia]",
        "seu-dia": "Blocos › [Seu dia]",
        "de-quem": "Blocos › Editar bloco › ^De quem é",
        "arquivar": "Blocos › Editar bloco › +Arquivar › ^Opções",
        "categorias": "Mais › Categorias",
        "folhas": "Folhas",
        "nova-folha": "Adicionar",
        "colar": "Adicionar › Colar mensagem",
        "receita": f"{OPTIONS} › +Receita da internet › Agora › Adicionar › Receita da internet",
        "cardapio": "Blocos › Editar bloco › +Cardápio da semana › Salvar › Diário de Ana › Cardápio",
        "cardapio-repetir": "Blocos › Editar bloco › +Cardápio da semana › Salvar › js:__stage.pastMenus() › Diário de Ana › Cardápio › Repetir uma semana",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório",
        "inventaria": f"{INTEG} › +Cômodos do InventarIA › [InventarIA]",
        "gravar": f"{INTEG} › +Gravar conversa › Agora › Adicionar › Gravar conversa",
        "comecar": "js:__stage.empty('memoria') › [Vamos começar]",
        "telefones": "js:__stage.page('Contatos da casa\\nEncanador: (51) 99999-1234\\nEletricista: (51) 3333-0000\\nGás: 0800 000 1234') › Folhas › Contatos da casa",
        "foto-na-folha": "js:__stage.page('Vaso da varanda\\n[Foto ab12cd3h]\\nRegar às segundas e quintas.\\nAdubar em março.') › Folhas › Vaso da varanda",
        "lista-compras": "js:__stage.shopping() › js:__stage.page('Panqueca\\nIngredientes:\\n- 2 xícaras de leite\\n- 200 g de farinha\\n- 3 ovos\\n- 1 colher de fermento\\n- queijo ralado') › Folhas › Panqueca › Opções da folha › Pôr na lista de compras › ~400",
        "gemini-notebook": f"js:__stage.sentBlock() › {INTEG} › +Usar com o CorrerIA › Blocos › Editar bloco › +Gemini Notebook › ^Opções",
        "mensagem-colada": "Adicionar › Colar mensagem › Mensagem := Beto: a reunião da escola ficou para quinta às 19h. Levar a carteirinha e o caderno novo. Ana: ok, eu levo › Ideias",
    },
    "economia": {
        "ordem": "Mais › Gráficos › Ordem dos cartões",
        "versoes": f"{DATA} › [Versões anteriores]",
        "atalho": f"{OPTIONS} › js:document.getElementById('opAtalho').hidden = false; document.getElementById('option-shortcut-c').value = '/app/a1b2c3d4_economia' › [Atalho no celular]",
        "novo-item": "Adicionar › Produto para := leite › ~600",
        "ver-como": "^Itens da lista",
        "comparar": "Comparar › ^Itens da lista",
        "codigo-barras": "Adicionar › Código de barras",
        "colar": "Adicionar › Colar mensagem",
        "listas": f"{OPTIONS} › +Listas › Agora",
        "lista-voz": f"{INTEG} › [Lista do Home Assistant]",
        "lista-opcoes": f"{OPTIONS} › +Já tem em casa › +Alergias da família › +Foto do que › ^Já tem em casa",
        "remedio-mais-barato": f"{OPTIONS} › +O mesmo remédio, mais barato › ^O mesmo remédio, mais barato",
        "tabelas": f"{DATA} › [Tabelas]",
        "reposicao": "Mais › Reposição › Adicionar",
        "reposicao-opcoes": f"{OPTIONS} › [Reposição]",
        "ofertas-lista": "Ofertas › ^Filtros",
        "tamanhos": "Comparar tamanhos (6) › ^Comparar tamanhos (6)",
        "similares": "Outras opções (6) › ^Outras opções (6)",
        "acoes": "Ações",
        "baixou": f"{OPTIONS} › +Item da lista baixou de preço › ^Item da lista baixou de preço",
        "preparacao": "Roteiro › [Preparação]",
        "comprar": "Roteiro › Comprar agora",
        "limite": f"{OPTIONS} › +Limite do mercado › ^Limite do mercado",
        "lojas": "Mais › Lojas",
        "cupons": "Ofertas › [Cupons e clubes]",
        "encarte": "Ofertas › Mercados",
        "online": "Ofertas › Online",
        "loja-acoes": "Mais › Lojas › Ações › ^Drogaria independente",
        "busca-precos": f"{OPTIONS} › [Busca de preços]",
        "fontes": f"{INTEG} › Mais fontes de preço › ^Mais fontes de preço",
        **{name: f"{INTEG} › Mais fontes de preço › {source} › js:document.getElementById('{status}').textContent = 'Desligado.' › ~300 › [Mais fontes de preço]"
           for name, source, status in (("tomtom", "TomTom", "tSt"), ("shopee", "Shopee", "shSt"), ("aliexpress", "AliExpress", "alSt"), ("serpapi", "SerpApi", "spSt"), ("brave", "Brave Search", "bSt"), ("instagram", "Instagram", "iSt"))},
        "casa": "Mais › Configurações › Casa",
        "combustiveis": "Mais › Combustíveis › Ver preços dos postos › ~900",
        "combustiveis-abasteci": "Mais › Combustíveis › Ver preços dos postos › ~900 › Abasteci › ~400",
        "combustiveis-opcoes": f"{OPTIONS} › [Combustíveis]",
        "alergias": f"{OPTIONS} › +Alergias da família › Agora › ~400 › ^Leite UHT integral",
        "setor": "Ações › ^Onde comprar",
        "foto-compra": f"{SHOP} › ^Café torrado e moído",
        "foto-grande": f"{SHOP} › Ver foto de Café Bom Dia 500 g › ~600",
        "historico-precos": f"{SHOP} › Histórico de preços › ^Café torrado e moído",
        "amados": f"{SHOP} › ^Leite UHT integral",
        "farmacia-popular": f"{SHOP} › O que levar › ~400",
        "escolher-marca": f"{SHOP} › js:[...document.querySelectorAll('details summary')].filter((n) => n.textContent.trim() === 'Ações').at(-1).click() › ~300 › Buscar item › ~900",
        "simular-carrinho": f"{SHOP} › Roteiro › Simular carrinho › ~600",
        "site-novo": f"{SHOP} › Ofertas › Mercados › ~400 › css:.cmp summary › ~300",
        "reclame-aqui": f"{SHOP} › Ofertas › Mercados › ~400 › css:.cmp summary › ~300 › Ofertão Exemplo › ~700",
        "mercado-livre": f"{SHOP} › {INTEG} › Mais fontes de preço › css:#h-ml › ~600 › js:document.getElementById('h-ml').scrollIntoView({{ block: 'start' }}) › js:scrollBy(0, -80)",
        "google-places": f"{SHOP} › {INTEG} › Mais fontes de preço › Google Places › ~700 › js:document.getElementById('gLimits').scrollIntoView({{ block: 'center' }})",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório",
    },
    "odisseia": {
        "mudancas": "Mais › Categorias › Clássicos › Azul › =Escape",
        "tmdb": f"{INTEG} › [Filmes e séries (TMDB)]",
        "igdb": f"{INTEG} › [Jogos (IGDB)]",
        "omdb": f"{INTEG} › [Notas dos filmes e das séries (OMDb)]",
        "controlar": f"{OPTIONS} › [O que controlar]",
        "guardar": f"{OPTIONS} › [Concluídos]",
        "sorteio": "O que ver hoje",
        "colecoes": "Adicionar › Coleções",
        "colar": "Adicionar › Colar mensagem",
        "midias": "Mídias",
        "categorias": "Mais › Categorias",
        "categorias-unicas": f"{OPTIONS} › +Categorias únicas › [Categorias]",
        "quem-ve": f"{OPTIONS} › [Quem vê]",
        "livro": "Mídias › O Farol das Marés",
        "kindle": f"{INTEG} › [Kindle]",
        "tabelas": f"{DATA} › [Tabelas]",
        "streamings": f"{OPTIONS} › [Streamings da casa]",
        "movie-night": f"{INTEG} › [O que vai sair do streaming]",
        "o-que-sai": f"{OPTIONS} › [O que sai]",
        "novidades-jogos": f"{OPTIONS} › +Novidades dos jogos › [Novidades dos jogos]",
        "free-games": f"{OPTIONS} › +Jogos grátis › Steam › GOG › itch.io › ~2700 › Agora › [Jogos grátis]",
        "lojas-jogos": f"{INTEG} › ^Lojas de jogos",
        "biblioteca": "Mais › Biblioteca",
        "precos-jogos": f"{INTEG} › [Preços dos jogos]",
        "jogo": "Mídias › Rio de Pedra",
        "graficos": "Mais › Gráficos",
        "relatorio": "Mais › Relatório",
        "importar-vistos": f"{DATA} › [Importar o que já vi]",
    },
    "correria": {
        "saiu": f"{OPTIONS} › ^Saiu e esqueceu ligado",
        "chegou": f"{OPTIONS} › ^Chegou em casa",
        "despertador": f"{OPTIONS} › ^Despertador de amanhã",
        "escolher-ronda": "Roteiros",
        "tabelas": f"{DATA} › [Tabelas]",
        "emails-governo": f"{INTEG} › ^E-mails do governo",
        "ordem": "Mais › Gráficos › Ordem dos cartões",
        "perguntas": "Perguntas prontas › Editar perguntas",
        "clipe": "Anexar",
        "mudancas": "Mais › Rondas › Editar › Objetivo := Deixar a casa em dia › =Escape",
        "adicionar": "Adicionar › CronologIA",
        "colar": "Sua pergunta := Põe na agenda: a consulta da Ana no dentista ficou para sexta, às 15h",
        "conversas": "Conversas",
        "casa": f"{INTEG} › [Casa]",
        "procurar": "Procurar › Procurar := luz › ~600",
        "gemini": f"{INTEG} › [Gemini]",
        "openrouter": f"{INTEG} › [OpenRouter]",
        "conector": "Mais › Configurações › MCP › ^Conectados",
        "ias-conectadas": f"{OPTIONS} › [IAs conectadas]",
        "outros-mcps": "Mais › Configurações › MCP › [Outros MCPs]",
        "google": f"{INTEG} › ^Conta do Google",
        "encomendas": "Mais › Encomendas",
        "rastreio": f"{INTEG} › [Rastreio de encomendas]",
        "watched-pages": "Mais › Páginas vigiadas › css:#pw-mudou summary",
        "followed-topics": "Mais › Assuntos acompanhados",
        "follow-topic": "Mais › Assuntos acompanhados › css:[data-a=tp-edit]",
        "notebook": f"{INTEG} › [Gemini Notebook]",
        "resumo": f"{OPTIONS} › [Resumo]",
        "avisos": f"{OPTIONS} › ^Avisos",
        "voz": f"{INTEG} › [Perguntar por voz]",
        "caixas": f"{INTEG} › [Caixas de som]",
        "air-quality": f"{INTEG} › +Mostrar a qualidade do ar › [Qualidade do ar]",
        "safe-browsing": f"{INTEG} › [Google Safe Browsing]",
        "tavily": f"{INTEG} › [Tavily]",
        "telegram": f"{INTEG} › +Usar o Telegram › [Telegram]",
        "radio-card": f"{INTEG} › +Usar a rádio › [Rádio]",
        "radio": f"{INTEG} › +Usar a rádio › css:.go-back › css:.more-list [data-a=tela-radio] › Procurar := samba › css:#radio-search .btn › ~400",
        "page-reader": f"{INTEG} › +Abrir páginas num navegador › [Leitor de página]",
        "alexa": "Mais › Alexa",
        "alexa-ajustes": f"{INTEG} › [Alexa]",
        "do-celular": f"{INTEG} › [Mandar do celular]",
        "programar": "Mais › Programar",
        "lista-rondas": "Mais › Rondas",
        "nova-ronda": "Mais › Rondas › Adicionar",
        "rondas-ajustes": f"{OPTIONS} › [Rondas]",
        "graficos": "Mais › Gráficos",
        "ano-da-casa": "Mais › O ano da casa",
        "relatorio": "Mais › Relatório",
        "tela-cheia": "@largo › Tela cheia › ~2500",
        "tela-cheia-ajustes": f"{OPTIONS} › ^Tela cheia",
        "quadros": "Mais › Quadros",
        "quadro-fotos": 'js:__stage.photoBoard() › Mais › Quadros › css:[data-aqui="qd-nova"] › css:#qd-pronto [data-v="fotos"] › Pasta da casa › ~400',
        "quadro-cardapio": "Mais › Gráficos › [Cardápio da semana]",
        "quadro-jogos-gratis": "Mais › Gráficos › [Jogos grátis e em promoção]",
        "quadro-proximo-jogo": "Mais › Gráficos › [Próximo jogo do time]",
        "quadro-assuntos": "Mais › Gráficos › [Assuntos acompanhados]",
        "quadro-limites": 'Mais › Quadros › css:[data-aqui="qd-nova"] › css:#qd-pronto [data-v="ar_casa"] › ~400',
        "youtube": f"{INTEG} › [YouTube]",
        "spotify": f"{FULL} › {PANEL}('Spotify') › ~1200",
        "spotify-ajustes": f"{INTEG} › js:window.abaNova.endereco = (path) => 'https://casa.exemplo' + path › Apagar o Client ID › ~400 › [Spotify]",
        "nasa": "@largo › Tela cheia › ~2500 › js:(" + NASA_BOARD + ")() › ~900",
        "conversas-ajustes": f"{OPTIONS} › [Conversas]",
        "decisao": "js:__stage.decision()",
        "analise": "js:__stage.review()",
        "golpe": "js:__stage.scam()",
        "como-faco": "js:__stage.howTo()",
        "foto": "js:__stage.photo()",
        **{f"pedir-{app}": f"js:__stage.asked('{app}')" for app in ("resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")},
        "chaves": f"js:__stage.keys() › {INTEG} › [Chaves para os módulos]",
        "comecar": "js:__stage.alone()",
        "dados-nao-abriram": "js:__stage.broken() › [Os dados não abriram]",
        "campo-obrigatorio": "Mais › Rondas › Adicionar › ~300 › css:.window-footer .btn.pri › ~400",
        "lista-modelos": f"js:__stage.keys() › {INTEG} › js:(() => {{ const s = document.getElementById('f-ch-gemini-model'); s.scrollIntoView({{ block: 'center' }}); s.focus(); }})() › =Enter › ~900",
        "modelo": f"js:__stage.leaving() › {INTEG} › [ChatGPT]",
        "openrouter-escolhas": f"js:__stage.openRouter() › {INTEG} › [OpenRouter]",
        "notebook-ligado": f"js:__stage.notebook() › {INTEG} › [Gemini Notebook]",
        "telegram-ligar": f"{INTEG} › +Usar o Telegram › Ligar Beto › ^Quem conversa",
        "compromissos-email": f"{INTEG} › ^Compromissos por e-",
        "casa-em-dia": "Mais › Gráficos › js:__stage.backup() › [Casa em dia]",
        "fotos": f"{FULL} › js:__stage.album() › ~900",
        "youtube-tela": f"js:__stage.youtube() › {FULL} › {PANEL}('YouTube') › ~900 › Link do vídeo ou o que procurar := receita de pão › css:#yt [data-a=yt-ir] › ~900",
        "youtube-limite": f"js:__stage.youtubeKey() › {INTEG} › [YouTube]",
        "radio-tela": f"{INTEG} › +Usar a rádio › css:.go-back › css:.go-back › {FULL} › {PANEL}('Rádio') › ~900",
        "whatsapp-conta": f"{WHATSAPP} › [WhatsApp]",
        "whatsapp-webhook": f"{WHATSAPP} › [Webhook na Meta]",
        "whatsapp-quem": f"{WHATSAPP} › [Quem conversa]",
        "tunel": "js:__stage.tunnel() › Mais › Configurações › MCP › [Conector MCP]",
        "agendas-google": f"js:__stage.calendars() › {INTEG} › [Conta do Google]",
        "agendas-outlook": f"js:__stage.calendars() › {INTEG} › [Conta do Outlook]",
        "chrome-virtual": f"js:__stage.chrome() › {FULL} › {PANEL}('YouTube') › ~900 › css:#yt [data-a=yt-modo] › ~2500",
    },
}
WITHOUT = {"resolvia": ["falar", "falar-ajustes"], "correria": ["conversar", "ligar-correria", "apagados"], "gerencia": ["apagados"], "economia": ["apagados", "quem-abre"],
           "odisseia": ["apagados", "clipe", "mais", "computador"]}  # o que a demonstração daquele app não mostra
SHOTS = {app: {**{n: s for n, s in COMMON.items() if n not in WITHOUT.get(app, [])}, **own} for app, own in SHOTS.items()}


def drawn_product(name):
    """Uma embalagem inventada, para a foto de um produto: cada nome tem a sua cor e o seu formato."""
    colors = ("#7a3b2e", "#2f6f8f", "#c8641b", "#5b7f3a", "#8a4f7d", "#b8912f")
    code, box = sum(map(ord, name)), {"leite": (110, 44, 80, 212), "papel": (54, 90, 192, 150), "creme": (40, 124, 220, 58)}.get(name.split("-")[0], (84, 52, 132, 200))
    x, y, w, h = box
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300"><rect width="300" height="300" fill="#f4f1ea"/><ellipse cx="150" cy="{y + h}" rx="{w / 2 + 14}" ry="9" fill="#dcd6c8"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{colors[code % len(colors)]}"/><rect x="{x}" y="{y + h * 0.36}" width="{w}" height="{h * 0.34}" fill="#fff8e6"/><circle cx="150" cy="{y + h * 0.53}" r="{h * 0.11}" fill="{colors[(code + 2) % len(colors)]}"/></svg>')


class Demo(http.server.SimpleHTTPRequestHandler):
    """A pasta da demonstração, com os nomes dos exemplos trocados (SWAP)."""

    def do_GET(self):
        if "/api/" in self.path and "foto" in self.path:  # a foto de um produto, desenhada (o EconomIA do manual_shots_shop.js)
            return self.answer("image/svg+xml", drawn_product(self.path.split("id=")[-1].split("&")[0]))
        app = next((name for name in SWAP if self.path.split("?")[0] == f"/apps/{module_id(name)}/"), None)
        if not app or not (Path(self.directory) / "apps" / module_id(app) / "index.html").is_file():
            return super().do_GET()
        text = (Path(self.directory) / "apps" / module_id(app) / "index.html").read_text(encoding="utf-8")
        for old, new in SWAP[app].items():  # nos três em Lit, o esbuild escreve o ç como \xE7
            text = text.replace(old, new).replace("".join(c if ord(c) < 128 else f"\\x{ord(c):02X}" for c in old), new)
        return self.answer("text/html; charset=utf-8", text)

    def answer(self, kind, text):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(text.encode())

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except ConnectionError:  # a página fechou no meio
            self.close_connection = True

    def log_message(self, *args):
        pass


class Missing(Exception):
    """O passo não achou o que procura na tela."""


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Demo, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/apps/"


def find(page, what, arg):
    return page.evaluate_handle(f"(t) => window.__shots.{what}(t)", arg).as_element()


def settle(page, ms=220):
    page.wait_for_timeout(ms)


def python_report(app, data=None):
    """O que o servidor do GerencIA e o do EconomIA responderiam, com as contas de verdade."""
    return subprocess.run([sys.executable, "-B", "-X", "utf8", ROOT / "tools" / "manual_shots_reports.py", app], input=json.dumps(data).encode(),
                          capture_output=True, check=True, timeout=60).stdout.decode()


def gerencia_report(page):
    page.evaluate("(h) => { document.getElementById('report-body').shadowRoot.innerHTML = h; }", python_report("gerencia", page.evaluate("() => GERENCIA_TESTE.S.d")))


def step(page, s):
    if s == "@largo":
        page.set_viewport_size({"width": 1180, "height": 760})
    elif s == "@relatorio":
        gerencia_report(page)
    elif s.startswith("~"):
        settle(page, int(s[1:]))
    elif s.startswith("="):
        page.keyboard.press(s[1:])
    elif s.startswith("js:"):
        page.evaluate(s[3:])
    elif s.startswith("css:"):
        page.locator(s[4:]).locator("visible=true").first.click()
    elif s.startswith("^"):
        el = find(page, "title", s[1:])
        if not el:
            raise Missing(s)
        el.evaluate("(n) => { n.style.scrollMarginTop = '72px'; n.scrollIntoView({ block: 'start', behavior: 'instant' }); }")
    elif " := " in s:
        name, value = s.split(" := ", 1)
        el = find(page, "field", name)
        if not el:
            raise Missing(s)
        el.fill(value)
    elif s.startswith("+"):
        found = page.evaluate_handle("(t) => window.__shots.toggle(t)", s[1:])
        el = found.as_element()
        if not el and found.json_value() != "on":
            raise Missing(s)
        if el:
            el.scroll_into_view_if_needed()
            el.click(force=True)
    else:
        el = find(page, "tap", s)
        if not el:
            raise Missing(s)
        el.scroll_into_view_if_needed()
        el.click()
    settle(page)


def clean(page):
    page.evaluate("() => window.__shots.clean()")


def photo(page, **where):
    settle(page, 350)
    clean(page)
    return page.screenshot(**where)


def capture(page, steps):
    """A imagem em PNG, depois dos passos."""
    *way, last = [s.strip() for s in steps.split(" › ")] if steps else [""]
    if not last.startswith("["):
        way, last = [*way, last] if last else way, ""
    for s in way:
        clean(page)
        step(page, s)
    clean(page)
    page.mouse.move(0, 0)
    if not last:
        return photo(page)
    settle(page)
    card = find(page, "card", last[1:-1])
    if not card:
        raise Missing(last)
    if card.evaluate("(n) => n.getBoundingClientRect().height") > TALLEST:
        step(page, "^" + last[1:-1])
        return photo(page)
    page.set_viewport_size({"width": WIDTH, "height": 1300})  # cabe inteiro, longe das barras do alto e de baixo
    card.evaluate("(n) => n.scrollIntoView({ block: 'center', behavior: 'instant' })")
    settle(page)
    r = card.evaluate("(n) => { const r = n.getBoundingClientRect(); return [r.y, r.height]; }")
    png = photo(page, clip={"x": 0, "y": max(0, r[0] - 12), "width": WIDTH, "height": r[1] + 24})
    page.set_viewport_size({"width": WIDTH, "height": HEIGHT})
    return png


def webp(page, png):
    """O próprio navegador converte: nada a instalar."""
    code = """async ([data, q]) => {
      const img = new Image(); img.src = 'data:image/png;base64,' + data; await img.decode();
      const c = document.createElement('canvas'), k = img.width > 1000 ? 0.66 : 1; // a do computador sai com 1040 px
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      const b = await new Promise((ok) => c.toBlob(ok, 'image/webp', q)), u = new Uint8Array(await b.arrayBuffer());
      let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192));
      return btoa(s);
    }"""
    out = b""
    for quality in (0.65, 0.5):
        out = base64.b64decode(page.evaluate(code, [base64.b64encode(png).decode(), quality]))
        if len(out) <= LIMIT:
            break
    return out


def browser(p):
    return p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])  # o Falar abre sem um microfone


@functools.cache
def house():
    """O que a demonstração não tem, com os números feitos pelas contas de verdade dos apps em Node."""
    numbers = subprocess.run(["node", ROOT / "tools" / "manual_shots_reports.mjs"], capture_output=True, check=True, timeout=60, encoding="utf-8").stdout
    return f"window.__reports = {numbers};\nwindow.__charts = {python_report('economia')};\n" + "".join((ROOT / "tools" / f"manual_shots_{part}.js").read_text(encoding="utf-8") for part in ("house", "shop", "stages"))


def open_app(b, base, app, now="", scheme="dark", running=False):
    """O app numa casa nova: outro contexto do navegador, sem nada guardado da imagem de antes. now: a hora em que o relógio fica parado ou, com o running, de onde ele anda."""
    c = b.new_context(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=SCALE, color_scheme=scheme, locale="pt-BR", timezone_id="America/Sao_Paulo",
                      reduced_motion="reduce", bypass_csp=True, permissions=["microphone", "camera"])
    c.set_default_timeout(4000)
    c.set_default_navigation_timeout(20000)
    if now:
        (c.clock.set_system_time if running else c.clock.set_fixed_time)(now)
    c.add_init_script(JS + house())
    page = c.new_page()
    answer = page.goto(f"{base}{module_id(app)}/")
    if not answer or not answer.ok:  # sem a página, quem mede ou compara não acharia nada de errado
        raise SystemExit(f"A pasta não tem a demonstração do {app}: rode antes o tools/build.py e o site/demo/build.py, com ela")
    settle(page, 600)
    page.evaluate("() => window.__house()")
    settle(page, 300)
    return page


def green_day():
    """O último dia do verde, às 10h. A cor do módulo muda todo dia (a volta das 11 cores), e as imagens do manual são todas do verde de 29/12/2026: noutro dia, metade sairia de outra cor."""
    today = datetime.date.today()
    return f"{today - datetime.timedelta(days=(today - datetime.date(2026, 12, 29)).days % 11)}T10:00:00-03:00"


def unknown(wanted):
    """O que se pediu e não está na tabela: um nome errado não fotografaria nada, sem dizer."""
    return sorted(set(wanted) - set(SHOTS) - {f"{app}/{name}" for app, shots in SHOTS.items() for name in shots} - {f"correria/{name}" for name in manual_shots_site.NAMES})


def shoot(folder, wanted):
    """Cada imagem abre o app de novo: uma não muda a outra."""
    from playwright.sync_api import Error, sync_playwright
    base, bad, total, now = serve(folder), [], 0, green_day()
    with sync_playwright() as p:
        b = browser(p)
        plain = b.new_page()
        for app, shots in SHOTS.items():
            for name, steps in shots.items():
                if wanted and app not in wanted and f"{app}/{name}" not in wanted:
                    continue
                page = open_app(b, base, app, now="" if app == "correria" else now, running=True)  # a casa do CorrerIA tem cor fixa
                try:
                    data = webp(plain, capture(page, steps))
                    (ROOT / "apps" / app / "docs" / f"{name}.webp").write_bytes(data)
                    total += len(data)
                except (Missing, Error) as e:
                    bad.append(name)
                    print(f"não deu: {app}/{name}: {str(e).splitlines()[0]}", flush=True)
                page.context.close()

        def save(name, png):
            (ROOT / "apps" / "correria" / "docs" / f"{name}.webp").write_bytes(webp(plain, png))

        site = {name for name in manual_shots_site.NAMES if not wanted or "correria" in wanted or f"correria/{name}" in wanted}
        if site:
            manual_shots_site.shoot(p, folder, site, {"phone": {"width": WIDTH, "height": HEIGHT}, "computer": {"width": 1180, "height": 760}, "scale": SCALE}, save)
        b.close()
    print(f"{total / 1e6:.2f} MB")
    return 1 if bad else 0


def look(folder, app, steps):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = browser(p)
        page = open_app(b, serve(folder), app)
        for s in [s.strip() for s in steps.split(" › ") if s.strip()]:
            step(page, s)
        print(page.evaluate("() => window.__shots.outline()"))
        b.close()


def check():
    """As imagens dos manuais e dos README contra as que existem e contra a tabela. As .png são de outro programa: apps/<app>/tools/readme_shots.py."""
    pages = [*ROOT.glob("apps/*/DOCS.md"), *ROOT.glob("apps/*/README.md")]
    cited = {m for f in pages for m in IMAGE.findall(f.read_text(encoding="utf-8"))}
    there = {(f.parts[-3], f.name) for ext in ("webp", "png") for f in ROOT.glob(f"apps/*/docs/*.{ext}")}
    table = {(app, f"{name}.webp") for app, shots in SHOTS.items() for name in shots} | {("correria", f"{name}.webp") for name in manual_shots_site.NAMES}
    wrong = [f"citada e não existe: {a}/{n}" for a, n in sorted(cited - there)] + [f"existe e ninguém cita: {a}/{n}" for a, n in sorted(there - cited)]
    wrong += [f"não está na tabela do manual_shots.py: {a}/{n}" for a, n in sorted(there - table) if n.endswith(".webp")]
    print("\n".join(wrong) or f"{len(there)} imagens, todas citadas")
    return 1 if wrong else 0


def main(args):
    if args == ["--check"]:
        return check()
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    folder, rest = Path(args[0]).resolve(), args[1:]
    if rest[:1] == ["--look"]:
        look(folder, rest[1], rest[2] if len(rest) > 2 else "")
        return 0
    if missing := unknown(rest):
        sys.exit(f"não está na tabela do manual_shots.py: {', '.join(missing)}")
    return shoot(folder, set(rest))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
