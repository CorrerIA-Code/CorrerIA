> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## Segurança

###### Menos: CorrerIA
O Home Assistant só deixa o {{nome}} abrir as pastas dele (`/data`, `share/{{app}}` e `media/{{app}}`), a Memória da IA (`share/familia`) e os avisos que os outros apps deixam em `share`. Nenhum outro programa roda dentro do app.
###### Só: CorrerIA
O Home Assistant só deixa o CorrerIA abrir as pastas dele (`/data`, `share/correria` e `media/correria`), a Memória da IA (`share/familia`), o certificado em `ssl`, só para ler, e o que os outros apps deixam em `share` para ele. O Chrome virtual só abre o perfil dele: não enxerga as outras pastas.
