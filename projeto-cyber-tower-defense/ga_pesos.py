#!/usr/bin/env python3
"""
Algoritmo GENETICO para evoluir os pesos do defensor de utilidade.

Precisa de cyber_td.py e defensor_utilidade.py na mesma pasta.

  genoma   : 8 numeros reais (w_risco, w_info, d_iso, escassez, pprop, lr_alerta, horizonte, kappa)
  fitness  : score medio do defensor em SEMENTES DE TREINO (fixas, para comparar justo)
  selecao  : torneio (k=3)       cruzamento: BLX-alpha (0.3)      mutacao: gaussiana por gene
  elitismo : os melhores passam intactos para a proxima geracao
  populacao inicial: inclui os pesos manuais, os pesos da busca aleatoria e individuos aleatorios

Sementes SEPARADAS (nunca misturar):
  treino     7000..(7000+N_TREINO)    -> usadas no fitness (diferentes das usadas na busca aleatoria)
  validacao  3000..3299               -> escolhe o melhor entre os finalistas
  teste      4000..4799               -> numero final reportado (nunca usado para escolher nada)

Uso:
  python3 ga_pesos.py                      # padrao: populacao 20, 10 geracoes, 100 sementes de treino
  python3 ga_pesos.py 24 12 100 7          # populacao, geracoes, sementes de treino, semente do GA
  python3 ga_pesos.py 20 10 100 1 1        # ultimo argumento 1 = populacao inicial SO de aleatorios
Saidas: ga_historico.csv (fitness por geracao, para o grafico) e ga_melhor.json (melhores pesos).
"""
import csv
import json
import os
import random
import statistics as st
import sys
import time
from multiprocessing import Pool

import cyber_td as c
from defensor_utilidade import Utilidade, PESOS, PESOS_BUSCA

LIMITES = dict(w_risco=(30, 600), w_info=(0, 30), d_iso=(0.5, 10), escassez=(0, 3),
               pprop=(0.05, 0.5), lr_alerta=(1.5, 8), horizonte=(3, 9), kappa=(0, 3))
GENES = list(LIMITES)

TREINO0, VALID, TESTE = 7000, range(3000, 3300), range(4000, 4800)


def limitar(g):
    return {k: min(max(g[k], LIMITES[k][0]), LIMITES[k][1]) for k in GENES}


def aleatorio(rng):
    return {k: rng.uniform(*LIMITES[k]) for k in GENES}


def avaliar_genoma(args):
    """Executado em processos filhos. Retorna (score medio, % defendido)."""
    genoma, sementes = args
    env = c.Ambiente()
    return c.avaliar(env, Utilidade(genoma), sementes)[::-1]       # (score, defesa)


def torneio(pop, fit, rng, k=3):
    cand = rng.sample(range(len(pop)), k)
    return pop[max(cand, key=lambda i: fit[i])]


def cruzar(a, b, rng, alpha=0.3):
    filho = {}
    for g in GENES:
        lo, hi = sorted((a[g], b[g]))
        d = hi - lo
        filho[g] = rng.uniform(lo - alpha * d, hi + alpha * d)
    return limitar(filho)


def mutar(g, rng, p=0.3, sigma=0.10):
    novo = dict(g)
    for k in GENES:
        if rng.random() < p:
            lo, hi = LIMITES[k]
            novo[k] += rng.gauss(0, sigma * (hi - lo))
    return limitar(novo)


def pareado(ra, rb):
    """Diferenca pareada a - b (defesa em pp e score), com IC95%, a partir de listas de resultados."""
    out = {}
    for chave, esc in (("venceu", 100), ("score", 1)):
        d = [float(x[chave]) - float(y[chave]) for x, y in zip(ra, rb)]
        m = sum(d) / len(d)
        se = st.stdev(d) / len(d) ** 0.5
        out[chave] = (esc * m, esc * (m - 1.96 * se), esc * (m + 1.96 * se))
    return out


