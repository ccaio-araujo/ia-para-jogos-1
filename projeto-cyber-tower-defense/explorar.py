#!/usr/bin/env python3
"""
Exploracao do Cyber Tower Defense (precisa de cyber_td.py e defensor_utilidade.py na mesma pasta).

Defensores: util (pesos buscados), util0 (buscados sem inferencia), manual, fsm, estatico (forte), barato, passivo, q (precisa de qtable.json)
Perfis:     phishing, lateral, ransomware, auto (sorteado pela semente)

Comandos:
  python3 explorar.py jogo SEMENTE PERFIL [DEFENSOR]        # uma partida com log
  python3 explorar.py comparar SEMENTE PERFIL               # mesma semente, todos os defensores (1 linha cada)
  python3 explorar.py lote N [DEFENSOR]                     # % defendido por perfil e por objetivo oculto
  python3 explorar.py achar vitoria|derrota PERFIL [DEFENSOR] [QUANTAS]   # sementes boas para o video
"""
import sys

import cyber_td as c
from defensor_utilidade import Utilidade, PESOS_BUSCA


def fabrica(nome):
    if nome == "util":    return Utilidade(PESOS_BUSCA, nome="Util(busca)")
    if nome == "util0":   return Utilidade(dict(PESOS_BUSCA, kappa=0), nome="Util(k=0)")
    if nome == "manual":  return Utilidade(nome="Util(manual)")
    if nome == "fsm":     return c.FSM()
    if nome == "passivo": return c.Passivo()
    if nome == "q":
        from defensor_q import QDefensor
        return QDefensor.carregar("qtable.json", nome="Q-learning")
    if nome == "estatico":   return c.PlanoEstatico("Estatico forte", c.PLANO_ESTATICO_FORTE)
    if nome == "barato":     return c.PlanoEstatico("Estatico barato", c.PLANO_ESTATICO_BARATO)
    sys.exit(f"defensor desconhecido: {nome}")


def perfil_arg(p):
    if p == "auto":
        return None
    if p not in c.PERFIS:
        sys.exit(f"perfil desconhecido: {p} (use {', '.join(c.PERFIS)} ou auto)")
    return p


def main(a):
    if len(a) < 1:
        print(__doc__); return
    cmd, env = a[0], c.Ambiente()

    if cmd == "jogo":
        seed, perfil = int(a[1]), perfil_arg(a[2])
        d = fabrica(a[3] if len(a) > 3 else "util")
        r = c.jogar(env, d, seed, perfil, log=True)
        print("\nResultado:", "DEFENDEU" if r["venceu"] else f"PERDEU no turno {r['turnos']}",
              f"| objetivo={c.NOMES[r['alvo']]} | score={r['score']:.1f}")

    elif cmd == "comparar":
        seed, perfil = int(a[1]), perfil_arg(a[2])
        print(f"{'Defensor':<17}{'Resultado':<18}{'Objetivo':<9}{'Score':>8}{'Gasto':>7}")
        import os
        lista = ["passivo", "fsm", "barato", "estatico", "manual", "util0", "util"]
        if os.path.exists("qtable.json"):
            lista.insert(4, "q")
        for nome in lista:
            d = fabrica(nome)
            r = c.jogar(env, d, seed, perfil)
            res = "DEFENDEU" if r["venceu"] else f"perdeu (t={r['turnos']})"
            print(f"{d.nome:<17}{res:<18}{c.NOMES[r['alvo']]:<9}{r['score']:>8.1f}{r['gasto']:>7}")

    elif cmd == "lote":
        n = int(a[1])
        d = fabrica(a[2] if len(a) > 2 else "util")
        rs = [c.jogar(env, d, s) for s in range(n)]
        print(f"{d.nome}: {n} partidas, defendeu {100*sum(r['venceu'] for r in rs)/n:.1f}%\n")
        print("por perfil do atacante:")
        for p in c.PERFIS:
            x = [r for r in rs if r["perfil"] == p]
            print(f"  {p:<11} {100*sum(r['venceu'] for r in x)/len(x):5.1f}%  (n={len(x)})")
        print("por objetivo oculto:")
        for al in c.ATIVOS:
            x = [r for r in rs if r["alvo"] == al]
            print(f"  {c.NOMES[al]:<11} {100*sum(r['venceu'] for r in x)/len(x):5.1f}%  (n={len(x)})")

    elif cmd == "achar":
        quer_vitoria = a[1] == "vitoria"
        perfil = perfil_arg(a[2])
        d = fabrica(a[3] if len(a) > 3 else "util")
        quantas = int(a[4]) if len(a) > 4 else 5
        achadas = []
        for s in range(2000):
            r = c.jogar(env, d, s, perfil)
            if r["venceu"] == quer_vitoria:
                achadas.append((s, r))
                if len(achadas) >= quantas:
                    break
        print(f"Sementes onde {d.nome} {'DEFENDEU' if quer_vitoria else 'PERDEU'} (perfil={a[2]}):")
        for s, r in achadas:
            print(f"  semente {s:<5} objetivo={c.NOMES[r['alvo']]:<7} turnos={r['turnos']:<3} score={r['score']:.1f}")
        print(f"\nPara ver o log:  python3 explorar.py jogo {achadas[0][0]} {a[2]} {a[3] if len(a) > 3 else 'util'}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
