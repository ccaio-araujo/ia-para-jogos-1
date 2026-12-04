# Q-learning em ambientes Toy Text (Gymnasium)

Atividade de aprendizado por reforço (aula 3.5).

## O que a atividade pedia
- Experimentar o Q-learning no ambiente Lago Congelado (FrozenLake) do Toy Text do Gymnasium, usando o notebook do Colab disponibilizado.
- Testar o Q-learning variando os hiperparâmetros (taxa de aprendizado, exploração, ...).
- Testar o Q-learning em outros cenários do Toy Text.

## O que foi feito
Relatório de experimentos com **Q-learning tabular** em FrozenLake (4x4 e 8x8, com e sem superfície escorregadia) e CliffWalking, comparando também com SARSA e com uma política aleatória.

- 20 configurações, 10 sementes cada (200 treinos)
- Fatores variados: taxa de aprendizado α, fator de desconto γ, exploração ε e algoritmo

## Conteúdo
- [`relatorio.pdf`](relatorio.pdf) — relatório completo

## Código (Google Colab)
- Experimento principal: https://colab.research.google.com/drive/1Je8ZLPaIdZPdYSoUQIW_9kdrI5yJhGGk
- Complemento: https://colab.research.google.com/drive/1_zDVn_rf25VdlYi5Ttzs69fdACN9bkYo
