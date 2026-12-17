# Defesa de rede em um tower defense de cibersegurança

Projeto da 3ª unidade de **IA para Jogos I** (DIM0126, T01, 2026.2). Aluno: Caio César de Carvalho Pereira Araújo (individual).

Uma IA (PC) defende uma rede de 12 hosts contra um atacante NPC (A*). O defensor não vê quem está comprometido, nem o ativo-alvo, nem a porta de entrada: só recebe alertas ruidosos e tem orçamento limitado.

## Requisitos

Python 3. Os scripts usam só a biblioteca padrão, exceto `graficos.py`, que precisa de `matplotlib`.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `cyber_td.py` | Simulador (rede, atacante, alertas, score), FSM e planos fixos de referência |
| `defensor_utilidade.py` | Defensor de utilidade com crença por host e inferência do objetivo |
| `ga_pesos.py` | Algoritmo genético que calibra os 8 pesos da utilidade |
| `defensor_q.py` | Defensor com Q-learning tabular |
| `explorar.py` | Partidas individuais com log, comparação entre defensores |
| `confirmacao.py` | Confirmação em 4.000 sementes novas, comparação pareada e robustez |
| `robustez_ga.py` | Robustez das configurações do GA contra o plano fixo |
| `graficos.py` | Gera as figuras e tabelas do relatório (pasta `graficos/`) |
| `ga_melhor*.json`, `replicas_ga/` | Pesos e saídas das execuções do GA |
| `qtable*.json`, `curva_q*.csv` | Tabelas Q e curvas de aprendizado |
| `confirmacao_saida.txt` | Saída da confirmação final (4.000 partidas) |

## Como reproduzir

```
python3 defensor_utilidade.py bench 600       # comparativo geral
python3 explorar.py comparar 4 phishing       # mesma partida, todos os defensores
python3 explorar.py jogo 4 phishing util      # log turno a turno
python3 explorar.py jogo 0 phishing util      # um caso de defesa bem-sucedida
python3 ga_pesos.py 20 10 100 1 1             # GA a partir de indivíduos aleatórios
python3 defensor_q.py treinar 20000 1         # Q-learning
python3 confirmacao.py 4000 1000              # confirmação em sementes novas
python3 graficos.py                           # figuras
```

O simulador é determinístico dada a semente: os mesmos comandos produzem os mesmos números.

## Separação das sementes

Treino do GA: 7000–7099. Busca aleatória: 1000–1079. Planos fixos: 5000–5119. Validação: 3000–3299. Teste: 4000–4799. Robustez: 6000–6299. Confirmação final: 20000–23999.

## Resultado principal

Com 4.000 partidas em sementes novas, o plano fixo forte defende 87,3% e o GA (média de 4 configurações) 88,4%: o GA defende cerca de 1,1 pp a mais (IC95% +0,2 a +2,0), mas com score 1,4 pior. O Q-learning tabular fica em torno de 47%. Detalhes no relatório.
