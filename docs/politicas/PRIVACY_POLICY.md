# Política de privacidade

[English](POLICIES.en.md)

Vale para o plugin, a linha de comando e o portal do PromoAudit AI. Última mudança: 24/12/2026.

**Quem responde:** Éric G. R. Sena, mantenedor. Contato: [página do projeto](https://github.com/gokuhayda/promoaudit-ai).

## Em uma frase

O mantenedor não recebe dado nenhum: não há servidor próprio, conta, cookie, telemetria nem anúncio.

## O que o programa trata

| Dado | Onde fica | Por quanto tempo |
|---|---|---|
| Promoções públicas consultadas | `~/.promoaudit`, no seu computador | Até você apagar |
| Casos, pedidos, protocolos e rascunhos que você cria | `~/.promoaudit/manifestacoes` | Até você apagar |
| Regulamentos e relatórios | A pasta que você escolher | Até você apagar |
| Números da sorte que você confere | Só na memória, durante a conta | Não é guardado |
| Números e final de notas que você **manda guardar** no cofre | `~/.promoaudit/cofre`, só o seu usuário lê; não é cifrado | Até você apagar |
| Fotos, PDF escaneado, áudio e vídeo | Lidos no seu computador; o texto lido volta com CPF e telefone ocultos | O programa não guarda cópia, salvo a que você pedir |
| Desafios e conquistas | No seu computador ou navegador | Até você apagar |

O programa recusa CPF, documento, cartão, e-mail, telefone e nome de ganhador em texto que vai sair. O endereço de quem recebe a sua mensagem formal fica guardado no caso, porque é preciso para controlar a resposta.

## O que sai do computador

- **Fontes públicas**, quando você pede uma consulta. O nome, o CNPJ ou o certificado pesquisado aparece no endereço da consulta, e o órgão vê o seu IP, como em qualquer visita.
- **PyPI**, ao instalar as dependências do servidor local. O leitor de fala, opcional, baixa um modelo na primeira vez.
- **Busca reversa de imagem:** o programa só monta o endereço; quem abre e envia é você.
- **A empresa da IA que você usa** recebe a conversa e o que as ferramentas devolvem, segundo a política dela. O PromoAudit não controla isso. Não ponha na conversa dado que não quer entregar a ela.

O portal funciona inteiro no navegador. Quem hospeda a página pode registrar acessos.

## Seus direitos

Como o mantenedor não guarda dados seus, não há o que ele possa mostrar, corrigir ou apagar. Para apagar o que está com você, apague `~/.promoaudit`. Quem usa os resultados para tratar dados de outras pessoas responde por esse uso, conforme a Lei 13.709/2018.

## Menores

O programa não é dirigido a crianças e não pergunta idade.

## Mudanças

Toda mudança aparece no histórico público deste arquivo.
