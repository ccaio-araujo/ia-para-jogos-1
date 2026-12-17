#!/usr/bin/env python3
"""
Robustez das configuracoes do GA (so aleatorios) contra o plano estatico forte.

Le os pesos de:  ga_melhor_aleatorio.json  (execucao semente 1)  e  replicas_ga/ga_melhor_s*.json
Precisa de cyber_td.py e defensor_utilidade.py na mesma pasta.

Uso:
  python3 robustez_ga.py          # 300 partidas por celula (sementes 6000-6299)
  python3 robustez_ga.py 150      # mais rapido
"""
import copy
import glob
import json
import os
import statistics as st
import sys

import cyber_td as c
from defensor_utilidade import Utilidade

N_PART = int(sys.argv[1]) if len(sys.argv) > 1 else 300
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


arqs = [a for a in ["ga_melhor_aleatorio.json"] + sorted(glob.glob("replicas_ga/ga_melhor_s*.json")) if os.path.exists(a)]
gas = [(os.path.basename(a).replace("ga_melhor_", "").replace(".json", ""), json.load(open(a))["pesos"]) for a in arqs]
print(f"{len(gas)} configuracoes do GA: {[n for n, _ in gas]}   ({N_PART} partidas por celula)\n")

tab = {}
for cond in CONDS:
    aplicar(cond)
    forte = c.PlanoEstatico("forte", c.PLANO_ESTATICO_FORTE)
    tab[(cond, "forte")] = 100 * sum(c.jogar(c.Ambiente(), forte, s)["venceu"] for s in range(6000, 6000 + N_PART)) / N_PART
    for nome, pesos in gas:
        d = Utilidade(pesos)
        tab[(cond, nome)] = 100 * sum(c.jogar(c.Ambiente(), d, s)["venceu"] for s in range(6000, 6000 + N_PART)) / N_PART
aplicar("base")

nomes = [n for n, _ in gas]
print(f"{'condicao':<22}{'forte':>8}" + "".join(f"{n:>8}" for n in nomes) + f"{'GA media':>10}{'dif.':>8}")
for cond in CONDS:
    m = st.mean(tab[(cond, n)] for n in nomes)
    print(f"{cond:<22}{tab[(cond, 'forte')]:>8.1f}" + "".join(f"{tab[(cond, n)]:>8.1f}" for n in nomes)
          + f"{m:>10.1f}{m - tab[(cond, 'forte')]:>+8.1f}")
print("\n(dif. = media das configuracoes do GA menos o plano estatico forte, em pontos percentuais)")
