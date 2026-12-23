# SPEC: método de auditor

O que não é conta de sorteio, mas não pode variar de um agente para outro. O agente pesquisa, lê e interpreta; `metodo.py` faz a parte exata.

| Capacidade | Comando | No agente | Garante | Não garante |
|---|---|---|---|---|
| Evidência mínima | `evidencia-minima` | `reproduce_draw`, `analise: evidencia_minima` | O pedido agregado mais barato que decide a regra declarada; limites exatos com dado parcial | Que a regra foi a aplicada |
| Melhor defesa | `defesa` | `analise: defesa` | Hipótese regular de pé ou nenhuma; engano simples de transcrição, com a chance de servir por acaso | Achar dois enganos juntos |
| Leituras da regra | `leituras` | `analise: leituras` | Se a ambiguidade muda o resultado, e com que frequência | Dizer qual leitura é a certa |
| Fontes independentes | `fontes-independentes` | `verify_evidence`, `metodo` | Junta cópia, mesmo site, citação e erro repetido | Achar texto muito reescrito |
| Ao longo do tempo | `ao-longo-do-tempo` | idem | Mudanças de mecanismo e recorrência, com as regulares na conta; sem taxa quando a escolha foi por suspeita | Causa ou intenção |
| Força da frase | `calibrar` | idem | Aponta palavra acima do nível das evidências | Pegar insinuação |
| Caso administrativo | `caso-administrativo` | `investigate_gap`, `manifestacao` | Protocolo, prazos, exigências, comprovantes com hash, cada pedido ao lado do trecho, minuta de complemento | Interpretar o trecho, consultar o portal ou enviar |
| Correspondência formal | `correspondencia` | idem | Endereço coerente, aprovação da pessoa, sem repetição nem massa, prova do que saiu | Que o destinatário leu; ver [CORRESPONDENCIA](CORRESPONDENCIA.md) |
| Novidade | `descoberta` | idem; registrar é só no terminal | Mesmo reconhecimento para regular, divergente e refutação | Que o achado está certo |
| Versões antigas | `versoes-arquivadas` | `find_regulation`, `versoes` | Separa versões pelo conteúdo | Que a cópia existe |
| Investigação cega | `investigar --cego` | `investigate_gap`, `cego` | O número é selado antes do passo que mostra o divulgado | Que ninguém o conhecia |
| Pacote cego | `python harness/quest.py cego PASTA TERMOS` | só para quem organiza | Acha a resposta em nome, texto e zip | Dica indireta, texto em imagem |

## Evidência mínima

Para cada busca possível, a condição é que certos números não fossem elegíveis: uma lista de intervalos. Com `maior`, `menor`, `total` e contagens por faixa, calcula-se o mínimo e o máximo de elegíveis nesses intervalos.

- Mínimo acima de zero: a hipótese caiu.
- Máximo zero: a condição está satisfeita.
- No meio: em aberto, e a ferramenta diz qual agregado fecha.

O pedido não envolve dado pessoal. O custo é ordem de preferência: agregado antes de ata, ata antes de lista.

## Medição

`python -m harness.metodo` sorteia mundos e compara com oráculos escritos à parte. Os resultados estão em [TESTES](../docs/TESTES.md).
