#!/usr/bin/env python3
"""
Gera os GRAFICOS e a TABELA do relatorio (pasta graficos/).

Precisa de: cyber_td.py, defensor_utilidade.py, defensor_q.py (e matplotlib).
Usa, se existirem na pasta:  ga_historico.csv, curva_q.csv, qtable.json, ga_melhor.json, ga_melhor_aleatorio.json
  (para varias execucoes, nomeie  ga_historico_1.csv, ga_historico_2.csv ...  e  curva_q_1.csv, curva_q_2.csv ...)

Uso:
  python3 graficos.py                 # tudo (bench de 600 partidas + robustez de 300 por condicao)
  python3 graficos.py 300 150         # bench de 300 e robustez de 150 (mais rapido)
  python3 graficos.py 600 0           # sem robustez

Gera:
  graficos/01_ga_convergencia.png (le tambem replicas_ga/saida_s*.txt)      graficos/02_q_aprendizado.png
  graficos/03_comparacao_defensores.png  graficos/04_por_perfil_e_objetivo.png
  graficos/05_robustez.png             graficos/resultados.csv
"""
import copy
import csv
import glob
import json
import os
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import cyber_td as c
from defensor_utilidade import Utilidade, PESOS_BUSCA

os.makedirs("graficos", exist_ok=True)
COR = {"Passivo": "#9e9e9e", "Aleatorio": "#bdbdbd", "FSM": "#8d6e63", "Estatico barato": "#90a4ae",
       "Estatico forte": "#546e7a", "Util(manual)": "#ffb74d", "Util(busca)": "#fb8c00",
       "Util(GA)": "#e65100", "Util(GA aleat.)": "#b71c1c", "Q-learning": "#1e88e5"}


def salvar(nome):
    plt.tight_layout()
    plt.savefig(f"graficos/{nome}", dpi=150)
    plt.close()
    print("  gerado:", f"graficos/{nome}")


def ler_csv(padrao):
    arqs = sorted(glob.glob(padrao))
    return [(a, list(csv.DictReader(open(a)))) for a in arqs]


# ------------------------------------------------------------------ 1 e 2: curvas de aprendizado
def ler_saida_ga(caminho):
    """Le as linhas de geracao da saida impressa pelo ga_pesos.py (replicas_ga/saida_s*.txt)."""
    import re
    padrao = re.compile(r"geracao\s+(\d+): melhor\s+([-\d.]+) \(defesa\s+([\d.]+)%\)\s+media\s+([-\d.]+)\s+pior\s+([-\d.]+)")
    linhas = []
    for l in open(caminho, encoding="utf-8"):
        m = padrao.search(l)
        if m:
            linhas.append({"geracao": m.group(1), "melhor": m.group(2), "media": m.group(4)})
    return linhas


def grafico_ga():
    runs = []          # (grupo, linhas): 'conhecidos' = pesos conhecidos na populacao; 'aleatorios' = so aleatorios
    for nome, linhas in ler_csv("ga_historico*.csv"):
        grupo = "aleatorios" if "aleatorio" in os.path.basename(nome) else "conhecidos"
        runs.append((grupo, linhas))
    for caminho in sorted(glob.glob("replicas_ga/saida_s*.txt")):
        linhas = ler_saida_ga(caminho)
        if linhas:
            runs.append(("aleatorios", linhas))
    if not runs:
        print("  (sem historico do GA, pulando grafico 1)"); return
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    rotulos_usados = set()
    estilos = {"aleatorios": ("#b71c1c", "#1e88e5", "so aleatorios"), "conhecidos": ("#6d4c41", "#90a4ae", "pesos conhecidos na populacao")}
    for grupo, linhas in runs:
        cor_melhor, cor_media, rot = estilos[grupo]
        g = [int(r["geracao"]) for r in linhas]
        ax.plot(g, [float(r["melhor"]) for r in linhas], "-o", ms=3, color=cor_melhor, alpha=0.75,
                label=f"melhor ({rot})" if ("m", grupo) not in rotulos_usados else None)
        ax.plot(g, [float(r["media"]) for r in linhas], "--", color=cor_media, alpha=0.75,
                label=f"media da populacao ({rot})" if ("a", grupo) not in rotulos_usados else None)
        rotulos_usados.update({("m", grupo), ("a", grupo)})
    n_al = sum(1 for g, _ in runs if g == "aleatorios")
    ax.set_xlabel("geracao"); ax.set_ylabel("fitness (score medio no treino)")
    ax.set_title(f"Convergencia do algoritmo genetico ({len(runs)} execucoes: {n_al} so aleatorios)")
    ax.grid(alpha=0.3); ax.legend(fontsize=7, loc="lower right")
    salvar("01_ga_convergencia.png")


