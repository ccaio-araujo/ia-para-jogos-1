#!/usr/bin/env python3
"""
Defensor com Q-LEARNING tabular.

Precisa de cyber_td.py (e ga_pesos.py, so para a comparacao pareada) na mesma pasta.

Como o espaco bruto (12 hosts, 53 acoes, alertas continuos) e grande demais para uma tabela,
o agente usa:

  ESTADO RESUMIDO (so o que o defensor PODE observar), 4 niveis de alerta + contexto:
    - alerta por regiao (ENTRADA, ESTACOES, SERVIDORES, ATIVOS): 0 se alertas_acum < 1, senao 1
    - faixa do orcamento restante (<=4, <=12, resto)
    - quais estacoes (PC_A, PC_B, PC_C) estao isoladas  (8 combinacoes)
    - se ha outro host isolado
    - quantos hosts foram remendados (0, 1-2, 3+)
    - fase da partida (turno < 8, < 20, resto)

  MACRO-ACOES (9), traduzidas para uma acao concreta usando apenas a observacao:
    0 esperar              1 isolar PC_A       2 isolar PC_B       3 isolar PC_C
    4 liberar (host isolado menos ameacado)    5 investigar (host mais alertado ainda nao verificado)
    6 restaurar (host positivo na investigacao, ou o mais alertado)
    7 remendar (proximo da lista de prioridade)  8 isolar o host nao-ativo mais alertado

  RECOMPENSA: variacao do score do jogo (custo, indisponibilidade e -100 se o objetivo cair).
  ALGORITMO: Q-learning com epsilon-greedy (epsilon decai de 1.0 ate 0.05), alpha=0.1, gamma=0.98.
  Como as recompensas sao <= 0, iniciar Q em 0 e otimista e incentiva a explorar.

Uso:
  python3 defensor_q.py treinar [EPISODIOS] [SEMENTE]     # treina, salva qtable.json e curva_q.csv
  python3 defensor_q.py avaliar                           # testa o qtable.json em 800 sementes novas
"""
import csv
import json
import random
import statistics as st
import sys
from collections import defaultdict

import cyber_td as c
from cyber_td import N, ATIVOS, DIST_MIN, CUSTOS, Ambiente

REGIOES = {"entrada": [1, 2, 3], "estacoes": [4, 5, 6], "servidores": [7, 8], "ativos": [9, 10, 11]}
PRIORIDADE_REMENDO = [7, 8, 10, 11, 9, 4, 5, 6]          # servidores e ativos primeiro
MACROS = ["esperar", "isolar PC_A", "isolar PC_B", "isolar PC_C", "liberar", "investigar",
          "restaurar", "remendar", "isolar alertado"]
A = len(MACROS)


# ------------------------------------------------------------------ estado e acoes
def estado(o):
    acum = o["alertas_acum"]
    alerta = tuple(int(max(acum[h] for h in hs) >= 1.0) for hs in REGIOES.values())
    b = o["orcamento"]
    faixa_b = 0 if b <= 4 else (1 if b <= 12 else 2)
    iso_est = tuple(int(o["isolado"][h]) for h in (4, 5, 6))
    outro_iso = int(any(o["isolado"][h] for h in range(1, N) if h not in (4, 5, 6)))
    n_rem = sum(o["remendado"][1:])
    faixa_r = 0 if n_rem == 0 else (1 if n_rem <= 2 else 2)
    t = o["turno"]
    fase = 0 if t < 8 else (1 if t < 20 else 2)
    return alerta + (faixa_b,) + iso_est + (outro_iso, faixa_r, fase)


def traduzir(a, o):
    """Macro-acao -> acao concreta, usando apenas a observacao."""
    acum, t = o["alertas_acum"], o["turno"]
    iso = o["isolado"]
    cheio = sum(iso) >= Ambiente.MAX_ISOLADOS
    if a == 0:
        return ("esperar",)
    if a in (1, 2, 3):
        h = {1: 4, 2: 5, 3: 6}[a]
        return ("isolar", h) if not iso[h] and not cheio else ("esperar",)
    if a == 4:
        iso_hosts = [h for h in range(1, N) if iso[h]]
        return ("liberar", min(iso_hosts, key=lambda h: acum[h])) if iso_hosts else ("esperar",)
    if a == 5:
        cand = [(acum[h], h) for h in range(1, N) if acum[h] > 0.3
                and not (h in o["investigado"] and t - o["investigado"][h][0] < 3)]
        return ("investigar", max(cand)[1]) if cand else ("esperar",)
    if a == 6:
        pos = [k for k, (_, p) in sorted(o["investigado"].items()) if p]
        if pos:
            return ("restaurar", pos[0])
        cand = [(acum[h], h) for h in range(1, N) if acum[h] >= 0.8]
        return ("restaurar", max(cand)[1]) if cand else ("esperar",)
    if a == 7:
        for h in PRIORIDADE_REMENDO:
            if not o["remendado"][h]:
                return ("remendar", h)
        return ("esperar",)
    if a == 8:
        cand = [(acum[h], h) for h in range(1, N) if h not in ATIVOS and DIST_MIN[h] <= 3
                and not iso[h] and acum[h] >= 0.5]
        return ("isolar", max(cand)[1]) if cand and not cheio else ("esperar",)
    return ("esperar",)


