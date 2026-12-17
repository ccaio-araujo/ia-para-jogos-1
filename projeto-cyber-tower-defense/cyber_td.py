#!/usr/bin/env python3
"""
Cyber Tower Defense - simulador v2

Rede como grafo (12 hosts). Um ATACANTE entra pela INTERNET e avanca (A* ponderado
por risco) ate o SEU OBJETIVO: um dos 3 ATIVOS criticos (DB, BACKUP, ADMIN), sorteado a
cada partida e OCULTO do defensor. O DEFENSOR nao ve quem esta comprometido nem o
objetivo: so recebe alertas ruidosos (falsos positivos e atrasos) e decide, com orcamento
limitado, entre investigar, isolar, liberar, restaurar ou remendar hosts.
Perde-se se o ativo-objetivo do atacante for comprometido.

Uso:
  python3 cyber_td.py bench [N]              # compara defensores (N partidas por perfil)
  python3 cyber_td.py demo [perfil] [seed]   # uma partida com log (perfis: phishing, lateral, ransomware)

Interface do defensor:
  class MeuDefensor:
      nome = "..."
      def reset(self): ...
      def agir(self, obs) -> acao        # acao e uma tupla, ver ACOES
"""
import heapq
import random
import sys
import statistics as st

# ------------------------------------------------------------------ rede
NOMES = ["INTERNET", "WEB", "MAIL", "VPN", "PC_A", "PC_B", "PC_C",
         "FILE", "APP", "DB", "BACKUP", "ADMIN"]
N = len(NOMES)
INTERNET = 0
ATIVOS = [9, 10, 11]            # DB, BACKUP, ADMIN
ARESTAS = [(0, 1), (0, 2), (0, 3),                       # entradas (DMZ)
           (1, 4), (2, 4), (2, 5), (3, 5), (3, 6),       # DMZ -> estacoes
           (4, 5), (5, 6),                               # entre estacoes
           (4, 7), (5, 8), (6, 8), (6, 11),              # estacoes -> servidores
           (7, 8), (7, 10), (8, 9), (8, 11), (11, 9), (11, 10)]   # servidores / ativos
# custo de indisponibilidade por turno de cada host isolado
IMPORTANCIA = {1: 2, 2: 2, 3: 2, 4: 1, 5: 1, 6: 1, 7: 3, 8: 4, 9: 5, 10: 3, 11: 3}

ADJ = {i: [] for i in range(N)}
for a, b in ARESTAS:
    ADJ[a].append(b)
    ADJ[b].append(a)


def _bfs_dist(alvo):
    d = {alvo: 0}
    fila = [alvo]
    for u in fila:
        for v in ADJ[u]:
            if v not in d:
                d[v] = d[u] + 1
                fila.append(v)
    return d

DIST = {a: _bfs_dist(a) for a in ATIVOS}                 # distancia ate cada ativo
DIST_MIN = {h: min(DIST[a][h] for a in ATIVOS) for h in range(N)}

# ------------------------------------------------------------------ acoes
CUSTOS = {"esperar": 0, "investigar": 1, "isolar": 1, "liberar": 1, "restaurar": 1, "remendar": 4}
# Regra de negocio: ativos criticos nao podem ser isolados (tirar o ativo do ar = "fortaleza" trivial).
ACOES = [("esperar",)] + [(t, k) for t in ("investigar", "isolar", "liberar", "restaurar", "remendar")
                          for k in range(1, N) if not (t == "isolar" and k in ATIVOS)]
ACOES_SET = set(ACOES)


def acoes_validas(obs):
    cheio = sum(obs["isolado"]) >= Ambiente.MAX_ISOLADOS
    return [a for a in ACOES if CUSTOS[a[0]] <= obs["orcamento"] and not (a[0] == "isolar" and cheio)]

# ------------------------------------------------------------------ atacante
PERFIS = {
    #              prob. sucesso, prob. de gerar alerta, tentativas por turno
    "phishing":   dict(p=0.385, detecta=0.50, tentativas=1),
    "lateral":    dict(p=0.280, detecta=0.25, tentativas=1),
    "ransomware": dict(p=0.455, detecta=0.60, tentativas=1),
}


