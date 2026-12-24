# PromoAudit Quest

[English](README.en.md) · [Política de spoiler](SPOILER.md) · [Do fork à descoberta](FORK.md) · [Academia](../docs/academia/LEIA.md)

Um jogo para aprender a ler regulamento, calcular, duvidar e refutar a si mesmo. Tudo com empresas inventadas, no terminal, no [portal](../portal/index.html) ou dentro da sua IA.

![Coleção de medalhas](../marca/quest/colecao.png)

```bash
promoaudit quest                       # seu percurso
promoaudit desafio                     # 18 promoções inventadas
promoaudit aprender 1                  # academia, do nível 1 ao 5
promoaudit quest 00 RESPOSTA           # trilha de enigmas, etapas 00 a 04
promoaudit quest OVO-01 RESPOSTA       # ovos escondidos
promoaudit quest dica OVO-01 --nivel 2 # três dicas por ovo
```

## Como se pontua

| O quê | Pontos |
|---|---|
| Desafio resolvido, qualquer que seja o desfecho certo | 100 |
| Nível da academia | 100 |
| Etapa da trilha ou ovo | 50 |
| Suspeita, denúncia, quantidade de envios | 0 |

Confirmar que uma promoção está regular vale o mesmo que achar uma diferença. Reconhecer que falta dado também. Errar e corrigir rende uma conquista oculta.

Há cinco níveis, 12 medalhas, 15 figurinhas, cinco troféus e cinco conquistas ocultas.

## O que está escondido, e por que contamos

Projeto de auditoria não deveria ter surpresa sem aviso. Há doze ovos: nos dois README, em dois arquivos de código, no documento de método, nos dados de teste, no portal, no histórico do Git, na linha de comando, no exemplo inventado, no certificado e no fluxograma. O décimo segundo junta três outros. Também existem dois comandos fora da ajuda, `girar` e `zen`.

- Nenhum ovo acessa a rede, altera cálculo, dado ou critério, nem contém instrução para agentes de IA.
- Nenhum dá pista sobre promoção real.
- Nenhum entra em relatório, minuta ou dossiê que você vá entregar a alguém.
- O texto dos enigmas é cifrado só para evitar spoiler. Quem quiser pode quebrar.

## Certificado, cópia e mural

```bash
promoaudit quest certificado --participante "Seu nome" --saida certificado.svg
promoaudit quest conferir certificado.svg
promoaudit quest exportar --saida percurso.json
promoaudit quest importar percurso.json
promoaudit quest mural --participante "Apelido" --saida apelido.json
```

O certificado traz uma credencial no formato Open Badges 3.0, assinada no seu computador. **Quem emite é você.** A assinatura mostra que o arquivo não mudou depois de criado; não é avaliação de terceiro, e quem controla o próprio computador pode forjar o percurso.

O percurso fica em `~/.promoaudit/quest.json`, com selo: alterado à mão, deixa de contar. Nada é enviado.

O [mural](../submissions/hall/LEIA.md) é voluntário: você manda um arquivo com apelido e contagem por pedido de mudança, e sai quando quiser. Não há ranking por suspeita nem prêmio por achar algo errado numa empresa.
