# Formato da resposta

Um arquivo JSON por interpretação. Exemplo completo: `examples/ficticio-lumen/resposta.json`.

| Campo | Conteúdo |
|---|---|
| `caso` | id do caso |
| `participante` | nome ou apelido público |
| `modelo` | modelo, versão e ferramentas, ou "cálculo manual" |
| `documentos_sha256` | hash de cada documento lido |
| `viu_resultado_publicado` | `true` ou `false` |
| `extracao` | número da extração usada |
| `regra` | ver abaixo |
| `numero_referencia` | saída do comando `apurar` |
| `justificativas` | lista de `{decisao, localizador}` |
| `ambiguidades` | leituras alternativas e lacunas |
| `limitacoes` | o que não foi possível verificar |

Opcionais, úteis para o benchmark: `prompt_sha256`, `custo`, `tempo_segundos`. Schema: `schemas/resposta.schema.json`.

## `regra`

**`componentes`**: partes do número, na ordem em que aparecem.

- `digitos`: lista de `{premio, posicao}`. `premio` 1 é o 1º prêmio. `posicao` conta **da direita**: 1 é o último dígito, 2 o penúltimo.
- `faixa`: `[mínimo, máximo]`, incluindo os dois.
- `ajuste`: `nenhum` ou `subtrair_ate_caber` (subtrai o tamanho da faixa até o valor caber).
- `largura`: opcional, quantidade de dígitos ao escrever.

**`busca`**: aproximação, ou `null` se o regulamento não previr.

- `unidade`: `numero` (percorre o número inteiro) ou o nome de um componente (só ele varia).
- `sentido`: `alternado`, `inferior` ou `superior`.
- `primeiro`: no alternado, qual lado vem antes.
- `circular`: se a busca dá a volta no fim da faixa.

Se a regra não couber neste formato, abra uma issue sobre o **formato**, sem revelar sua resposta.