class Atacante:
    """A* multi-fonte: parte de todos os hosts comprometidos e nao isolados ate o ALVO.
    Custo de entrar num host = 1 (+1.5 se remendado). Hosts ja comprometidos custam 0."""

    def proximo_alvo(self, comp, isol, rem, alvo, entrada=None):
        dist = DIST[alvo]
        fontes = [c for c in range(N) if comp[c] and not isol[c]]
        aberta = [(dist[c], 0.0, c) for c in fontes]
        heapq.heapify(aberta)
        g = {c: 0.0 for c in fontes}
        pai = {}
        while aberta:
            _, gu, u = heapq.heappop(aberta)
            if gu > g.get(u, 1e9):
                continue
            if u == alvo:
                caminho = [u]
                while caminho[-1] in pai:
                    caminho.append(pai[caminho[-1]])
                caminho.reverse()
                for n in caminho:
                    if not comp[n]:
                        return n
                return None
            for v in ADJ[u]:
                if isol[v]:
                    continue
                if u == INTERNET and entrada is not None and v != entrada:
                    continue                       # so usa a sua porta de entrada
                custo = 0.0 if comp[v] else 1.0 + (1.5 if rem[v] else 0.0)
                if gu + custo < g.get(v, 1e9):
                    g[v] = gu + custo
                    pai[v] = u
                    heapq.heappush(aberta, (g[v] + dist[v], g[v], v))
        return None

