# Execução do A* no grafo da Romênia

Exercício da aula de pathfinding (4.1).

## O que o exercício pedia
Aplicar o algoritmo A* no grafo da Romênia para calcular o caminho de **Arad até Bucharest**, usando como heurística h a distância em linha reta até Bucharest.

## Resultado
Arad → Sibiu → Rimnicu Vilcea → Pitesti → Bucharest, custo **418**. O caminho via Fagaras (custo 450) entrou primeiro na lista aberta, mas foi substituído pelo caminho via Pitesti.

- [`exercicio.pdf`](exercicio.pdf) — iterações com f(n) = g(n) + h(n), listas aberta e fechada e tabela-resumo
