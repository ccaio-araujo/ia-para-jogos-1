# A* no Lago Congelado (FrozenLake)

Atividade de pathfinding (aula 4.2).

## O que a atividade pedia
Os exemplos da aula usaram só a distância Manhattan em um cenário simples. Na atividade, o A* devia ser explorado com variações:
- **cenário:** tamanho (8x8, 16x16, ...), posição inicial e posição do objetivo variáveis, posições variadas dos buracos;
- **cálculo do custo:** um modelo de custo mais realista, inspirado no Uber, com mais variáveis no estado do ambiente;
- usar como base o notebook do Lago Congelado no Colab e postar no SIGAA o link do notebook adaptado.

## O que foi feito
Relatório de experimentos com o A* como **busca de caminho** no FrozenLake do Gymnasium (determinístico, 4 vizinhos), com 30 mapas aleatórios por configuração:
1. Mapas da aula (4x4 e 8x8)
2. Tamanho do mapa × heurística (Dijkstra, Manhattan, Euclidiana, Chebyshev e gulosa) e critério de desempate
3. Densidade de buracos
4. Posições de início e objetivo
5. A* ponderado (peso da heurística)
6. Modelo de custo realista (terreno, segurança e tráfego) e escala da heurística

## Conteúdo
- [`relatorio.pdf`](relatorio.pdf) — relatório completo

## Código
Notebook no Google Colab: https://colab.research.google.com/drive/1vGRkg-5KW5sN0zX9HXMy_O9V5vgfCU_l?usp=sharing
