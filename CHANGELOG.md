# Mudanças

## 1.0.0, 24/12/2026

Última versão do desenvolvimento planejado. Nenhuma função nova: correções, documentos e apresentação.

**Corrigido depois da reauditoria externa da candidata**

- Barreira contra acusação: não passa mais a que vem dentro de uma frase sobre a lei, com sublinhado ou número no lugar das letras, grudada numa hashtag ou no nome de um site oficial inventado. Mais verbos que davam ao PromoAudit papel de autoridade. O site decide igual.
- Anexos: palavra de regulamento no texto não libera mais a acusação. Foto grande é lida no começo, no meio e no fim, com os textos internos do PNG.
- O registro de um envio se perdia quando a chave ficava fora da pasta do caso. Dois anexos com o mesmo nome não são mais tomados por alterados.
- `midia fala` não rodava com a versão nova da biblioteca que abre o áudio; a versão que funciona ficou fixada. A transcrição passa a ser anunciada como experimental.
- `emissao` e a calibração do laboratório explicam a entrada impossível em vez de falhar. O menor efeito detectável aceita o empate exato com o nível de significância.
- Testes passam com `uv run`. A inferência e o laboratório ganharam uma bateria que não depende de respostas guardadas, e a taxa de mutação passou a ser publicada sem elas.

- Site com links para o GitHub, as versões, os relatos e os diretórios, dizendo o que já vale hoje. Ícones: Octicons, licença MIT.
- Página de instalar e README começam por Claude e ChatGPT comuns, e só depois mostram os programas de terminal.

**Antes dela**

- Políticas, resumo dos testes e lista de comandos em inglês.
- Site: cabeçalho menor no celular e a Quest na chamada inicial.
- Frase curta do pacote do ChatGPT dentro do limite de 30 caracteres do diretório.
- O pacote do ChatGPT declara o ícone, exigido pelo portal, e ganhou o passo a passo para testar no aplicativo antes de publicar.
- Windows: arquivos saem do Git byte a byte iguais, e a mensagem de PDF com páginas demais aparece com o acento certo.
- Achados ao rodar em Windows e macOS: a chance de ninguém ter número numa faixa variava na nona casa entre sistemas e agora é igual à fração exata; o programa de reprodução do dossiê saía com acento trocado no Windows; foto, PDF ou áudio estragado dava falha interna em vez de aviso.
- LinkedIn do mantenedor no README e no site, com o endereço corrigido, como link simples, sem rastreamento.
- A Benchmark V3 foi arquivada sem execução. Provar ganho para a IA deixou de ser condição para publicar, e nada aqui afirma esse ganho.

## 1.0.0-rc.5

Responde à reauditoria externa da rc.4 e devolve ao produto o que tinha ficado de fora.

**Segurança e divulgação responsável**

- Acusação partida em linhas, com muitas palavras entre o sujeito e o verbo, escrita com entidade HTML ou escondida no endereço de um site `.gov.br` não passa mais. O site decide igual ao programa, em toda entidade do HTML5.
- A aprovação de uma mensagem é selada com uma chave do seu computador: JSON alterado, cópia para outro caso e reenvio são recusados. `SECURITY.md` diz o que o selo não impede.
- Anexos: `.tar`, `.tgz`, `.bz2` e `.xz`, compactados aninhados com teto somado, arquivo vazio, duplicata curta. O original fica numa pasta privada do caso. Citação de documento é separada do texto que você escreve.
- O dossiê curto copiava anexos sem conferir. Agora confere.

**Motor**

- `emissao`: o que a quantidade de bilhetes da extração faz com a regra, em conta exata. Muita promoção supõe 100 mil bilhetes, e nenhuma extração vista tinha isso.
- `hipoteses-rivais`, `proximo-documento` e `regra-provavel`.
- `laboratorio`: testes exatos, simulação, poder, calibração e limites sem o dado que falta.
- Resultado com bilhete ilegível e desclassificados conferido contra outra implementação.

**Seus números**

- `meus-numeros`: cofre local, conferência e chance sem mostrar os números à IA. Notas fiscais guardadas só como resumo.
- `carteira` e `proximos-sorteios`. O radar filtra por prêmio.

**Mídia e telas**

