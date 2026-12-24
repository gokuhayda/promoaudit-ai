# O que foi testado

[Summary in English](TESTS.en.md)

Versão 1.0.0, em 24/12/2026. Linux, salvo onde a linha diz outra coisa. Para refazer, use os comandos de cada linha.

| O quê | Resultado | Como refazer |
|---|---|---|
| Testes automáticos | 695 passam no Python 3.13 com os extras, no Linux. Sem os extras, rodam 686 e nenhuma falha; umas 19 são puladas por falta de biblioteca opcional. **Windows, macOS e Linux passam no GitHub Actions**, com e sem extras | `python -m unittest discover -s tests -t .` |
| Contas contra outra implementação | 893.750 comparações, cinco sementes, nenhuma divergência | `python scripts/validar_matematica.py --n 25000 --semente 11` |
| Defeitos plantados (mutação), medida na rc.5 | 3.275 de 3.663 percebidos (89%) nos módulos que já existiam na rc.4, onde eram 78%; dossiê, 97%; 1.301 de 1.435 (91%) nos módulos novos. Pior em linguagem (77%), quase tudo faixa de caractere e teto de tamanho | `python scripts/mutacao.py --amostra 100000` |
| Método contra oráculos | Ver abaixo | `python -m harness.metodo --semente 2026 --n 4000` |
| Site contra o Python | 7.300 contas iguais; mesma lista de linguagem, com divergência conhecida em entidades HTML raras | `tests/test_portal.py` |
| Controles inventados | 500 corretos sem alarme; 500 com erro, todos apontados; 450 sem lista, todos sem conclusão | `python -m harness.controles` |
| Investigação adaptativa | Ver abaixo | `python -m harness.investigacao` |
| Site em navegador real | 2.252 verificações, 11 páginas, 2 idiomas, sem violação automática de acessibilidade | `python scripts/testar_portal.py --axe ...` |
| Instalação limpa | Pacote e código-fonte instalam sem outra biblioteca; a bateria roda a partir do pacote-fonte | `python scripts/testar_artefatos.py` |
| Clientes reais | Claude Code, Codex e Gemini CLI instalam, listam 12 skills, conectam e desinstalam | `python scripts/testar_clientes.py` |
| Correspondência | Rascunho, aprovação em cliente MCP real, envio SMTP a um servidor deste computador, leitura de volta e registro | `tests/test_correspondencia.py` |
| Benchmark V1, 120 casos, por auditoria externa | 118 acertos sem o plugin, 120 com ele; p = 0,50. **Meta não atingida** | [protocolo](../specs/BENCHMARK.md) |
| Benchmark V2, piloto por auditoria externa | A IA sozinha acertou 180 de 180. Fácil demais: **parou no piloto, como registrado antes** | [protocolo](../specs/BENCHMARK_V2.md) |
| Benchmark V3, 168 tarefas, sete famílias | **Arquivada, sem execução**, por decisão do titular. O projeto não afirma que o plugin melhora a resposta da IA | [protocolo](../specs/BENCHMARK_V3.md) |
| Resultados de fronteira guardados | 662 entradas, iguais em cinco versões do Python. Avisa que a conta mudou; não prova que estava certa | `tests/test_congelado.py` |
| Emissão da Loteria Federal | Conferida bilhete a bilhete em 440 regras sorteadas | `tests/test_rc5_motor.py` |
| Laboratório estatístico | Diferença de até 2,5e-13 para o SciPy | `tests/test_rc5_motor.py` |
| Leitura de foto | Tesseract e RapidOCR lidos de verdade, em imagens inventadas | `tests/test_rc5_pessoal_midia.py` |
| Quest e certificado | 12 ovos, percurso alterado recusado, terminal e site conferem o certificado um do outro | `tests/test_rc5_quest.py`, `scripts/testar_portal.py` |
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

Na rc.3, outro agente separado atacou a primeira versão da barreira de linguagem e do motor novo: 5 altos e 7 médios, corrigidos e postos em teste. A rc.3 final foi reauditada no Antigravity: 18 achados, 2 críticos e 8 altos, todos reproduzidos e tratados na rc.4. Uma sonda própria, feita depois, achou mais dez textos que passavam. 

A rc.4 foi reauditada no Antigravity: 15 achados, 9 altos, entre eles acusação partida em linhas, aprovação forjada no arquivo e instalação que falhava. Os que dependiam de código foram corrigidos na rc.5 e viraram teste. A revisão própria achou mais 11. A primeira rodada em Windows e macOS, feita antes da 1.0.0, achou quatro defeitos que o Linux escondia; estão no `CHANGELOG.md`. **A 1.0.0 ainda não foi vista por auditor de fora.**

Os filtros de linguagem continuam sendo listas de padrões. Uma acusação escrita de um jeito novo pode passar, e é por isso que o texto final exige a leitura da prévia.

Quem auditou é do mesmo fornecedor de modelo que ajudou a escrever o código. Não substitui a auditoria externa pedida no critério A21.

## Não testado

| Item | Por quê |
|---|---|
| Serviço de resultados da CAIXA | Recusou o acesso do ambiente de teste |
| Consulta ao SCPC pelo programa, na 1.0.0 | A auditoria externa consultou ao vivo com a rc.4; falta repetir |
| Quantidade de bilhetes por extração | Lida em três portais que coincidem, não na CAIXA |
| Transcrição de fala | O modelo de voz não pôde ser baixado aqui; só testada com um leitor simulado |
| Certificado num validador público de Open Badges | Não feito |
| Claude no navegador, no computador e no celular | A skill calcula sozinha numa pasta isolada; ninguém a abriu no aplicativo |
| Carimbo de tempo na rede pública | Rede bloqueada; o ciclo foi testado com calendário local |
| Escolha da skill por um modelo dentro de cada aplicativo | Exige conta em cada serviço |
| Internet Archive | Respondeu à auditoria externa; aqui a leitura foi testada com resposta de exemplo |
| Envio por Gmail, Outlook ou outro serviço | Exige autorização do dono da conta |
| Antigravity | O comando `agy` não está disponível; os arquivos seguem a documentação |
| Promoções reais do piloto | Não coletadas |
| Leitor de tela com uma pessoa | Só verificação automática e teclado |
| Revisão por advogado | Não feita |
