# 5. Seus números, em segredo

[English](5-meus-numeros.en.md) · [Todos os guias](LEIA.md)

O que você cola numa conversa com IA vai para a empresa dona do modelo. O cofre evita isso: os números ficam num arquivo do seu computador, que só o seu usuário lê.

![Guardar, conferir e calcular a chance sem mostrar os números.](img/terminal-numeros.png)

## Passo a passo

1. Ponha os números num arquivo de texto. Vale faixa: `16.64801-16.64820`.
2. Guarde: `promoaudit meus-numeros guardar --promocao "Festa" --arquivo meus.txt`.
3. No dia, confira com a regra e os bilhetes. A resposta diz se há acerto, sem listar os números.
4. Peça à sua IA: "confira o cofre Festa". Ela recebe só o resultado.

## A chance

Com poucos dados, a resposta é um intervalo. No exemplo, ele é enorme: sem saber quais números foram entregues, quase tudo é possível. Desconfie de quem der um valor só.

## Nota fiscal

`promoaudit meus-numeros guardar-nota --promocao "Festa" --texto CHAVE` confere a chave sem usar a internet e guarda só o resumo e o final.

## Apagar

`promoaudit meus-numeros apagar --promocao "Festa"`, ou `--confirmar-tudo` para o cofre inteiro. O cofre não é cifrado: quem entra na sua conta do computador consegue ler.
