# NPC de jogo da velha: Minimax, MCTS e FSM

Atividade de **busca em árvore e algoritmos evolutivos** (aula 3.2).

## O que a atividade pedia
Projetar um NPC para o jogo da velha (Tic-tac-toe) usando Minimax, Monte Carlo Tree Search (MCTS) ou algoritmo evolutivo:
- o agente analisa o estado atual do jogo e usa um dos métodos para escolher a próxima ação;
- o comportamento deve poder ser observado (logs ou interface gráfica);
- apresentar a explicação do algoritmo, a análise qualitativa e, se possível, quantitativa do desempenho, a comparação com FSM ou BT e as dificuldades e decisões de projeto.

## O que foi implementado
Programa em Python que implementa vários agentes e os compara:

| Agente | Descrição |
|---|---|
| Minimax (puro e com poda alfa-beta) | Busca exaustiva; vitórias mais rápidas e derrotas mais tardias valem mais |
| MCTS | Monte Carlo Tree Search com UCB1 (seleção, expansão, simulação e retropropagação) |
| FSM | Máquina de estados reativa: atacar, defender, centro, canto, lado |
| Aleatório | Baseline |

## Executar (Python 3, sem dependências externas)
```bash
python jogo_da_velha_npc.py play minimax   # humano (X) contra o NPC (O); também aceita mcts ou fsm
python jogo_da_velha_npc.py bench 200      # torneio e métricas (200 jogos por confronto)
```

O modo `bench` mostra vitórias/empates/derrotas, tempo por jogada e nós visitados por jogada.

## Relatório
https://docs.google.com/document/d/1d8zsAiyePjtuRZOS6GLTKf3arR2t7ujg3vUHR-HDfv4/edit?tab=t.0
