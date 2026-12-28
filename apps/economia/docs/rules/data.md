# EconomIA: os dados

Onde fica cada coisa e o que nunca se perde. As regras de todos estão na skill `data`. Os caminhos são a partir de `apps/economia/`. Entre parênteses, a versão em que a regra nasceu.

- Exemplos, testes e docs nunca levam dados da casa do dono: cidade «Exemplópolis», CEPs 01001-000 e 01000-000, coordenadas perto de -23,50 / -46,65, mercado «Solaris».
- Lojas, páginas e APIs só abrem pelo `_abridor_internet` (todo IP `is_global`, cada redirecionamento conferido, só http e https); `OFERTAS_REDE_LOCAL=1` é só dos testes.
- **Os dados ficam no banco** `/data/economia.db`: `config`, `ofertas`, `comparacoes`, `precos_dia`, `pagos`, `gastos`, `combustivel`, `baixou` e `uso_ia` (o `DOCS`). O código continua dizendo o nome do arquivo de antes: o `ler_json` e o `gravar_json` de um deles vão ao banco (`DO_BANCO`), e nunca se abre esse arquivo direto, nem com `os.path.exists` (`BANCO.existe`). Trocar vários de uma vez (restaurar, começar do zero) é o `gravar_config(…, troca=True, dados=…)`, tudo ou nada. Um campo novo que mereça consulta entra no `VISOES`. Os outros arquivos do `/data` (chaves, guardados por uns dias, fotos) continuam arquivos.
- O histórico de preços (documento `precos_dia`) e os preços pagos (documento `pagos`) ficam fora do documento `config` (a página o regrava) e entram no backup, na restauração e no Começar do zero.
- `PUT /api/config` responde 409 com o `config` gravado quando a revisão da página não está no `DIARIO` nem veio da mesma página (`X-Pagina`); a página junta o que mudou por cima do gravado (`juntaTres`) e manda de novo.
- Rota que responde cedo (403, 409, «espere») lê ou descarta o corpo antes (`_corpo_pequeno`, `_descartar`, `_permitido`); senão a conexão cai no Windows. Gravação de JSON: trava por arquivo, atômica, `fsync`.
- O `config` que não abre nunca é gravado por cima: volta a versão boa mais nova, ou a cópia do dia do banco (`_abrir_config`, `_voltar_versao`) ou a tela pede para restaurar. Toda leitura dele passa pelo `ler_config`.