- `midia`: texto em foto e PDF escaneado, quadros e cortes de vídeo, fotos repetidas, credenciais e endereços de busca reversa. Fala, com um leitor opcional ainda não testado de verdade.
- `padroes-comerciais`: opção já marcada, custo que só surge no fim, urgência e escassez repetidas.

**Quest**

- Cinco níveis, 12 medalhas, 15 figurinhas, 5 troféus, 12 ovos, 18 promoções inventadas e uma academia em cinco níveis, no terminal e no portal, em português e inglês.
- Certificado que você emite e qualquer um confere. Percurso com selo, que se leva de um lugar a outro. Mural voluntário.
- Banner, fluxograma e coleção em claro e escuro, demonstração gravada e seis guias com imagens.

**Distribuição**

- `ots` e os extras `midia` e `fala` resolvem no Python 3.10 a 3.14.
- Integração contínua com CodeQL, Scorecard e atestado de origem. O gate lê o texto que aparece nas imagens.

**Medição**

- V2: no piloto, feito por auditoria externa, a IA sozinha acertou 180 de 180 nos três níveis. Como registrado antes, a confirmação não foi feita. A [V3](specs/BENCHMARK_V3.md) é proposta, não congelada e não executada.

## 1.0.0-rc.4

Responde à reauditoria externa da rc.3 e às regras atuais dos diretórios do Claude, da OpenAI e do Gemini.

**Segurança e divulgação responsável**

- A aprovação de uma mensagem cobre cópias, cópia oculta e anexos, é conferida também no arquivo em disco, é pedida a cada uso e vence no dia seguinte. Antes, trocar a cópia ou o anexo depois do sim passava como conferido.
- O embargo entrou na barreira única: vale para dossiê, relatório, minuta, contribuição e registro de achado.
- Anexos são lidos por dentro em dossiê, prontidão e correspondência, em vinte formatos.
- Endereço `.gov.br` não esconde mais acusação no caminho, `algogov.br` não passa por órgão, e um e-mail liberado não libera outro.
- A barreira reconhece mais formas de acusar, de atribuir conclusão ao PromoAudit e de disfarçar CPF, nome e e-mail. O site usa as mesmas regras.

**Investigação**

- Certificado com ponto e barra é achado na consulta oficial. Antes, voltava vazio e parecia promoção sem autorização.
- A regra do regulamento para desclassificado aparece como declarada, ao lado da outra.
- `?` no algarismo ilegível: o motor diz se ele muda ou não o resultado.
- Normas por data do fato, com início e fim de vigência. Exigências simultâneas do órgão não somam em dobro.

**Distribuição**

- O motor agora vai dentro da skill `promoaudit`. No bate-papo do Claude, só a pasta da skill é copiada, e na rc.3 o cálculo não chegava lá.
- Dependências do servidor com versão exata e hash. README e política de privacidade no plugin. Pacotes próprios para o Gemini CLI.

**Medição**

- O benchmark de 120 casos foi executado por auditoria externa: 118 acertos sem o plugin e 120 com ele. **A meta não foi atingida.** A V1 não mudou; a V2, mais difícil e com três condições, está registrada e não executada.

## 1.0.0-rc.3

Responde à auditoria externa feita no Antigravity e a uma varredura própria.

**Divulgação responsável**

- Uma barreira só (`linguagem.py`) para relatório, rascunho, cartão, certificado, relato, compartilhamento, linha de comando e servidor. O site usa os mesmos padrões e decide igual.
- CPF é procurado no texto original, também codificado, com outro separador ou partido entre campos. O que a pessoa libera não o esconde mais.
- Rascunho com acusação, conclusão atribuída ao PromoAudit ou dado pessoal em qualquer campo não é gerado. Antes, saía com alerta.
- A versão final de um texto depende de a pessoa confirmar no terminal ou na janela do aplicativo. A IA não consegue confirmar por ela.
- Avisos honestos, como "não é prova de fraude", deixam de ser bloqueados.

**Cálculo**