# ------------------------------------------------------------------ ambiente
class Ambiente:
    T = 30               # turnos por partida
    ORCAMENTO = 24       # pontos de acao disponiveis na partida
    MAX_ISOLADOS = 2     # politica de continuidade: no maximo N hosts offline ao mesmo tempo
    FP = 0.04            # prob. de alerta falso por host por turno
    ATRASO = 0.5         # prob. de um alerta verdadeiro chegar 1 turno depois
    ACERTO_INV = 0.90    # investigar acha host comprometido
    FP_INV = 0.05        # investigar acusa host limpo
    REDUCAO_REM = 0.15   # multiplicador da prob. de invasao em host remendado
    PENA_PERDA = 100
    PESO_INDISP = 0.5
    ENTRADA_OCULTA = True   # True: o atacante entra por UMA porta (WEB/MAIL/VPN) sorteada e oculta

    def reset(self, seed=None, perfil=None, alvo=None, entrada=None):
        self.rng = random.Random(seed)
        self.perfil_nome = perfil or self.rng.choice(list(PERFIS))
        self.perfil = PERFIS[self.perfil_nome]
        self.alvo = alvo if alvo is not None else self.rng.choice(ATIVOS)   # OCULTO
        if entrada is None and self.ENTRADA_OCULTA:
            entrada = self.rng.choice([1, 2, 3])                              # OCULTA
        self.entrada = entrada
        self.atacante = Atacante()
        self.comp = [False] * N
        self.comp[INTERNET] = True
        self.isol = [False] * N
        self.rem = [False] * N
        self.turno = 0
        self.orcamento = self.ORCAMENTO
        self.gasto = 0
        self.score = 0.0
        self.investigado = {}          # host -> (turno, resultado)
        self.fila_alertas = []         # (turno_chegada, host)
        self.acum = [0.0] * N
        self.novos = [0] * N
        self.venceu = None
        return self._obs()

    def _alerta(self, host):
        atraso = 1 if self.rng.random() < self.ATRASO else 0
        self.fila_alertas.append((self.turno + atraso, host))

    def step(self, acao):
        self.turno += 1
        if (acao not in ACOES_SET or CUSTOS[acao[0]] > self.orcamento
                or (acao[0] == "isolar" and sum(self.isol) >= self.MAX_ISOLADOS)):
            acao = ("esperar",)
        self.orcamento -= CUSTOS[acao[0]]
        self.gasto += CUSTOS[acao[0]]
        tipo = acao[0]
        k = acao[1] if len(acao) > 1 else None
        if tipo == "investigar":
            p = self.ACERTO_INV if self.comp[k] else self.FP_INV
            self.investigado[k] = (self.turno, self.rng.random() < p)
        elif tipo == "isolar":
            self.isol[k] = True
        elif tipo == "liberar":          # reconecta, mas NAO limpa infeccao
            self.isol[k] = False
        elif tipo == "restaurar":
            self.comp[k] = False
            self.isol[k] = False
            self.investigado.pop(k, None)
        elif tipo == "remendar":
            self.rem[k] = True

        # atacante
        for _ in range(self.perfil["tentativas"]):
            alvo = self.atacante.proximo_alvo(self.comp, self.isol, self.rem, self.alvo, self.entrada)
            if alvo is None:
                break
            p = self.perfil["p"] * (self.REDUCAO_REM if self.rem[alvo] else 1.0)
            if self.rng.random() < p:
                self.comp[alvo] = True
            if self.rng.random() < self.perfil["detecta"]:
                self._alerta(alvo)
            if self.comp[self.alvo]:
                break

        # alertas falsos e entrega dos alertas (verdadeiros atrasados incluidos)
        for h in range(1, N):
            if self.rng.random() < self.FP:
                self.fila_alertas.append((self.turno, h))
        self.novos = [0] * N
        resto = []
        for t, h in self.fila_alertas:
            if t <= self.turno:
                self.novos[h] += 1
            else:
                resto.append((t, h))
        self.fila_alertas = resto
        self.acum = [0.6 * a + n for a, n in zip(self.acum, self.novos)]

        # recompensa
        indisp = self.PESO_INDISP * sum(IMPORTANCIA[h] for h in range(1, N) if self.isol[h])
        self.score -= indisp + CUSTOS[tipo]
        done = False
        if self.comp[self.alvo]:
            self.score -= self.PENA_PERDA
            self.venceu, done = False, True
        elif self.turno >= self.T:
            self.venceu, done = True, True
        return self._obs(), done, {"venceu": self.venceu, "score": self.score}

    def _obs(self):
        """O que o defensor PODE ver (nunca expoe self.comp nem self.alvo)."""
        return {"turno": self.turno, "orcamento": self.orcamento,
                "alertas": list(self.novos), "alertas_acum": list(self.acum),
                "isolado": list(self.isol), "remendado": list(self.rem),
                "investigado": dict(self.investigado)}

# ------------------------------------------------------------------ defensores
class Passivo:
    nome = "Passivo"
    def reset(self): pass
    def agir(self, obs): return ("esperar",)


class Aleatorio:
    nome = "Aleatorio"
    def __init__(self, seed=0): self.rng = random.Random(seed)
    def reset(self): pass
    def agir(self, obs): return self.rng.choice(acoes_validas(obs))


class PlanoEstatico:
    """Executa uma lista FIXA de acoes (isolar/remendar), uma por turno, IGNORANDO os alertas."""
    def __init__(self, nome, plano):
        self.nome, self.plano = nome, list(plano)
    def reset(self): pass
    def agir(self, o):
        for tipo, h in self.plano:
            feito = o["isolado"][h] if tipo == "isolar" else o["remendado"][h]
            if not feito and o["orcamento"] >= CUSTOS[tipo]:
                return (tipo, h)
        return ("esperar",)


