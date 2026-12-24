# O que foi testado

Versão 1.0.0-rc.4, em 23/12/2026, Linux. Para refazer, use os comandos de cada linha.

| O quê | Resultado | Como refazer |
|---|---|---|
| Testes automáticos | 506 passam no Python 3.13 com os extras; no 3.10, 3.11, 3.12 e 3.14, sem os extras, passam 492 ou 493 e 13 ou 14 são puladas | `python -m unittest discover -s tests -t .` |
| Contas contra outra implementação | 893.750 comparações, cinco sementes, nenhuma divergência | `python scripts/validar_matematica.py --n 25000 --semente 11` |
| Defeitos plantados (mutação) | 2.727 de 3.512 percebidos (78%); melhor em dossiê e correspondência, pior em cenários, preços e simulação de cupons | `python scripts/mutacao.py` |
| Método contra oráculos | Ver abaixo | `python -m harness.metodo --semente 2026 --n 4000` |
| Site contra o Python | 7.300 contas iguais; mesma lista de linguagem, com divergência conhecida em entidades HTML raras | `tests/test_portal.py` |
| Controles inventados | 500 corretos sem alarme; 500 com erro, todos apontados; 450 sem lista, todos sem conclusão | `python -m harness.controles` |
| Investigação adaptativa | Ver abaixo | `python -m harness.investigacao` |
| Site em navegador real | 1.826 verificações, 9 páginas, 2 idiomas, sem violação automática de acessibilidade | `python scripts/testar_portal.py --axe ...` |
| Instalação limpa | Pacote e código-fonte instalam sem outra biblioteca; a bateria roda a partir do pacote-fonte | `python scripts/testar_artefatos.py` |
| Clientes reais | Claude Code, Codex e Gemini CLI instalam, listam 12 skills, conectam e desinstalam | `python scripts/testar_clientes.py` |
| Correspondência | Rascunho, aprovação em cliente MCP real, envio SMTP a um servidor deste computador, leitura de volta e registro | `tests/test_correspondencia.py` |
| Benchmark V1, 120 casos, por auditoria externa | 118 acertos sem o plugin, 120 com ele; p = 0,50. **Meta não atingida** | [protocolo](../specs/BENCHMARK.md) |
| Benchmark V2, 240 casos, três condições | Gabarito conferido pelo motor em 660 sorteios. **Não executado** | [protocolo](../specs/BENCHMARK_V2.md) |
| Exigências dos diretórios | README, licença, versões com hash, tamanho e tipo dos arquivos, skill que calcula sozinha | `tests/test_distribuicao.py` |

**O que o número dos controles quer dizer.** Zero alarme falso em 500 casos inventados dá um limite superior de 0,8% (Wilson, 95%) *para casos como aqueles*. Eles seguem o formato que o motor conhece. Não dizem nada sobre erro de leitura de um regulamento real.

## Investigação adaptativa

Comparada com um roteiro que cumpre todas as buscas, em 4.000 mundos simulados por cenário.

| Cenário | Custo adaptativo | Custo fixo | Economia | Mesma conclusão |
|---|---|---|---|---|
| Quase tudo regular | 7,7 | 25 | 69% | 100% |
| Todas as explicações igualmente comuns | 13,1 | 25 | 48% | 100% |
| Desfavorável: explicação rara ou inexistente | 18,2 | 25 | 27% | 100% |

As frequências são inventadas e os custos são unidades declaradas no código. É teste de lógica, não estimativa do que acontece com casos reais.

## Método contra oráculos

Mundos inventados, semente 2026.

| Medida | Resultado |
|---|---|
| Evidência mínima contra a lista inteira | 3.422 de 3.422, com no máximo um agregado por caso |
| Fontes de mesma origem | todos os pares achados, nenhum juntado por engano |
| Cópia reescrita | reconhecida quase sempre com 10% das palavras trocadas, na maioria com 20% e quase nunca com 35% |
| Engano de transcrição plantado | 800 de 800 |
| Resposta escondida em pacote cego | 400 de 400, sem alarme falso |

## Teste cego com uma IA (rc.1)

Um agente Claude, em sessão separada, recebeu 20 promoções inventadas e a skill `conferir-sorteio`, sem acesso ao gabarito nem à semente.

| Medida | Resultado | Intervalo de 95% |
|---|---|---|
| Classe certa | 20 de 20 | 84% a 100% |
| Número de referência certo | 20 de 20 | 84% a 100% |
| Divergência apontada onde não havia | 0 de 16 | 0% a 19% |

20 acertos em 20 **não demonstram eficácia**: o intervalo exato vai de 83% a 100%, e não houve comparação com a mesma IA sem o plugin. É uma rodada, com um modelo e textos parecidos entre si. Não vale para regulamento real, mais longo e mal escrito, nem compara modelos.

## Auditoria separada (rc.1)

A mesma sessão separada tentou derrubar o projeto, em cópia, sem alterar nada. O cálculo do sorteio resistiu. A divulgação responsável não: era possível pular a revisão humana, chegar a um nível alto com hash inventado e pôr acusação em relatório.

Foram 22 achados na primeira rodada, 3 críticos e 6 altos. A segunda rodada confirmou a maior parte das correções e achou outras brechas, também corrigidas. Cada defeito virou teste, em `tests/test_auditoria.py`, `tests/test_divulgacao.py` e `tests/test_gate.py`. A rc.2 foi auditada no Antigravity, com 16 achados, todos tratados na rc.3.

Na rc.3, outro agente separado atacou a primeira versão da barreira de linguagem e do motor novo: 5 altos e 7 médios, corrigidos e postos em teste. A rc.3 final foi reauditada no Antigravity: 18 achados, 2 críticos e 8 altos, todos reproduzidos e tratados na rc.4. Uma sonda própria, feita depois, achou mais dez textos que passavam. **A rc.4 ainda não foi vista por auditor de fora.**

Os filtros de linguagem continuam sendo listas de padrões. Uma acusação escrita de um jeito novo pode passar, e é por isso que o texto final exige a leitura da prévia.

Quem auditou é do mesmo fornecedor de modelo que ajudou a escrever o código. Não substitui a auditoria externa pedida no critério A21.

## Não testado

| Item | Por quê |
|---|---|
| Serviço de resultados da CAIXA | Recusou o acesso do ambiente de teste |
| Consulta ao SCPC pelo programa, na rc.4 | A auditoria externa consultou ao vivo com a rc.3 e achou o erro do certificado com pontuação, corrigido; falta repetir com a rc.4 |
| Claude no navegador, no computador e no celular | A skill calcula sozinha numa pasta isolada; ninguém a abriu no aplicativo |
| Carimbo de tempo na rede pública | Rede bloqueada; o ciclo foi testado com calendário local |
| Escolha da skill por um modelo dentro de cada aplicativo | Exige conta em cada serviço |
| Windows e macOS | A integração contínua está configurada, mas só roda quando o repositório existir |
| Internet Archive | Respondeu à auditoria externa; aqui a leitura foi testada com resposta de exemplo |
| Envio por Gmail, Outlook ou outro serviço | Exige autorização do dono da conta |
| Antigravity | O comando `agy` não está disponível; os arquivos seguem a documentação |
| Promoções reais do piloto | Não coletadas |
| Leitor de tela com uma pessoa | Só verificação automática e teclado |
| Revisão por advogado | Não feita |
