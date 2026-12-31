# EconomIA: os dados

Onde fica cada coisa e o que nunca se perde. As regras de todos estão na skill `data`. Os caminhos são a partir de `apps/economia/`.

- Exemplos, testes e docs nunca levam dados de uma casa de verdade: cidade «Exemplópolis», CEPs 01001-000 e 01000-000, coordenadas perto de -23,50 / -46,65, mercado «Solaris».
- Lojas, páginas e APIs só abrem pelo `internet.opener()` (todo IP `is_global`, cada redirecionamento conferido, só http e https); `OFERTAS_REDE_LOCAL=1` é só dos testes.
- **Os dados ficam no banco** `/data/economia.db`: `config`, `ofertas`, `comparacoes`, `precos_dia`, `pagos`, `gastos`, `combustivel`, `baixou` e `uso_ia` (o `DOCS`). O código os chama por um nome de arquivo: o `read_json` e o `write_json` de um deles vão ao banco (`OF_BANK`), e nunca se abre esse arquivo direto, nem com `os.path.exists` (`DATABASE.exists`). Trocar vários de uma vez (restaurar, começar do zero) é o `write_config(…, troca=True, dados=…)`, tudo ou nada. Um campo novo que mereça consulta entra no `VIEW_MODES`. Os outros arquivos do `/data` (chaves, guardados por uns dias, fotos) continuam arquivos.
- O histórico de preços (documento `precos_dia`) e os preços pagos (documento `pagos`) ficam fora do documento `config` (a página o regrava) e entram no backup, na restauração e no Começar do zero.
- `PUT /api/config` responde 409 com o `config` gravado quando a revisão da página não está no `DIARIO` nem veio da mesma página (`X-Pagina`); a página junta o que mudou por cima do gravado (`mergeThree`) e manda de novo.
- Rota que responde cedo (403, 409, «espere») lê ou descarta o corpo antes (`_small_body`, `descartar`, `_is_allowed`); senão a conexão cai no Windows. Gravação de JSON: trava por arquivo, atômica, `fsync`.
- O `config` que não abre nunca é gravado por cima: volta a versão boa mais nova, ou a cópia do dia do banco (`_open_config`, `_rollback_version`) ou a tela pede para restaurar. Toda leitura dele passa pelo `load_config`.
