# Comandos

[English](COMMANDS.en.md)

São 112, em português e inglês. No agente, você não precisa deles: peça com as suas palavras. No terminal: `python3 -m promoaudit COMANDO --help`.

Este arquivo é gerado por `scripts/gerar_docs.py`.

## Cadastro de promoções

| Comando | Em inglês | O que faz |
|---|---|---|
| `descobrir` | `discover` | Busca promoções na fonte oficial (SCPC) e guarda na base local |
| `buscar` | `search` | Procura na base local, sem usar a rede |
| `historico` | `history` | Promoções de uma promotora ao longo do tempo |
| `comparar` | `compare` | Compara promotoras pelos dados do SCPC |
| `monitorar` | `monitor` | Consulta de novo a fonte e mostra só o que mudou. Roda quando você pede |
| `aditamentos` | `amendments` | Mudanças observadas no cadastro de uma promoção |
| `tendencias` | `trends` | Evolução por ano, com teste de tendência quando há períodos suficientes |
| `carteira` | `watchlist` | Promoções que você acompanha: datas próximas, mudança no cadastro e dia sem extração regular |
| `proximos-sorteios` | `upcoming-draws` | Apurações que ainda vão acontecer, da mais próxima para a mais distante |
| `anomalias` | `anomalies` | Incoerências exatas no próprio cadastro, como soma e data |
| `dataset` | `export-data` | Exporta a base local filtrada |
| `mapa` | `map` | Quantas promoções alcançam cada estado |
| `mercado` | `market` | Resumo por modalidade, situação, valor e promotora |

## Auditoria e investigação

| Comando | Em inglês | O que faz |
|---|---|---|
| `regulamento` | `rules` | Lê regulamento em PDF, HTML ou texto, ou transcrição em SRT ou VTT, e aponta onde cada tema aparece |
| `metadados` | `metadata` | Datas, programa e revisões gravados em PDF, foto ou vídeo. Só indício: metadado se perde e se altera |
| `comparar-regulamentos` | `compare-rules` | Mostra o que mudou entre duas versões de um regulamento, item a item |
| `cronologia` | `timeline` | Ordena as datas da promoção e aponta sequência que não fecha |
| `calcular` | `calculate` | Calcula o número de referência com a regra declarada |
| `conferir-numeros` | `check-my-numbers` | Confere os seus números da sorte. Não guarda nada |
| `meus-numeros` | `my-numbers` | Cofre local: guarda seus números e notas, confere e calcula a sua chance. Nada sai deste computador |
| `midia` | `media` | Lê foto, PDF escaneado, áudio e vídeo com programas do seu computador; nada é enviado |
| `contradicoes` | `contradictions` | Confronta o que vídeo, anúncio, regulamento e carrinho dizem sobre o mesmo ponto |
| `condicoes-necessarias` | `necessary-conditions` | O que teria de ser verdade para a regra levar ao número divulgado, e quais documentos mostram isso |
| `cenarios` | `scenarios` | Matriz de hipóteses que coexistem, com condição, contraevidência e documento que decide |
| `documentos-necessarios` | `needed-documents` | O que pedir, do mais barato ao mais caro, e o que cada documento decide |
| `equidade` | `fairness` | Chance de cada número numa distribuição informada: regiões de atração, concentração, Gini, entropia |
| `emissao` | `ticket-count` | O que a quantidade de bilhetes da extração faz com a regra: números que nunca saem e chances desiguais, em conta exata |
| `hipoteses-rivais` | `rival-hypotheses` | Põe hipóteses lado a lado: o que cada evidência separa, quanto a conclusão muda com o que se supõe e de qual evidência ela depende |
| `proximo-documento` | `next-document` | Qual documento pedir primeiro: informação esperada, em bits, por custo |
| `regra-provavel` | `infer-rule` | Procura, entre leituras vizinhas da regra, as que reproduzem os resultados de várias extrações |
| `laboratorio` | `lab` | Testes, intervalos, simulação, poder e limites sem o dado que falta: binomial, fisher, mcnemar, permutacao, bootstrap, efeito_minimo, tamanho_pareado, calibracao, dispersao, limites_media, limites_da_chance |
| `sensibilidade` | `sensitivity` | Como a concentração muda com a quantidade distribuída em sequência |
| `contraevidencias` | `counter-evidence` | O que o cadastro oficial guardado mostra em sentido contrário a uma suspeita |
| `estatistica` | `stats` | Testes com hipóteses explícitas |
| `investigar` | `investigate` | Conduz a investigação: diz a próxima busca e registra o que foi achado |
| `hipoteses` | `hypotheses` | Mostra as hipóteses e o que decide cada uma |
| `refutar` | `refute` | Lista o que ainda precisa ser tentado para derrubar a conclusão |
| `verificar` | `verify` | Confere uma resposta: forma, coerência e cálculo refeito |
| `relatorio` | `report` | Gera relatório com fatos, cálculo, hipóteses e lacunas |
| `evidencia-minima` | `minimal-evidence` | O pedido mais barato que decide cada hipótese, e o que já dá para concluir com dado incompleto |
| `defesa` | `best-defense` | Monta a melhor explicação regular ainda de pé, inclusive engano de quem audita, e o que a derrubaria |
| `leituras` | `readings` | Compara interpretações de uma regra ambígua e diz se a diferença muda o resultado |
| `fontes-independentes` | `source-independence` | Junta fontes que repetem a mesma origem e conta quantos apoios restam |
| `ao-longo-do-tempo` | `over-time` | Compara promoções já examinadas: mudanças de mecanismo e recorrência, com as regulares na conta |
| `versoes-arquivadas` | `archived-versions` | Lista versões antigas de uma página no Internet Archive, separadas pelo conteúdo |