- Número divulgado que consta como desclassificado ou cancelado é divergência, não ambiguidade.
- Os cenários respeitam a volta e o primeiro lado declarados. Busca circular em duas etapas é recusada.
- O frete não abate mais o desconto anunciado.
- A mudança de nível de preço usa postos (Pettitt). A estatística anterior deixava passar um degrau limpo quando havia só dois preços.
- O resultado diz que parte do número coincide e que parte não.
- Datas: autorização depois do início e entrega antes da apuração passam a ser apontadas.
- Cupons: validade, região, limite de uso e cashback são conferidos de verdade; sem o dado, sai "não se aplica".
- Na correção do benchmark, alarme falso em regulares, sem dados e com regra ambígua são contas separadas.

**Novo**

- `metadados` (PDF, foto e vídeo), `comparar-regulamentos` e `cronologia`.
- Promoções que a fonte oficial liga ao nome pesquisado, com outra empresa como mandatária, aparecem à parte.
- Opções da linha de comando também em inglês.
- Arquivos para o Antigravity, segundo a documentação dele. Não homologado no aplicativo.

- Raciocínio ao contrário: condições necessárias, cenários que coexistem, equidade, sensibilidade e documentos que decidem (`mecanismo.py`).
- Evidência mínima: o agregado mais barato que decide a hipótese, com limites exatos quando o dado é parcial.
- Melhor defesa: a explicação regular ainda de pé, inclusive engano de quem transcreve.
- Leituras de regra ambígua, contradições dentro do regulamento, fontes com a mesma origem, comparação no tempo sem taxa quando a escolha foi por suspeita, força da frase, versões arquivadas.
- Investigação cega: o número é selado antes de se ver o divulgado. No Quest, varredura do pacote e reconhecimento igual para achado inédito, reprodução independente e refutação.
- Dossiê com relatório, matriz, gráficos, programa que refaz a conta e manifesto; conferência antes de protocolar.
- Caso administrativo: protocolo, prazos, exigências, comprovantes e complemento.
- Correspondência formal: endereço conferido, prévia, aprovação da pessoa, prova do que saiu. O envio é da integração do agente; nenhuma foi homologada.
- `lab/conhecimento.json`: o que se aprendeu em casos só entra com código, teste e limite.

**Outros**

- Cabeçalho das skills em YAML válido. Pacote-fonte com tudo o que os testes usam. Links do zip corrigidos.
- Servidor anuncia menos texto e responde uma vez só.
- Conta refeita por outro caminho (`scripts/validar_matematica.py`) e teste de mutação (`scripts/mutacao.py`).

## 1.0.0-rc.2

- O plugin fica sozinho em `plugin/`. Instalar pelo repositório não copia mais testes, site e laboratório.
- Configuração do Codex no lugar que a documentação dele pede.
- O pacote para Claude Desktop sai da versão até ser testado no aplicativo.
- A investigação confere contradições do regulamento mesmo quando o número está certo.
- Estatística: viés de série, algarismo por emissão da loteria e chance real de cada participante quando há aproximação.
- Transcrições `.srt` e `.vtt`, com os trechos que precisam ser ouvidos de novo.
- Busca por estado passa a incluir promoções nacionais. Nova tentativa quando a fonte oscila. Aviso de CSV cortado.
- Bilhetes levam a procedência: oficial, secundária ou não informada.
- Base jurídica: Portarias 7.638/2022 e 1.818/2026, Decreto 12.307/2024 e distinção da SUSEP.
- O site volta a montar a partir de um clone.
- Benchmark pareado de 120 casos, com gabarito independente. Ainda não executado.

## 1.0.0-rc.1

- O projeto passa a ser, antes de tudo, um plugin: dez skills, 14 ferramentas MCP e manifestos para Claude Code, Codex e Gemini CLI.
- Consulta ao cadastro federal de promoções, com histórico e comparação.
- Investigação adaptativa com refutação obrigatória.
- Cupons, ofertas, preços, Black Friday e lógica de descontos.
- Confronto de afirmações entre vídeo, propaganda e regulamento.
- Conferência dos próprios números da sorte.
- Informação legal com fonte, canais, rascunhos e divulgação responsável.
- Correções da auditoria independente em divulgação, preços, cupons e gate (`tests/test_auditoria.py`).
- Site bilíngue, dez desafios e trilha de enigmas.

## 0.1.1

- Trilha de enigmas e correções.

## 0.1.0

- Motor de regras, selo e comparação.
