<p align="center"><img src="apps/correria/icon.png" width="96" alt=""></p>

<h1 align="center">CorrerIA</h1>

<p align="center"><b>Tudo num lugar só, em português.</b> A agenda, as tarefas, o dinheiro, as compras, o inventário, as anotações e os filmes, com uma IA que conhece tudo isso e resolve com você.</p>

- **Pergunte ou peça**: «o que vence esta semana?», «põe leite na lista», «quanto gastamos no mercado?». Por texto, por voz, pelo WhatsApp, pelo Telegram ou pela sua IA preferida.
- **Tire uma foto**: da nota fiscal, da fatura, do convite, da receita. A IA lê, e você só confere.
- **Em módulos**: use todos ou só os que quiser. Com o Home Assistant ou sem ele, no computador, no celular, na TV e no relógio.
- **Seus dados com você**: ficam no seu computador ou no seu servidor.

**[Veja a demonstração](https://correria-code.github.io/CorrerIA/)**, com pessoas e dados inventados. Não precisa instalar nada.

## <img src="apps/correria/docs/icons/layout-grid.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Os módulos

<table>
<tr>
<td width="25%" align="center" valign="top"><a href="apps/correria/README.md"><img src="apps/correria/icon.png" width="64" alt=""><br><b>CorrerIA</b></a><br><sub>A central: pergunte e peça a qualquer módulo, na Conversa, no WhatsApp ou na sua IA</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/cronologia/README.md"><img src="apps/cronologia/icon.png" width="64" alt=""><br><b>CronologIA</b></a><br><sub>A agenda, os remédios, as rotinas e as recompensas</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/resolvia/README.md"><img src="apps/resolvia/icon.png" width="64" alt=""><br><b>ResolvIA</b></a><br><sub>As listas de tarefas, com prazos, pontos e repetição</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/gerencia/README.md"><img src="apps/gerencia/icon.png" width="64" alt=""><br><b>GerencIA</b></a><br><sub>O dinheiro da casa: contas, cartões, investimentos, metas e benefícios</sub></td>
</tr>
<tr>
<td width="25%" align="center" valign="top"><a href="apps/inventaria/README.md"><img src="apps/inventaria/icon.png" width="64" alt=""><br><b>InventarIA</b></a><br><sub>O que a casa tem: itens, garantias, notas, manuais e consumíveis</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/economia/README.md"><img src="apps/economia/icon.png" width="64" alt=""><br><b>EconomIA</b></a><br><sub>A lista de compras com o melhor preço perto de você</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/memoria/README.md"><img src="apps/memoria/icon.png" width="64" alt=""><br><b>MemorIA</b></a><br><sub>Cadernos de anotação que abrem na hora certa</sub></td>
<td width="25%" align="center" valign="top"><a href="apps/odisseia/README.md"><img src="apps/odisseia/icon.png" width="64" alt=""><br><b>OdisseIA</b></a><br><sub>Filmes, séries, jogos e livros: o que ver e onde assistir</sub></td>
</tr>
</table>

Instale só o que quiser. Os módulos se acham sozinhos, e o que um usa do outro se escolhe em **Mais › Configurações › Integrações**.

## <img src="apps/correria/docs/icons/download.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Instalar

### No Home Assistant

Precisa do Home Assistant 2025.8 ou mais novo, com a Loja de aplicativos.

[![Adicionar o repositório ao Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FCorrerIA-Code%2FCorrerIA)

1. Toque no botão acima. Ou, no Home Assistant, abra **Configurações > Aplicativos > Loja de aplicativos**, toque no menu **⋮ > Repositórios** e cole `https://github.com/CorrerIA-Code/CorrerIA`.
2. Procure o módulo na loja, toque em **Instalar** e depois em **Iniciar**.
3. Ative **Mostrar na barra lateral**.

### Sem o Home Assistant

Tudo num endereço só, num computador seu ou num servidor alugado, com o Docker. O passo a passo está em [Sem o Home Assistant](apps/correria/DOCS.md#sem-o-home-assistant).

### No celular e no relógio Android

O aplicativo abre o CorrerIA em tela cheia, com os avisos. Ele precisa do CorrerIA instalado sem o Home Assistant e do Android 12 ou mais novo; o do relógio, do Wear OS. Veja [O aplicativo do Android](apps/correria/DOCS.md#o-aplicativo-do-android) e [O aplicativo do relógio](apps/correria/DOCS.md#o-aplicativo-do-relógio). Dentro do Home Assistant, use o aplicativo dele.

## <img src="apps/correria/docs/icons/book-open.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Documentação

- **O manual de cada módulo** é o `DOCS.md` dele, o mesmo da aba **Documentação** no Home Assistant. Na Conversa de cada um, pergunte «como faço para…?»: a resposta sai dali.
- **Por assunto**: o [índice da documentação](docs/README.md). O que vale para todos os módulos está escrito uma vez só.
- **O que mudou**: o `CHANGELOG.md` de cada módulo e, na tela, **Mais › Sobre**.

## <img src="apps/correria/docs/icons/folder.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Como o repositório é organizado

| Pasta | O que tem |
|---|---|
| `apps/` | os módulos, cada um com o servidor, a interface, os testes e o manual |
| `extras/` | os programas à parte que o CorrerIA usa quando estão instalados |
| `shared/` | o código comum aos módulos |
| `site/` | a versão sem o Home Assistant e a demonstração |
| `android/` | os aplicativos para celular e relógio |
| `tools/` | os scripts de build, testes e verificação |
| `docs/` | a documentação de uso e a técnica |

Para desenvolver, comece pelo [AGENTS.md](AGENTS.md).

## <img src="apps/correria/docs/icons/heart.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Créditos

- [Lit](https://lit.dev), a base das telas do CronologIA, do ResolvIA e do MemorIA (BSD-3-Clause).
- [Lucide](https://lucide.dev), os ícones (ISC).
- [Barlow](https://fonts.google.com/specimen/Barlow), [Barlow Condensed](https://fonts.google.com/specimen/Barlow+Condensed) e [Caveat](https://fonts.google.com/specimen/Caveat), as letras (SIL Open Font License).
- [neko](https://github.com/m1k1o/neko), o Chrome virtual do CorrerIA (Apache-2.0).
- [mcp-brasil](https://github.com/Mcp-Brasil/mcp-brasil), o programa por dentro do extra MCP Brasil (MIT).
- Os dados de cada módulo (TMDB, IGDB, Banco Central, ANP, Open Food Facts e outros) estão no manual dele.

Licença: PolyForm Strict 1.0.0 (ver o código e usar sem fins comerciais; não vender, não distribuir, não modificar). Veja o [LICENSE](LICENSE). O que é de terceiros segue a licença de cada um: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Achou uma falha de segurança? Veja o [SECURITY.md](SECURITY.md). Quer contar um problema ou uma ideia? Veja [como contribuir](CONTRIBUTING.md). O que funciona para quem usa teclado ou leitor de tela: [acessibilidade](ACCESSIBILITY.md).

Feito por **CorrerIA Code**.