## Evidências

| Comando | Em inglês | O que faz |
|---|---|---|
| `evidencias` | `evidence` | Cria ou confere um manifesto SHA-256 |
| `certificar` | `stamp` | Carimba o hash no OpenTimestamps ou atualiza uma prova (opcional; usa a rede) |
| `validar-prova` | `verify-proof` | Confere uma prova .ots |
| `dossie` | `dossier` | Monta relatório, memória, cenários, matriz, gráficos, textos, programa que refaz a conta e manifesto. Não envia |
| `prontidao-protocolo` | `filing-readiness` | Confere texto e anexos antes de você protocolar: limites do portal, menções sem anexo, repetidos, lacunas |

## Direitos e canais

| Comando | Em inglês | O que faz |
|---|---|---|
| `juridico` | `legal` | Informação legal geral sobre um tema |
| `legislacao` | `law` | Normas do registro, com filtro por data |
| `direitos` | `rights` | Direitos de quem participa, com a norma |
| `jurisprudencia` | `caselaw` | Decisões conferidas em fonte oficial. Fora desta lista, o programa não cita |
| `denuncia` | `report-channel` | Indica o canal certo para cada tipo de achado; nem todo achado é denúncia |
| `canais-oficiais` | `official-channels` | Todos os canais oficiais, com competência e endereço |
| `falabr` | `ombudsman` | Rascunho de manifestação para o Fala.BR. Não envia |
| `lai` | `foia` | Rascunho de pedido de acesso à informação. Não envia |
| `procon` | `consumer` | Rascunho de reclamação ao Procon. Não envia |
| `notificacao` | `notice` | Rascunho de pedido de providência à empresa. Não envia |
| `esclarecimento` | `clarification` | Rascunho de pedido de esclarecimento à promotora. Não envia |
| `prazos` | `deadlines` | Estima prazos de resposta |
| `assistencia` | `legal-aid` | Onde buscar ajuda jurídica de verdade |
| `caso-administrativo` | `administrative-case` | Acompanha uma manifestação: protocolo, prazos, exigências, comprovantes, resposta e complemento. Não consulta nem envia |
| `correspondencia` | `correspondence` | Mensagem formal a empresa ou órgão: confere o endereço, redige, pede sua aprovação e registra a prova. Quem envia é o seu e-mail, não o PromoAudit |

## Cupons e ofertas

| Comando | Em inglês | O que faz |
|---|---|---|
| `cupom` | `coupon` | Cupons públicos registrados de uma empresa |
| `descontos` | `discounts` | Cupons registrados e promoções com prêmio da empresa |
| `testar-cupom` | `check-coupon` | Confere um cupom conhecido contra as regras declaradas. Não testa na loja |
| `economizar` | `save` | Acha a combinação permitida mais barata |
| `combinar-cupons` | `stack-coupons` | Diz quais cupons podem ser usados juntos |
| `auditar-preco` | `audit-price` | Compara o preço 'de' anunciado com o praticado antes da oferta |
| `auditar-checkout` | `audit-checkout` | Refaz a conta do carrinho e aponta o que não fecha |
| `falhas-promocionais` | `offer-flaws` | Incoerências nas regras da oferta, ou a regra que explica descontos observados |
| `comparar-ofertas` | `compare-offers` | Ordena ofertas pelo custo efetivo por unidade |