class FSM:
    """Baseline reativa por prioridade:
    BLOQUEAR (alerta perto de um ativo -> isola o host alertado) > CONTER (restaura host positivo)
    > INVESTIGAR > LIBERAR (calmaria) > PROTEGER (remenda vizinhos de ativos) > ESPERAR."""
    nome = "FSM"
    VIGIA = [h for h in range(1, N) if DIST_MIN[h] <= 2]
    VIZINHOS = sorted({v for a in ATIVOS for v in ADJ[a] if v not in ATIVOS}, key=lambda h: -IMPORTANCIA[h])
    LIMIAR = 1.0
    CALMARIA = 5

    def __init__(self, log=False):
        self.log, self.estado = log, ""
        self.t_isolou = {}
    def reset(self): self.t_isolou = {}

    def agir(self, o):
        b, t, acum = o["orcamento"], o["turno"], o["alertas_acum"]
        ameaca = max(acum[h] for h in self.VIGIA)
        # 1. BLOQUEAR
        if ameaca >= self.LIMIAR and b >= CUSTOS["isolar"] and sum(o["isolado"]) < Ambiente.MAX_ISOLADOS:
            cand = [(acum[h], h) for h in self.VIGIA if h not in ATIVOS and not o["isolado"][h]
                    and acum[h] >= self.LIMIAR]
            if cand:
                h = max(cand)[1]
                self.t_isolou[h] = t
                return self._r("BLOQUEAR", ("isolar", h))
        # 2. CONTER
        for k, (_, pos) in sorted(o["investigado"].items()):
            if pos and b >= CUSTOS["restaurar"]:
                return self._r("CONTER", ("restaurar", k))
        # 3. INVESTIGAR
        cand = [(a, h) for h, a in enumerate(acum)
                if h > 0 and a >= self.LIMIAR
                and not (h in o["investigado"] and t - o["investigado"][h][0] < 3)]
        if cand and b >= CUSTOS["investigar"]:
            return self._r("INVESTIGAR", ("investigar", max(cand)[1]))
        # 4. LIBERAR
        if ameaca < 0.3 and b >= CUSTOS["liberar"]:
            for h, ti in list(self.t_isolou.items()):
                if o["isolado"][h] and t - ti >= self.CALMARIA:
                    return self._r("LIBERAR", ("liberar", h))
        # 5. PROTEGER
        for h in self.VIZINHOS:
            if not o["remendado"][h] and b >= CUSTOS["remendar"] + 6:
                return self._r("PROTEGER", ("remendar", h))
        return self._r("ESPERAR", ("esperar",))

    def _r(self, estado, acao):
        self.estado = estado
        return acao

# ------------------------------------------------------------------ avaliacao
def jogar(env, defensor, seed, perfil=None, alvo=None, log=False, entrada=None):
    obs = env.reset(seed, perfil, alvo, entrada)
    defensor.reset()
    done = False
    if log:
        ent = NOMES[env.entrada] if env.entrada else "todas"
        print(f"perfil={env.perfil_nome}  objetivo(oculto)={NOMES[env.alvo]}  entrada(oculta)={ent}")
    while not done:
        acao = defensor.agir(obs)
        obs, done, info = env.step(acao)
        if log:
            comp = [NOMES[i] for i in range(1, N) if env.comp[i]]
            est = f"[{defensor.estado}] " if hasattr(defensor, "estado") else ""
            al = {NOMES[h]: n for h, n in enumerate(obs["alertas"]) if n}
            print(f"t={env.turno:>2} {est}{acao}  alertas={al}  comprometidos(oculto)={comp}  orc={env.orcamento}")
    return {"venceu": info["venceu"], "turnos": env.turno, "score": info["score"],
            "comprometidos": sum(env.comp[1:]), "gasto": env.gasto,
            "perfil": env.perfil_nome, "alvo": env.alvo, "entrada": env.entrada}


def avaliar(env, defensor, seeds):
    """(% defendido, score medio) sobre as sementes (perfil e objetivo sorteados pela semente)."""
    rs = [jogar(env, defensor, s) for s in seeds]
    return 100 * sum(r["venceu"] for r in rs) / len(rs), st.mean(r["score"] for r in rs)


