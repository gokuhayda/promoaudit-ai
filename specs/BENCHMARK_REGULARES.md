# Extensão do benchmark: mais promoções regulares

**Versão 1, congelada em 23/12/2026, antes de qualquer execução.** Não muda casos, critérios nem metas do [benchmark de 120 casos](BENCHMARK.md). Execução: não feita.

## Por quê

O benchmark tem 50 casos regulares. Zero erro em 50 só garante taxa abaixo de 7,1%. Para sustentar "menos de 5% de alarme falso" faltam regulares.

## O que se faz

1. `python -m harness.benchmark regulares --semente OUTRA --n 72 --saida pasta`. A semente é diferente da principal e secreta.
2. As duas condições, com e sem plugin, na ordem de `plano.csv`, uma sessão nova por caso.
3. `python -m harness.benchmark somar-regulares gabarito1,respostas1 gabarito2,respostas2`, uma vez para cada condição.

## Análise, decidida antes

- Medida única: defeito apontado em caso regular, somando os 50 da versão 1 e os 72 daqui.
- Intervalo exato de Clopper-Pearson, bilateral, 95%.
- Meta: limite superior abaixo de 5%. Em 122 casos, isso admite no máximo 1 alarme falso.
- Resposta ausente impede declarar a meta atingida. Casos incompletos ou ambíguos nunca entram na soma.
- Não se olha o resultado parcial para decidir se gera mais casos. Quem quiser mais de 72 escolhe antes de começar.
- O campo `numero` pede o que sai dos bilhetes, antes de qualquer aproximação. Numa rodada externa, a falta dessa frase fez resposta certa contar como errada.

Resultado ruim é publicado do mesmo jeito.