def main(tam_pop=20, geracoes=10, n_treino=100, semente_ga=1, so_aleatorio=False):
    rng = random.Random(semente_ga)
    treino = list(range(TREINO0, TREINO0 + n_treino))
    pop = [] if so_aleatorio else [dict(PESOS_BUSCA), {k: PESOS[k] for k in GENES}]
    pop += [aleatorio(rng) for _ in range(tam_pop - len(pop))]
    elite_n = 2
    historico, melhor_global = [], None
    n_proc = max(1, (os.cpu_count() or 2))
    print(f"GA ({'so aleatorios' if so_aleatorio else 'com pesos manuais e da busca na populacao'}): populacao={tam_pop}  geracoes={geracoes}  sementes de treino={n_treino}  processos={n_proc}")
    t0 = time.time()
    with Pool(n_proc) as pool:
        for ger in range(geracoes + 1):
            res = pool.map(avaliar_genoma, [(g, treino) for g in pop])
            fit = [r[0] for r in res]
            ordem = sorted(range(len(pop)), key=lambda i: -fit[i])
            melhor = ordem[0]
            if melhor_global is None or fit[melhor] > melhor_global[0]:
                melhor_global = (fit[melhor], res[melhor][1], dict(pop[melhor]))
            historico.append((ger, fit[melhor], st.mean(fit), min(fit), res[melhor][1]))
            print(f"  geracao {ger:>2}: melhor {fit[melhor]:7.2f} (defesa {res[melhor][1]:5.1f}%)  "
                  f"media {st.mean(fit):7.2f}  pior {min(fit):7.2f}   [{time.time()-t0:5.0f}s]")
            if ger == geracoes:
                break
            nova = [dict(pop[i]) for i in ordem[:elite_n]]
            while len(nova) < tam_pop:
                filho = cruzar(torneio(pop, fit, rng), torneio(pop, fit, rng), rng)
                nova.append(mutar(filho, rng))
            pop = nova
        finalistas = [pop[i] for i in ordem[:3]] + [melhor_global[2]]

    # ---- validacao: escolhe o melhor finalista em sementes que o GA nunca viu
    env = c.Ambiente()
    val = []
    for g in finalistas:
        w, s = c.avaliar(env, Utilidade(g), VALID)
        val.append((s, w, g))
    val.sort(key=lambda x: -x[0])
    s_val, w_val, campeao = val[0]
    print(f"\nCampeao escolhido na VALIDACAO (sementes 3000-3299): score {s_val:.1f}, defesa {w_val:.1f}%")

    # ---- teste final (sementes 4000-4799), pareado contra as referencias
    print("\n== TESTE FINAL (800 sementes novas, comparacao PAREADA) ==")
    ga = Utilidade(campeao, nome="Util(GA)")
    rg = [c.jogar(env, ga, s) for s in TESTE]
    refs = [("Util(busca aleatoria)", Utilidade(PESOS_BUSCA)),
            ("Util(manual)", Utilidade()),
            ("Estatico forte", c.PlanoEstatico("forte", c.PLANO_ESTATICO_FORTE))]
    for nome, ref in refs:
        rb = [c.jogar(env, ref, s) for s in TESTE]
        d = pareado(rg, rb)
        print(f"  Util(GA) - {nome:<22} defesa {d['venceu'][0]:+6.1f} pp [{d['venceu'][1]:+6.1f}, {d['venceu'][2]:+6.1f}]"
              f"   score {d['score'][0]:+6.1f} [{d['score'][1]:+6.1f}, {d['score'][2]:+6.1f}]")
    p, lo, hi, m, dp = c.estatisticas(rg)
    print(f"\nUtil(GA) no teste: defesa {p:.1f}% [{lo:.1f}, {hi:.1f}]   score {m:.1f} +- {dp:.1f}")

    with open("ga_historico.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["geracao", "melhor", "media", "pior", "defesa_do_melhor"])
        w.writerows(historico)
    json.dump({"pesos": {k: round(v, 3) for k, v in campeao.items()},
               "validacao": {"score": s_val, "defesa": w_val}}, open("ga_melhor.json", "w"), indent=2)
    print("\nMelhores pesos (cole em PESOS_GA no defensor_utilidade.py):")
    print("PESOS_GA = dict(" + ", ".join(f"{k}={campeao[k]:.2f}" for k in GENES) + ")")
    print("\nArquivos gerados: ga_historico.csv, ga_melhor.json")


if __name__ == "__main__":
    a = [float(x) for x in sys.argv[1:]]
    main(int(a[0]) if len(a) > 0 else 20, int(a[1]) if len(a) > 1 else 10,
         int(a[2]) if len(a) > 2 else 100, int(a[3]) if len(a) > 3 else 1,
         bool(int(a[4])) if len(a) > 4 else False)