def melhor_plano_estatico(env, seeds, passo_min=0.5):
    """Busca gulosa do MELHOR plano fixo (isolar/remendar) dentro das regras e do orcamento.
    E a referencia 'estatica otimizada' que um defensor adaptativo precisa superar."""
    hosts = [h for h in range(1, N)]
    plano, custo = [], 0
    atual = avaliar(env, PlanoEstatico("x", plano), seeds)[1]
    while True:
        melhor = None
        for tipo in ("isolar", "remendar"):
            for h in hosts:
                if (tipo, h) in plano or (tipo == "isolar" and h in ATIVOS):
                    continue
                if tipo == "isolar" and sum(1 for t, _ in plano if t == "isolar") >= env.MAX_ISOLADOS:
                    continue
                if custo + CUSTOS[tipo] > env.ORCAMENTO:
                    continue
                s = avaliar(env, PlanoEstatico("x", plano + [(tipo, h)]), seeds)[1]
                if melhor is None or s > melhor[0]:
                    melhor = (s, tipo, h)
        if melhor is None or melhor[0] < atual + passo_min:
            break
        atual = melhor[0]
        plano.append((melhor[1], melhor[2]))
        custo += CUSTOS[melhor[1]]
    return plano


# Planos FIXOS de referencia (ignoram alertas), achados por busca exaustiva de pares de
# isolamento + remendos gulosos (120 sementes de treino) e validados em 800 sementes novas.
# Valem para ENTRADA_OCULTA = True (padrao).
PLANO_ESTATICO_FORTE = [("isolar", 5), ("isolar", 6), ("remendar", 7), ("remendar", 4),
                        ("remendar", 10), ("remendar", 8), ("remendar", 11)]
PLANO_ESTATICO_BARATO = [("isolar", 4), ("isolar", 5)]    # mais barato, mas fragil se a porta nao for oculta


def estatisticas(rs):
    """(% defendido, IC95% Wilson, score medio, desvio padrao do score)."""
    n = len(rs); k = sum(r["venceu"] for r in rs); p = k / n; z = 1.96
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    meia = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    sc = [r["score"] for r in rs]
    return 100 * p, 100 * (centro - meia), 100 * (centro + meia), st.mean(sc), st.pstdev(sc)


def _linha(nome, rs):
    p, lo, hi, m, dp = estatisticas(rs)
    print(f"{nome:<16}{p:>6.1f} [{lo:4.1f},{hi:5.1f}]{m:>9.1f} +-{dp:>5.1f}"
          f"{st.mean(r['turnos'] for r in rs):>8.1f}{st.mean(r['comprometidos'] for r in rs):>9.2f}"
          f"{st.mean(r['gasto'] for r in rs):>7.1f}")


def bench(n=600, extras=()):
    env = Ambiente()
    defs = [Passivo(), Aleatorio(), FSM(),
            PlanoEstatico("Estatico barato", PLANO_ESTATICO_BARATO),
            PlanoEstatico("Estatico forte", PLANO_ESTATICO_FORTE), *extras]
    seeds = range(n)
    modo = "entrada OCULTA" if Ambiente.ENTRADA_OCULTA else "entrada livre"
    print(f"\n== {n} partidas ({modo}; perfil, objetivo e entrada sorteados pela semente) ==")
    print(f"{'Defensor':<16}{'Defesa% [IC95%]':>20}{'Score (media +-dp)':>19}{'Turnos':>8}{'Comprom.':>9}{'Gasto':>7}")
    for d in defs:
        _linha(d.nome, [jogar(env, d, s) for s in seeds])
    print("\nScore = -custo das acoes - indisponibilidade (hosts isolados) - 100 se o ativo-objetivo cair.")
    print("Estatico = plano FIXO (ignora alertas). Um defensor adaptativo so se justifica se superar o MELHOR deles.")


if __name__ == "__main__":
    a = sys.argv[1:] or ["bench"]
    if a[0] == "demo":
        perfil = a[1] if len(a) > 1 else "phishing"
        seed = int(a[2]) if len(a) > 2 else 1
        r = jogar(Ambiente(), FSM(), seed, perfil, log=True)
        print("\nResultado:", "DEFENDEU" if r["venceu"] else "PERDEU", r)
    else:
        bench(int(a[1]) if len(a) > 1 else 600)
