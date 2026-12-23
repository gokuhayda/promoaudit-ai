# Mudanças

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