def grafico_q():
    exec_ = ler_csv("curva_q*.csv")
    if not exec_:
        print("  (sem curva_q.csv, pulando grafico 2)"); return
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
    for nome, linhas in exec_:
        ep = [int(r["episodio"]) for r in linhas]
        a1.plot(ep, [float(r["defesa_validacao"]) for r in linhas], "-o", alpha=0.8, label=os.path.basename(nome))
        a2.plot(ep, [float(r["score_validacao"]) for r in linhas], "-o", alpha=0.8)
    a1.set_xlabel("episodios de treino"); a1.set_ylabel("% defendido (validacao)")
    a2.set_xlabel("episodios de treino"); a2.set_ylabel("score medio (validacao)")
    a1.set_title("Q-learning: defesa"); a2.set_title("Q-learning: score")
    for a in (a1, a2): a.grid(alpha=0.3)
    if len(exec_) > 1: a1.legend(fontsize=7)
    salvar("02_q_aprendizado.png")


# ------------------------------------------------------------------ defensores
def montar_defensores():
    defs = [c.Passivo(), c.Aleatorio(), c.FSM(),
            c.PlanoEstatico("Estatico barato", c.PLANO_ESTATICO_BARATO),
            c.PlanoEstatico("Estatico forte", c.PLANO_ESTATICO_FORTE),
            Utilidade(nome="Util(manual)"), Utilidade(PESOS_BUSCA, nome="Util(busca)")]
    if os.path.exists("ga_melhor.json"):
        defs.append(Utilidade(json.load(open("ga_melhor.json"))["pesos"], nome="Util(GA)"))
    if os.path.exists("ga_melhor_aleatorio.json"):      # GA que partiu so de individuos aleatorios
        defs.append(Utilidade(json.load(open("ga_melhor_aleatorio.json"))["pesos"], nome="Util(GA aleat.)"))
    if os.path.exists("qtable.json"):
        from defensor_q import QDefensor
        defs.append(QDefensor.carregar("qtable.json", nome="Q-learning"))
    return defs


def grafico_comparacao(n):
    env = c.Ambiente()
    defs = montar_defensores()
    resultados = {}
    print(f"  simulando {n} partidas por defensor ...")
    for d in defs:
        resultados[d.nome] = [c.jogar(env, d, s) for s in range(n)]
    nomes = list(resultados)
    est = {k: c.estatisticas(v) for k, v in resultados.items()}

    with open("graficos/resultados.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["defensor", "defesa_pct", "ic95_inf", "ic95_sup", "score_medio", "score_dp", "turnos", "gasto"])
        for k in nomes:
            p, lo, hi, m, dp = est[k]
            w.writerow([k, f"{p:.1f}", f"{lo:.1f}", f"{hi:.1f}", f"{m:.1f}", f"{dp:.1f}",
                        f"{st.mean(r['turnos'] for r in resultados[k]):.1f}",
                        f"{st.mean(r['gasto'] for r in resultados[k]):.1f}"])
    print("  gerado: graficos/resultados.csv")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5))
    y = range(len(nomes))
    ps = [est[k][0] for k in nomes]
    err = [[est[k][0] - est[k][1] for k in nomes], [est[k][2] - est[k][0] for k in nomes]]
    a1.barh(y, ps, xerr=err, color=[COR.get(k, "#607d8b") for k in nomes], capsize=3)
    a1.set_yticks(list(y)); a1.set_yticklabels(nomes); a1.invert_yaxis()
    a1.set_xlabel("% de partidas em que o objetivo foi defendido (IC 95%)"); a1.set_xlim(0, 100); a1.grid(axis="x", alpha=0.3)
    ms = [est[k][3] for k in nomes]; dps = [est[k][4] for k in nomes]
    a2.barh(y, ms, xerr=dps, color=[COR.get(k, "#607d8b") for k in nomes], capsize=3, alpha=0.9)
    a2.set_yticks(list(y)); a2.set_yticklabels([]); a2.invert_yaxis()
    a2.set_xlabel("score medio por partida (barra = desvio padrao)"); a2.grid(axis="x", alpha=0.3)
    fig.suptitle(f"Comparacao dos defensores ({n} partidas, entrada oculta)")
    salvar("03_comparacao_defensores.png")

    # por perfil e por objetivo oculto
    destaque = [k for k in ("Estatico forte", "Util(busca)", "Util(GA)", "Util(GA aleat.)", "Q-learning", "FSM") if k in resultados]
    fig, (b1, b2) = plt.subplots(1, 2, figsize=(11, 4))
    for ax, chave, rotulos in ((b1, "perfil", list(c.PERFIS)), (b2, "alvo", [c.NOMES[a] for a in c.ATIVOS])):
        larg = 0.8 / len(destaque)
        for i, k in enumerate(destaque):
            vals = []
            for r_ in (list(c.PERFIS) if chave == "perfil" else c.ATIVOS):
                x = [r for r in resultados[k] if r[chave] == r_]
                vals.append(100 * sum(r["venceu"] for r in x) / max(1, len(x)))
            ax.bar([j + i * larg for j in range(len(rotulos))], vals, larg, label=k, color=COR.get(k))
        ax.set_xticks([j + 0.4 - larg / 2 for j in range(len(rotulos))]); ax.set_xticklabels(rotulos)
        ax.set_ylabel("% defendido"); ax.set_ylim(0, 118); ax.set_yticks(range(0, 101, 20)); ax.grid(axis="y", alpha=0.3)
    b1.set_title("Por perfil do atacante"); b2.set_title("Por objetivo oculto do atacante")
    b1.legend(fontsize=7, ncol=3, loc="upper center")
    salvar("04_por_perfil_e_objetivo.png")


