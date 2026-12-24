# Do fork à descoberta

Um caminho opcional para transformar uma ideia em teste. Nada aqui é preciso para usar o plugin.

1. Faça um fork e crie um ramo.
2. Escolha uma frase que o projeto afirma. Tente derrubá-la com um caso inventado.
3. Escreva o caso como teste em `tests/`. Se ele falha, você achou um defeito; se passa, ganhou uma proteção.
4. Se for um método novo, descreva em `lab/`, com hipótese, limite e contraexemplo. Veja [lab/LEIA.md](../lab/LEIA.md).
5. Rode `python -m unittest discover -s tests -t .` e `python scripts/validar_mural.py`.
6. Abra o pedido de mudança. O CI refaz tudo do zero; uma pessoa revisa. Nada entra sozinho.

Refutar vale tanto quanto propor. Caso real, nome de empresa e dado pessoal não entram, nem em teste. Quem tem vínculo com promotora, agência ou concorrente avisa no pedido.
