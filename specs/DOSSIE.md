# SPEC: dossiê e prontidão

Código em `dossie.py`. Comandos: `dossie` e `prontidao-protocolo`.

**Entrada.** Um JSON com título, promoção, fatos com fonte, contraevidências, lacunas, pedidos e, se houver, cálculo (regra, bilhetes, divulgado, distribuição), linha do tempo e evidências. Sem contraevidência, lacuna ou pedido, nada é gerado.

**Saída.** Texto completo e compacto para o portal, relatório em Markdown e HTML pronto para imprimir em PDF, matriz de evidências, gráficos em SVG, programa que refaz a conta sem o PromoAudit, ordem de envio, manifesto e `SHA256SUMS.txt`. O relatório traz sumário, memória, condições, cenários, sensibilidade, equidade, linha do tempo, contraevidências, lacunas, pedidos e documentos que resolvem.

**PDF.** O plugin não traz conversor. O agente hospedeiro ou o navegador converte o HTML.

**Prontidão.** Confere o texto do campo e os arquivos escolhidos: linguagem, tamanho, campos por preencher, limites do portal, nota interna, texto repetido como anexo, anexo citado que não está na lista, arquivos iguais, formato que o site pode recusar. A leitura de quem assina aparece sempre como pendente: só a pessoa pode dizer.

Todo campo passa pela barreira de linguagem antes de o primeiro arquivo existir. Nada é enviado.
