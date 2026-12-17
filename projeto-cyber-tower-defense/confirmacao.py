#!/usr/bin/env python3
"""
CONFIRMACAO em amostra grande e em sementes NOVAS (20000 em diante; nunca usadas antes).

Compara, de forma PAREADA, o plano estatico forte com a utilidade (busca) e com as configuracoes do GA
(so aleatorios). Le os pesos de:  ga_melhor_aleatorio.json  e  replicas_ga/ga_melhor_s*.json
Usa todos os nucleos da maquina. Precisa de cyber_td.py e defensor_utilidade.py na mesma pasta.

Uso:
  python3 confirmacao.py                # 4000 partidas por defensor (condicao base)
  python3 confirmacao.py 1200           # menos partidas
  python3 confirmacao.py 4000 1000      # + robustez: 1000 partidas por celula (6 condicoes)
"""
import copy
import glob
import json
import math
import os
import statistics as st
import sys
from multiprocessing import Pool

import cyber_td as c
from defensor_utilidade import Utilidade, PESOS_BUSCA

SEED0 = 20000
BASE = copy.deepcopy(c.PERFIS)
ORC, FP = c.Ambiente.ORCAMENTO, c.Ambiente.FP
CONDS = ["base", "entrada livre", "atacante +25%", "deteccao -40%", "falsos alarmes x2.5", "orcamento 16"]


def aplicar(cond):
    c.PERFIS.update(copy.deepcopy(BASE)); c.Ambiente.ORCAMENTO = ORC; c.Ambiente.FP = FP
    c.Ambiente.ENTRADA_OCULTA = True
    if cond == "entrada livre": c.Ambiente.ENTRADA_OCULTA = False
    if cond == "atacante +25%":
        for k, v in BASE.items(): c.PERFIS[k] = dict(v, p=min(0.95, v["p"] * 1.25))
    if cond == "deteccao -40%":
        for k, v in BASE.items(): c.PERFIS[k] = dict(v, detecta=v["detecta"] * 0.6)
    if cond == "falsos alarmes x2.5": c.Ambiente.FP = 0.10
    if cond == "orcamento 16": c.Ambiente.ORCAMENTO = 16


def fabrica(pesos):
    return c.PlanoEstatico("forte", c.PLANO_ESTATICO_FORTE) if pesos is None else Utilidade(pesos)


def tarefa(args):
    cond, chave, pesos, ini, fim = args
    aplicar(cond)
    d, env = fabrica(pesos), c.Ambiente()
    return cond, chave, ini, [_um(env, d, s) for s in range(ini, fim)]


def _um(env, d, s):
    r = c.jogar(env, d, s)
    return (r["venceu"], r["score"])


def wilson(k, n):
    p = k / n; z = 1.96
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    meia = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return 100 * p, 100 * (centro - meia), 100 * (centro + meia)


def ic_pareado(a, b, idx, esc):
    d = [float(x[idx]) - float(y[idx]) for x, y in zip(a, b)]
    m = sum(d) / len(d); se = st.stdev(d) / math.sqrt(len(d))
    return esc * m, esc * (m - 1.96 * se), esc * (m + 1.96 * se)


def rodar(conds, n, defs):
    tarefas = [(cond, chave, pesos, a, min(a + 250, SEED0 + n))
               for cond in conds for chave, pesos in defs for a in range(SEED0, SEED0 + n, 250)]
    with Pool(max(1, os.cpu_count() or 1)) as pool:
        partes = pool.map(tarefa, tarefas)
    res = {}
    for cond, chave, ini, lista in sorted(partes, key=lambda x: (x[0], x[1], x[2])):
        res.setdefault((cond, chave), []).extend(lista)
    return res


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    n_rob = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    arqs = [a for a in ["ga_melhor_aleatorio.json"] + sorted(glob.glob("replicas_ga/ga_melhor_s*.json")) if os.path.exists(a)]
    gas = [("GA_" + os.path.basename(a).replace("ga_melhor_", "").replace(".json", ""), json.load(open(a))["pesos"]) for a in arqs]
    defs = [("forte", None), ("busca", PESOS_BUSCA)] + gas
    print(f"{n} partidas por defensor, sementes {SEED0}..{SEED0 + n - 1}, {len(gas)} configuracoes do GA\n")
    res = rodar(["base"], n, defs)
    forte = res[("base", "forte")]
    print(f"{'defensor':<14}{'defesa % [IC95%]':>22}{'score (media)':>15}{'dif. defesa vs forte (pp)':>30}{'dif. score':>22}")
    for chave, _ in defs:
        r = res[("base", chave)]
        p, lo, hi = wilson(sum(x[0] for x in r), len(r))
        linha = f"{chave:<14}{p:>8.1f} [{lo:4.1f}, {hi:4.1f}]{st.mean(x[1] for x in r):>15.1f}"
        if chave != "forte":
            d1, l1, h1 = ic_pareado(r, forte, 0, 100); d2, l2, h2 = ic_pareado(r, forte, 1, 1)
            linha += f"{d1:>+12.1f} [{l1:+5.1f}, {h1:+5.1f}]{d2:>+11.1f} [{l2:+5.1f}, {h2:+5.1f}]"
        print(linha)
    # media das configuracoes do GA, pareada por semente
    if gas:
        medio = [(sum(res[("base", k)][i][0] for k, _ in gas) / len(gas), sum(res[("base", k)][i][1] for k, _ in gas) / len(gas))
                 for i in range(n)]
        d1 = ic_pareado(medio, forte, 0, 100); d2 = ic_pareado(medio, forte, 1, 1)
        print(f"\nMEDIA das {len(gas)} configuracoes do GA menos Estatico forte:  defesa {d1[0]:+.1f} pp [{d1[1]:+.1f}, {d1[2]:+.1f}]   score {d2[0]:+.1f} [{d2[1]:+.1f}, {d2[2]:+.1f}]")

    if n_rob > 0:
        print(f"\n== Robustez: {n_rob} partidas por celula (% defendido) ==")
        rr = rodar(CONDS, n_rob, defs)
        nomes = [k for k, _ in gas]
        print(f"{'condicao':<22}{'forte':>8}{'busca':>8}{'GA media':>10}{'dif. GA-forte (pp) [IC95%]':>34}")
        for cond in CONDS:
            f = rr[(cond, "forte")]
            medio = [(sum(rr[(cond, k)][i][0] for k in nomes) / len(nomes), 0) for i in range(n_rob)] if nomes else None
            pf = 100 * sum(x[0] for x in f) / n_rob
            pb = 100 * sum(x[0] for x in rr[(cond, "busca")]) / n_rob
            if medio:
                pg = 100 * sum(x[0] for x in medio) / n_rob
                d = ic_pareado(medio, f, 0, 100)
                print(f"{cond:<22}{pf:>8.1f}{pb:>8.1f}{pg:>10.1f}{d[0]:>+14.1f} [{d[1]:+5.1f}, {d[2]:+5.1f}]")


if __name__ == "__main__":
    main()
