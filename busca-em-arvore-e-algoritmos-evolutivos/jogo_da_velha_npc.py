#!/usr/bin/env python3
"""
NPC para Jogo da Velha com Minimax (alfa-beta), MCTS e baseline FSM.

Uso:
  python jogo_da_velha_npc.py play [minimax|mcts|fsm]   # humano (X) vs NPC (O), com logs
  python jogo_da_velha_npc.py bench [N]                 # torneio e métricas (N jogos por confronto)
"""
import math
import random
import sys
import time

LINHAS = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
VAZIO = " "


# ---------------------------------------------------------------- regras
def vencedor(b):
    for a, c, d in LINHAS:
        if b[a] != VAZIO and b[a] == b[c] == b[d]:
            return b[a]
    return None

def jogadas(b):
    return [i for i, v in enumerate(b) if v == VAZIO]

def terminal(b):
    return vencedor(b) is not None or VAZIO not in b

def aplicar(b, i, j):
    n = list(b); n[i] = j
    return tuple(n)

def outro(j):
    return "O" if j == "X" else "X"

def mostrar(b):
    for r in range(3):
        print(" " + " | ".join(b[r*3:r*3+3]))
        if r < 2: print("---+---+---")


# ---------------------------------------------------------------- Minimax + alfa-beta
class Minimax:
    nome = "Minimax"
    def __init__(self, alfabeta=True, log=False):
        self.alfabeta = alfabeta
        self.log = log
        self.nos = 0

    def escolher(self, b, eu):
        self.nos = 0
        melhor, melhor_v = None, -math.inf
        alfa, beta = -math.inf, math.inf
        for m in jogadas(b):
            v = self._mm(aplicar(b, m, eu), eu, outro(eu), 1, alfa, beta, False)
            if self.log:
                print(f"  [Minimax] jogada {m}: valor {v}")
            if v > melhor_v:
                melhor, melhor_v = m, v
            alfa = max(alfa, melhor_v)
        if self.log:
            print(f"  [Minimax] nós visitados: {self.nos} -> escolhe {melhor}")
        return melhor

    def _mm(self, b, eu, vez, prof, alfa, beta, maximizando):
        self.nos += 1
        w = vencedor(b)
        if w == eu:   return 10 - prof     # vitória mais rápida vale mais
        if w:         return prof - 10     # derrota mais tardia é menos ruim
        if VAZIO not in b: return 0
        if maximizando:
            v = -math.inf
            for m in jogadas(b):
                v = max(v, self._mm(aplicar(b, m, vez), eu, outro(vez), prof+1, alfa, beta, False))
                if self.alfabeta:
                    alfa = max(alfa, v)
                    if alfa >= beta: break
            return v
        v = math.inf
        for m in jogadas(b):
            v = min(v, self._mm(aplicar(b, m, vez), eu, outro(vez), prof+1, alfa, beta, True))
            if self.alfabeta:
                beta = min(beta, v)
                if alfa >= beta: break
        return v


# ---------------------------------------------------------------- MCTS
class No:
    __slots__ = ("estado", "quem_jogou", "pai", "mov", "filhos", "livres", "vit", "vis")
    def __init__(self, estado, quem_jogou, pai=None, mov=None):
        self.estado, self.quem_jogou, self.pai, self.mov = estado, quem_jogou, pai, mov
        self.filhos = []
        self.livres = [] if terminal(estado) else jogadas(estado)
        self.vit, self.vis = 0.0, 0

class MCTS:
    nome = "MCTS"
    def __init__(self, iteracoes=500, c=1.41, log=False):
        self.iteracoes, self.c, self.log = iteracoes, c, log
        self.nos = 0

    def escolher(self, b, eu):
        raiz = No(b, outro(eu))
        self.nos = 1
        for _ in range(self.iteracoes):
            n = raiz
            # 1. Seleção (UCB1)
            while not n.livres and n.filhos:
                n = max(n.filhos, key=lambda f: f.vit/f.vis +
                        self.c*math.sqrt(math.log(n.vis)/f.vis))
            # 2. Expansão
            if n.livres:
                m = n.livres.pop(random.randrange(len(n.livres)))
                f = No(aplicar(n.estado, m, outro(n.quem_jogou)), outro(n.quem_jogou), n, m)
                n.filhos.append(f); n = f; self.nos += 1
            # 3. Simulação (rollout aleatório)
            est, vez = n.estado, outro(n.quem_jogou)
            while not terminal(est):
                est = aplicar(est, random.choice(jogadas(est)), vez)
                vez = outro(vez)
            w = vencedor(est)
            # 4. Retropropagação
            while n:
                n.vis += 1
                n.vit += 0.5 if w is None else (1.0 if w == n.quem_jogou else 0.0)
                n = n.pai
        if self.log:
            for f in sorted(raiz.filhos, key=lambda f: f.mov):
                print(f"  [MCTS] jogada {f.mov}: {f.vit/f.vis:.2f} em {f.vis} visitas")
        return max(raiz.filhos, key=lambda f: f.vis).mov