# ------------------------------------------------------------------ 5: robustez
def grafico_robustez(n):
    base = copy.deepcopy(c.PERFIS)
    orc, fp, oculta = c.Ambiente.ORCAMENTO, c.Ambiente.FP, c.Ambiente.ENTRADA_OCULTA

    def aplicar(cond):
        c.PERFIS.update(copy.deepcopy(base)); c.Ambiente.ORCAMENTO = orc; c.Ambiente.FP = fp
        c.Ambiente.ENTRADA_OCULTA = True
        if cond == "entrada livre": c.Ambiente.ENTRADA_OCULTA = False
        if cond == "atacante +25%":
            for k, v in base.items(): c.PERFIS[k] = dict(v, p=min(0.95, v["p"] * 1.25))
        if cond == "deteccao -40%":
            for k, v in base.items(): c.PERFIS[k] = dict(v, detecta=v["detecta"] * 0.6)
        if cond == "falsos alarmes x2.5": c.Ambiente.FP = 0.10
        if cond == "orcamento 16": c.Ambiente.ORCAMENTO = 16

    conds = ["base", "entrada livre", "atacante +25%", "deteccao -40%", "falsos alarmes x2.5", "orcamento 16"]
    nomes = ("FSM", "Estatico barato", "Estatico forte", "Util(busca)", "Util(GA aleat.)", "Q-learning")
    tab = {}
    print(f"  robustez: {n} partidas por defensor e condicao ...")
    for cond in conds:
        aplicar(cond)
        for d in [x for x in montar_defensores() if x.nome in nomes]:
            rs = [c.jogar(c.Ambiente(), d, s) for s in range(6000, 6000 + n)]
            tab[(cond, d.nome)] = 100 * sum(r["venceu"] for r in rs) / len(rs)
    aplicar("base"); c.Ambiente.ENTRADA_OCULTA = oculta
    presentes = [k for k in nomes if (conds[0], k) in tab]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    larg = 0.8 / len(presentes)
    for i, k in enumerate(presentes):
        ax.bar([j + i * larg for j in range(len(conds))], [tab[(cn, k)] for cn in conds], larg, label=k, color=COR.get(k))
    ax.set_xticks([j + 0.4 - larg / 2 for j in range(len(conds))]); ax.set_xticklabels(conds, fontsize=8)
    ax.set_ylabel("% defendido"); ax.set_ylim(0, 100); ax.grid(axis="y", alpha=0.3); ax.legend(fontsize=7, ncol=3)
    ax.set_title(f"Robustez a mudancas nas condicoes do ataque ({n} partidas por barra)")
    salvar("05_robustez.png")
    with open("graficos/robustez.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["condicao"] + presentes)
        for cn in conds: w.writerow([cn] + [f"{tab[(cn, k)]:.1f}" for k in presentes])
    print("  gerado: graficos/robustez.csv")


if __name__ == "__main__":
    a = sys.argv[1:]
    n_bench = int(a[0]) if len(a) > 0 else 600
    n_rob = int(a[1]) if len(a) > 1 else 300
    print("Gerando graficos ...")
    grafico_ga()
    grafico_q()
    grafico_comparacao(n_bench)
    if n_rob > 0:
        grafico_robustez(n_rob)
    print("\nPronto. Veja a pasta graficos/")