# ------------------------------------------------------------------ agente
class QDefensor:
    nome = "Q-learning"

    def __init__(self, q=None, nome=None):
        self.q = q if q is not None else defaultdict(lambda: [0.0] * A)
        if nome:
            self.nome = nome
        self.estado = ""

    def reset(self): pass

    def melhor(self, s):
        v = self.q.get(s)
        if v is None:
            return 0
        m = max(v)
        return min(i for i, x in enumerate(v) if x == m)     # empate -> menor indice (esperar)

    def agir(self, o):
        a = self.melhor(estado(o))
        self.estado = MACROS[a]
        return traduzir(a, o)

    # --- persistencia
    def salvar(self, caminho="qtable.json"):
        json.dump({"|".join(map(str, k)): v for k, v in self.q.items()}, open(caminho, "w"))

    @staticmethod
    def carregar(caminho="qtable.json", nome=None):
        raw = json.load(open(caminho))
        q = defaultdict(lambda: [0.0] * A)
        for k, v in raw.items():
            q[tuple(int(x) for x in k.split("|"))] = v
        return QDefensor(q, nome)


# ------------------------------------------------------------------ treino
def treinar(episodios=20000, semente=1, alpha=0.1, gamma=0.98, eps_ini=1.0, eps_fim=0.05,
            aval_cada=2000, n_val=150):
    rng = random.Random(semente)
    env = Ambiente()
    ag = QDefensor()
    melhor_snap, melhor_val = None, None
    curva = []
    for ep in range(episodios + 1):
        if ep % aval_cada == 0:                        # validacao gulosa em sementes que o treino nunca usa
            w, sc = c.avaliar(env, QDefensor({k: list(v) for k, v in ag.q.items()}), range(3000, 3000 + n_val))
            curva.append((ep, sc, w, len(ag.q)))
            print(f"  episodio {ep:>6}: validacao score {sc:7.2f}  defesa {w:5.1f}%  estados vistos {len(ag.q)}")
            if melhor_val is None or sc > melhor_val:
                melhor_val, melhor_snap = sc, {k: list(v) for k, v in ag.q.items()}
        if ep == episodios:
            break
        eps = max(eps_fim, eps_ini - (eps_ini - eps_fim) * ep / (0.7 * episodios))
        o = env.reset(rng.randrange(10_000, 10_000_000))
        s, prev, done = estado(o), 0.0, False
        while not done:
            if rng.random() < eps:
                a = rng.randrange(A)
            else:
                a = ag.melhor(s)
            o, done, info = env.step(traduzir(a, o))
            r = info["score"] - prev
            prev = info["score"]
            s2 = estado(o)
            alvo = r if done else r + gamma * max(ag.q[s2])
            ag.q[s][a] += alpha * (alvo - ag.q[s][a])
            s = s2
    final = QDefensor(defaultdict(lambda: [0.0] * A, melhor_snap), nome="Q-learning")
    return final, curva


def avaliar_final(ag):
    from ga_pesos import pareado
    from defensor_utilidade import Utilidade, PESOS_BUSCA
    env = Ambiente()
    S = range(4000, 4800)
    rq = [c.jogar(env, ag, s) for s in S]
    p, lo, hi, m, dp = c.estatisticas(rq)
    print(f"\nQ-learning no TESTE (800 sementes novas): defesa {p:.1f}% [{lo:.1f}, {hi:.1f}]   score {m:.1f} +- {dp:.1f}")
    refs = [("Estatico forte", c.PlanoEstatico("forte", c.PLANO_ESTATICO_FORTE)),
            ("Util(busca)", Utilidade(PESOS_BUSCA)), ("FSM", c.FSM())]
    for nome, ref in refs:
        rb = [c.jogar(env, ref, s) for s in S]
        d = pareado(rq, rb)
        print(f"  Q - {nome:<15} defesa {d['venceu'][0]:+6.1f} pp [{d['venceu'][1]:+6.1f}, {d['venceu'][2]:+6.1f}]"
              f"   score {d['score'][0]:+6.1f} [{d['score'][1]:+6.1f}, {d['score'][2]:+6.1f}]")
    # o que a politica aprendida faz
    cont = defaultdict(int)
    for s in range(300):
        o = env.reset(8000 + s); ag.reset(); done = False
        while not done:
            a = ag.melhor(estado(o)); cont[MACROS[a]] += 1
            o, done, _ = env.step(traduzir(a, o))
    tot = sum(cont.values())
    print("\nAcoes da politica aprendida (% dos turnos):",
          {k: f"{100*v/tot:.0f}%" for k, v in sorted(cont.items(), key=lambda x: -x[1])})


if __name__ == "__main__":
    a = sys.argv[1:] or ["treinar"]
    if a[0] == "treinar":
        eps = int(a[1]) if len(a) > 1 else 20000
        sem = int(a[2]) if len(a) > 2 else 1
        print(f"Q-learning: {eps} episodios, semente {sem}")
        ag, curva = treinar(eps, sem)
        ag.salvar()
        with open("curva_q.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["episodio", "score_validacao", "defesa_validacao", "estados"]); w.writerows(curva)
        avaliar_final(ag)
        print("\nArquivos gerados: qtable.json, curva_q.csv")
    else:
        avaliar_final(QDefensor.carregar())