## Preços

| Comando | Em inglês | O que faz |
|---|---|---|
| `historico-precos` | `price-history` | Guarda preços observados e analisa a evolução |
| `desconto-real` | `real-discount` | Compara o desconto anunciado com a economia de verdade |
| `blackfriday` | `black-friday` | Compara a oferta do evento com o preço de antes dele |
| `fake-promocao` | `check-ad-claim` | Diz o que reunir e como conferir cada tipo de alegação de anúncio |
| `padroes-comerciais` | `dark-patterns` | Lê páginas que você salvou e aponta opção já marcada, custo que só surge no fim, urgência e escassez repetidas |
| `fake-urgencia` | `check-urgency` | Vê se o contador da oferta recomeça |
| `fake-estoque` | `check-stock-claim` | Vê se a alegação de últimas unidades muda com o tempo |
| `monitorar-preco` | `watch-price` | Registra o preço de hoje e compara com o anterior e com o seu alvo. Roda quando você pede |
| `melhor-momento` | `best-time` | Meses que se repetiram mais baratos, se houver histórico para isso |
| `auditar-loja` | `audit-store` | Junta conferências já feitas numa loja, regulares inclusive |
| `fake-preco` | `check-price-claim` | Vê se o preço 'de' já foi praticado (mesma conta de auditar-preco) |

## Lógica de descontos

| Comando | Em inglês | O que faz |
|---|---|---|
| `simular-checkout` | `simulate-checkout` | Calcula o carrinho esperado por uma política, em simulação local |
| `validar-desconto` | `validate-discount` | Compara o total cobrado com o esperado pela política |
| `vulnerabilidades-cupons` | `coupon-flaws` | Procura falhas na lógica de descontos, em simulação local |
| `contraexemplo-cupom` | `coupon-counterexample` | Menor contraexemplo para uma propriedade |
| `auditar-cupom` | `audit-coupon` | Junta incoerências das regras e contraexemplos da simulação |
| `fuzz-cupons` | `fuzz-coupons` | Gera vetores de teste para a empresa rodar no ambiente dela, ou confere os resultados. Não se conecta a sistema nenhum |
| `reportar-vulnerabilidade` | `report-flaw` | Relato privado para a empresa. Não envia |

## Divulgação responsável

| Comando | Em inglês | O que faz |
|---|---|---|
| `divulgacao-responsavel` | `responsible-disclosure` | Política e passos antes de divulgar |
| `validar-evidencias` | `validate-evidence` | Confere tipo, fonte, data e hash de cada evidência e as citações legais |
| `classificar-achado` | `classify-finding` | Diz o nível máximo que as evidências sustentam |
| `contraditorio` | `right-of-reply` | Prepara o pedido de esclarecimento à empresa. Não envia |
| `compartilhar-descoberta` | `share-discovery` | Confere e monta um rascunho bilíngue. Não publica |
| `calibrar` | `calibrate` | Aponta frases mais fortes do que as evidências sustentam |

## Para quem organiza

| Comando | Em inglês | O que faz |
|---|---|---|
| `preauditoria` | `pre-audit` | Procura lacunas no regulamento antes de publicar |
| `compliance` | `compliance-check` | Mesma lista, para rotina interna da promotora |
| `conformidade` | `conformity` | Mesma lista, para quem analisa promoção de terceiros |

## Comunidade

| Comando | Em inglês | O que faz |
|---|---|---|
| `jornalismo` | `press-kit` | Roteiro de apuração com contraditório |
| `descoberta` | `discovery` | Diz se um achado é inédito, reprodução independente ou refutação, e registra só neste computador |
| `desafio` | `challenge` | Desafios com promoções inventadas |
| `conquistas` | `badges` | Seu progresso, guardado só neste computador |
| `quest` | `game` | PromoAudit Quest: trilha, ovos, medalhas, certificado e mural voluntário. Tudo guardado só aqui |
| `aprender` | `learn` | Academia em cinco níveis: ler, comparar, calcular, concluir e refutar |
| `benchmark` | `eval` | Gera casos novos para medir uma IA, ou corrige as respostas dela |
| `contribuir` | `contribute` | Confere uma resposta antes de você enviar ao projeto |
| `explorar` | `explore` | Novos usos possíveis, com benefício, custo, risco e teste |

## Geral

| Comando | Em inglês | O que faz |
|---|---|---|
| `status` | `info` | Versão, pasta, base local e extras instalados |
| `ajuda` | `help` | Lista os comandos ou explica um deles |
