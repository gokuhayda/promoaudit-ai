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

- A aprovação vem da pessoa, no terminal ou na janela do aplicativo, e vale para um conteúdo. Mudou uma letra, muda o código.
- Um destinatário, até dois em cópia, sem cópia oculta. Texto quase igual para um quarto destinatário em 30 dias é recusado.
- A mesma mensagem não é aprovada duas vezes para o mesmo endereço. Antes do prazo pedido, só com motivo.
- Acusação, dado pessoal, campo por preencher, anexo com CPF, material interno e caso sob embargo impedem o rascunho.
- Se o texto lido nos enviados difere do aprovado, o registro diz em quê.

## Prazos

Fala.BR: 30 dias, prorrogáveis; exigência em 20 dias, com a contagem do órgão suspensa (Decreto 9.492/2018, art. 18). LAI: recurso em 10 dias da ciência. Empresa: o prazo é o que a pessoa pediu, e o texto diz que não é legal. Vale sempre a data do portal ou da notificação.

## Limites

- O programa não impede um agente de usar o e-mail por fora. Essa trava é a skill, somada à permissão do próprio aplicativo.
- Gmail, Outlook e outros **não estão homologados**: o envio foi testado com SMTP em servidor local.
- Endereço conferido é coerente com a página oficial. Não prova que a caixa existe nem que alguém leu.
