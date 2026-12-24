# SPEC: caso administrativo e correspondência formal

Um caso, do primeiro e-mail à última resposta. Fica em `~/.promoaudit/manifestacoes`, só no computador da pessoa. O PromoAudit não envia e-mail, não consulta portal e não guarda senha.

**Endereço conferido → rascunho → prévia → aprovação da pessoa → envio pela integração do agente → leitura nos enviados → prazo → resposta pedido a pedido → reiteração ou complemento → registro de contato → dossiê.**

| Atalho | Em inglês | Faz |
|---|---|---|
| `/contatar-empresa` | `/contact-company` | Compara o endereço com o site oficial e a página onde ele aparece |
| `/redigir-email` | `/draft-email` | Prévia com destinatário, assunto, texto e anexos |
| `/enviar-email` | `/send-email` | Pede a aprovação e entrega os campos exatos para a integração |
| `/acompanhar-resposta` | `/track-reply` | Prazos, exigências, pedidos sem resposta e próximo passo |
| `/reiterar-solicitacao` | `/follow-up-request` | Repete só o que ficou em aberto |
| `/comprovante-contato` | `/contact-proof` | Registro das tentativas, com hash |
| `/complementar-denuncia` | `/supplement-complaint` | Minuta que cita o protocolo |

## Travas

- A aprovação vem da pessoa, no terminal ou na janela do aplicativo. O código cobre tipo, destinatário, cópias, cópia oculta vazia, assunto, corpo, nome, tamanho e hash de cada anexo e um número sorteado. Mudou qualquer parte, inclusive no arquivo guardado em disco, o código não serve mais.
- A aprovação é selada (HMAC-SHA256, chave local fora do caso) junto com caso, estado, conteúdo, código, quem confirmou, datas e envio. JSON mexido, aprovação copiada para outro caso e reenvio são recusados. Sem chave ou com selo que não confere, o programa pede nova confirmação à pessoa. O selo mostra alteração; não resiste a quem controla o computador (`SECURITY.md`).
- Cada aprovação é pedida de novo a cada chamada e vale até o fim do dia seguinte. Os anexos são relidos do disco antes de liberar.
- Um destinatário, até dois em cópia, sem cópia oculta. Texto quase igual para um quarto destinatário em 30 dias é recusado.
- A mesma mensagem não é aprovada duas vezes para o mesmo endereço, e texto quase igual (mais de 85%) só com motivo. Antes do prazo pedido, só com motivo.
- Acusação, dado pessoal, campo por preencher, anexo com CPF, material interno e caso sob embargo impedem o rascunho.
- O que se lê nos enviados é comparado campo a campo, com cópia, cópia oculta e anexos. O registro diz o que difere e o que não foi lido. Sem leitura, vale como declaração, não como conferência.
- Anexos são lidos por dentro (texto, HTML, RTF, Word, planilha, e-mail, zip, tar, gz, bz2 e xz, uns dentro dos outros), em memória e com teto somado. Compactado com senha, bomba ou formato que não dá para abrir é recusado. Foto é lida quando há leitor instalado.
- Acusação dentro de documento de terceiro é citação, não texto seu: aparece para você decidir. O original vai para uma pasta privada do caso, com hash. CPF, documento, cartão ou caso sob embargo recusam; imagem e arquivo ilegível pedem conferência à mão.

## Prazos

Fala.BR: 30 dias, prorrogáveis; exigência em 20 dias, com a contagem do órgão suspensa (Decreto 9.492/2018, art. 18). Exigências simultâneas suspendem uma vez só, e resposta parcial não encerra o prazo do que falta. LAI: recurso em 10 dias da ciência. Empresa: o prazo é o que a pessoa pediu, e o texto diz que não é legal. Vale sempre a data do portal ou da notificação.

## Limites

- O código protege contra troca e engano, não contra quem controla o computador: ele pode reescrever o arquivo e pedir outra aprovação, mas a pessoa verá a prévia nova.
- O programa não impede um agente de usar o e-mail por fora. Essa trava é a skill, somada à permissão do próprio aplicativo.
- Gmail, Outlook e outros **não estão homologados**: o envio foi testado com SMTP em servidor local.
- Endereço conferido é coerente com a página oficial. Não prova que a caixa existe nem que alguém leu.