# ---------------------------------------------------------------- baselines
class FSM:
    """Máquina de estados reativa: ATACAR -> DEFENDER -> CENTRO -> CANTO -> LADO."""
    nome = "FSM"
    def __init__(self, log=False): self.log, self.nos = log, 0

    def _completa(self, b, j):
        for a, c, d in LINHAS:
            t = [b[a], b[c], b[d]]
            if t.count(j) == 2 and t.count(VAZIO) == 1:
                return (a, c, d)[t.index(VAZIO)]
        return None

    def escolher(self, b, eu):
        m = self._completa(b, eu); estado = "ATACAR"
        if m is None: m = self._completa(b, outro(eu)); estado = "DEFENDER"
        if m is None and b[4] == VAZIO: m, estado = 4, "CENTRO"
        if m is None:
            c = [i for i in (0,2,6,8) if b[i] == VAZIO]
            if c: m, estado = random.choice(c), "CANTO"
        if m is None: m, estado = random.choice(jogadas(b)), "LADO"
        if self.log: print(f"  [FSM] estado {estado} -> {m}")
        return m

class Aleatorio:
    nome = "Aleatório"
    nos = 0
    def escolher(self, b, eu): return random.choice(jogadas(b))


# ---------------------------------------------------------------- partidas
def partida(ax, ao):
    b = tuple([VAZIO]*9)
    ag = {"X": ax, "O": ao}
    vez, tempos, nos, n = "X", {"X": 0.0, "O": 0.0}, {"X": 0, "O": 0}, {"X": 0, "O": 0}
    while not terminal(b):
        t = time.perf_counter()
        m = ag[vez].escolher(b, vez)
        tempos[vez] += time.perf_counter() - t
        nos[vez] += ag[vez].nos; n[vez] += 1
        b = aplicar(b, m, vez)
        vez = outro(vez)
    return vencedor(b), tempos, nos, n

def confronto(a, b, N):
    """a e b alternam lados. Retorna V/E/D de 'a' + métricas por jogada."""
    v = e = d = 0
    tempo = nos = jog = 0
    for i in range(N):
        a_x = i % 2 == 0
        w, t, nn, n = partida(a if a_x else b, b if a_x else a)
        la = "X" if a_x else "O"
        if w is None: e += 1
        elif w == la: v += 1
        else: d += 1
        tempo += t[la]; nos += nn[la]; jog += n[la]
    return v, e, d, 1000*tempo/jog, nos/jog

def bench(N=200):
    random.seed(42)
    ags = [Minimax(alfabeta=False), Minimax(alfabeta=True), MCTS(100), MCTS(1000), FSM()]
    ags[0].nome, ags[1].nome = "Minimax puro", "Minimax α-β"
    ags[2].nome, ags[3].nome = "MCTS-100", "MCTS-1000"
    print(f"\n== Contra jogador aleatório ({N} jogos, alternando lados) ==")
    print(f"{'Agente':<14}{'V':>5}{'E':>5}{'D':>5}{'ms/jogada':>12}{'nós/jogada':>12}")
    for a in ags:
        v, e, d, ms, nn = confronto(a, Aleatorio(), N)
        print(f"{a.nome:<14}{v:>5}{e:>5}{d:>5}{ms:>12.3f}{nn:>12.1f}")
    print(f"\n== Confrontos diretos ({N//2} jogos, V/E/D do primeiro) ==")
    pares = [(1,2),(1,3),(1,4),(2,4),(3,4)]
    for i, j in pares:
        v, e, d, _, _ = confronto(ags[i], ags[j], N//2)
        print(f"{ags[i].nome:<14} vs {ags[j].nome:<14} {v:>4}/{e:>3}/{d:>3}")
    print("\n(Jogo da velha é empate com jogo ótimo; derrotas de agentes ótimos devem ser 0.)")

def play(tipo="minimax"):
    npc = {"minimax": Minimax(log=True), "mcts": MCTS(1000, log=True), "fsm": FSM(log=True)}[tipo]
    b, vez = tuple([VAZIO]*9), "X"
    print(f"Você é X; NPC ({npc.nome}) é O. Casas 0-8 (esq→dir, cima→baixo).")
    while not terminal(b):
        mostrar(b); print()
        if vez == "X":
            m = int(input("Sua jogada: "))
            if m not in jogadas(b): print("Inválida."); continue
        else:
            m = npc.escolher(b, "O"); print(f"NPC joga {m}")
        b = aplicar(b, m, vez); vez = outro(vez)
    mostrar(b)
    w = vencedor(b); print("Empate!" if w is None else f"Vencedor: {w}")

if __name__ == "__main__":
    a = sys.argv[1:] or ["bench"]
    if a[0] == "play": play(a[1] if len(a) > 1 else "minimax")
    else: bench(int(a[1]) if len(a) > 1 else 200)
