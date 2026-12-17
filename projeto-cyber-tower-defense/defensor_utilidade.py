#!/usr/bin/env python3
"""
Defensor de UTILIDADE com CRENCA por host e INFERENCIA DO OBJETIVO (v2).

Precisa estar na MESMA pasta que cyber_td.py (v2).

1. CRENCA: b[h] = P(host h comprometido). Atualizada a cada turno por
     - propagacao: o ataque se espalha pelos vizinhos (noisy-OR), mais devagar em hosts remendados;
     - alertas: cada alerta multiplica a chance (odds) do host por lr_alerta;
     - silencio: turno sem alerta reduz levemente a chance;
     - investigacao: resultado positivo/negativo (usa a precisao conhecida do teste);
     - restaurar: crenca do host vai a 0.
2. OBJETIVO (oculto): q[a] = P(ativo a e o objetivo do atacante). Parte uniforme e passa a
     favorecer os ativos mais perto dos hosts que o defensor acredita comprometidos:
        q[a] ~ exp(-kappa * d_a),  d_a = menor distancia entre um host provavelmente
        comprometido (b > 0.5) e o ativo a.     (kappa = 0  ->  sem inferencia)
3. RISCO: P(perder) = soma_a q[a] * P(ativo a comprometido em `horizonte` turnos).
4. UTILIDADE de cada acao a:
       U(a) = - w_risco * risco_apos(a)
              - escassez(orcamento) * custo(a)
              - d_iso * PESO_INDISP * soma(importancia dos hosts isolados apos a)
              + w_info * b(1-b) / (1+dist_ate_ativo)      (so para 'investigar')
   Escolhe-se a de maior U (empate -> esperar).

Os numeros de PESOS sao o que o algoritmo genetico vai otimizar.

Uso:
  python3 defensor_utilidade.py bench [N]
  python3 defensor_utilidade.py demo [perfil] [seed]
"""
import math
import sys

import cyber_td as c
from cyber_td import (N, ATIVOS, ADJ, DIST, DIST_MIN, IMPORTANCIA, CUSTOS, Ambiente)

# pesos otimizaveis. PESOS = ponto de partida manual (chute de projeto).
PESOS = dict(w_risco=100.0, w_info=6.0, d_iso=4.0, escassez=1.0,
             pprop=0.20, lr_alerta=3.0, horizonte=4, kappa=1.0)
# PESOS_BUSCA = melhor configuracao achada por busca aleatoria (200 configs, sementes 1000-1079)
# no ambiente com ENTRADA OCULTA, e VALIDADA em sementes novas (3000-3299). O GA parte daqui.
PESOS_BUSCA = dict(w_risco=83.36, w_info=19.35, d_iso=3.77, escassez=2.42, pprop=0.16, lr_alerta=6.27, horizonte=8.88, kappa=0.51)


class Utilidade:
    nome = "Utilidade"
    SILENCIO = 0.92                 # odds *= SILENCIO para host sem alerta no turno
    ACERTO, FP_TESTE = 0.90, 0.05   # precisao ASSUMIDA do teste de investigacao

    def __init__(self, pesos=None, nome=None, log=False):
        self.w = dict(PESOS, **(pesos or {}))
        if nome:
            self.nome = nome
        self.log = log
        self.estado = ""
        self.reset()

    # ------------------------------------------------------------ crenca
    def reset(self):
        self.b = [0.0] * N
        self.b[0] = 1.0
        self.q = {a: 1 / len(ATIVOS) for a in ATIVOS}
        self.prev = None

    @staticmethod
    def _odds(p, mult):
        p = min(max(p, 1e-4), 1 - 1e-4)
        o = p / (1 - p) * mult
        return o / (1 + o)

    def _prop(self, b, iso, rem):
        nb = b[:]
        for h in range(1, N):
            if iso[h]:
                continue
            p = self.w["pprop"] * (0.4 if rem[h] else 1.0)
            q = 1.0
            for n in ADJ[h]:
                if not iso[n]:
                    q *= 1 - p * b[n]
            nb[h] = 1 - (1 - b[h]) * q
        return nb

    def _inferir_objetivo(self):
        """Atualiza q a partir da posicao provavel do atacante (hosts com b > 0.5)."""
        k = self.w["kappa"]
        if k <= 0:
            return
        prov = [h for h in range(1, N) if self.b[h] > 0.5]
        if not prov:
            self.q = {a: 1 / len(ATIVOS) for a in ATIVOS}
            return
        raw = {a: math.exp(-k * min(DIST[a][h] for h in prov)) for a in ATIVOS}
        z = sum(raw.values())
        self.q = {a: v / z for a, v in raw.items()}

    def _atualizar(self, o):
        if self.prev is not None:                       # ja houve um turno
            tipo = self.prev[0]
            if tipo == "restaurar":
                self.b[self.prev[1]] = 0.0
            self.b = self._prop(self.b, o["isolado"], o["remendado"])
            for h in range(1, N):
                n = o["alertas"][h]
                self.b[h] = self._odds(self.b[h], self.w["lr_alerta"] ** n if n else self.SILENCIO)
            if tipo == "investigar":
                k = self.prev[1]
                t, pos = o["investigado"][k]
                lr = self.ACERTO / self.FP_TESTE if pos else (1 - self.ACERTO) / (1 - self.FP_TESTE)
                self.b[k] = self._odds(self.b[k], lr)
            self._inferir_objetivo()

    # ------------------------------------------------------------ decisao
    def _risco(self, b, iso, rem):
        for _ in range(int(round(self.w["horizonte"]))):
            b = self._prop(b, iso, rem)
        return sum(self.q[a] * b[a] for a in ATIVOS)

    def agir(self, o):
        self._atualizar(o)
        b, iso, rem = self.b, o["isolado"], o["remendado"]
        orc = o["orcamento"]
        esc = 1 + self.w["escassez"] * (1 - orc / Ambiente.ORCAMENTO)
        pen_iso = self.w["d_iso"] * Ambiente.PESO_INDISP

        def util(b2, iso2, rem2, custo, extra=0.0):
            indisp = sum(IMPORTANCIA[h] for h in range(1, N) if iso2[h])
            return (-self.w["w_risco"] * self._risco(b2, iso2, rem2)
                    - esc * custo - pen_iso * indisp + extra)

        melhor, u_melhor = ("esperar",), util(b, iso, rem, 0)
        for h in range(1, N):
            if orc >= CUSTOS["investigar"]:
                info = self.w["w_info"] * b[h] * (1 - b[h]) / (1 + DIST_MIN[h])
                u = util(b, iso, rem, CUSTOS["investigar"], info)
                if u > u_melhor:
                    melhor, u_melhor = ("investigar", h), u
            if orc >= CUSTOS["restaurar"] and b[h] > 0.25:
                b2 = b[:]; b2[h] = 0.0
                iso2 = iso[:]; iso2[h] = False
                u = util(b2, iso2, rem, CUSTOS["restaurar"])
                if u > u_melhor:
                    melhor, u_melhor = ("restaurar", h), u
            if DIST_MIN[h] > 3:
                continue
            if (h not in ATIVOS and not iso[h] and sum(iso) < Ambiente.MAX_ISOLADOS
                    and orc >= CUSTOS["isolar"]):
                iso2 = iso[:]; iso2[h] = True
                u = util(b, iso2, rem, CUSTOS["isolar"])
                if u > u_melhor:
                    melhor, u_melhor = ("isolar", h), u
            if iso[h] and orc >= CUSTOS["liberar"]:
                iso2 = iso[:]; iso2[h] = False
                u = util(b, iso2, rem, CUSTOS["liberar"])
                if u > u_melhor:
                    melhor, u_melhor = ("liberar", h), u
            if not rem[h] and orc >= CUSTOS["remendar"]:
                rem2 = rem[:]; rem2[h] = True
                u = util(b, iso, rem2, CUSTOS["remendar"])
                if u > u_melhor:
                    melhor, u_melhor = ("remendar", h), u
        self.prev = melhor
        q = " ".join(f"{c.NOMES[a]}={self.q[a]:.2f}" for a in ATIVOS)
        self.estado = f"risco={self._risco(b, iso, rem):.2f} q[{q}]"
        return melhor


if __name__ == "__main__":
    a = sys.argv[1:] or ["bench"]
    if a[0] == "demo":
        perfil = a[1] if len(a) > 1 else "phishing"
        seed = int(a[2]) if len(a) > 2 else 1
        r = c.jogar(Ambiente(), Utilidade(), seed, perfil, log=True)
        print("\nResultado:", "DEFENDEU" if r["venceu"] else "PERDEU", r)
    else:
        c.bench(int(a[1]) if len(a) > 1 else 600,
                extras=[Utilidade(nome="Util(manual)"),
                        Utilidade(PESOS_BUSCA, nome="Util(busca)"),
                        Utilidade(dict(PESOS_BUSCA, kappa=0), nome="Util(busca,k=0)")])
