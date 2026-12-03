#!/usr/bin/env python3
"""Gráficos complementares dos testes (rodar depois de testes/resumo.py).

Lê resultados/resumo.csv, resultados/resumo_operacoes.csv,
resultados/resumo_fortran_1worker.csv (rodada da Fortran com WORKERS=1) e,
para os gráficos 7 a 9, os results.jtl/stats.csv brutos. Gera em
resultados/graficos/:

   1  tempo_por_operacao.png   tempo médio de cada operação do CRUD (10 e 100 usuários)
   2  fortran_workers.png      Fortran com 1 e 4 processos por réplica
   3  cpu_componentes.png      CPU das réplicas da API, do PostgreSQL e do gateway
   4  eficiencia.png           req/s por núcleo de CPU e por MB de memória
   5  tempo_medio_p95.png      tempo médio e p95 de cada API
   6  lei_little.png           tempo médio medido x previsto pela Lei de Little (N/X)
   7  distribuicao_tempos.png  distribuição acumulada dos tempos de resposta
   8  serie_temporal.png       throughput e tempo médio a cada segundo do teste
   9  cpu_por_replica.png      CPU de cada réplica (balanceamento do Round Robin)
  10  cpu_gateway.png          CPU do gateway em função do throughput
"""
import csv
from collections import defaultdict
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, NullLocator

from resumo import ESTILO, RESULTADOS

PASTA = RESULTADOS / "graficos"
APIS = ["python", "spring", "fortran"]  # ordem fixa: cor e posição seguem a API
REPLICAS = 3
NIVEL = 100  # nível usado nos gráficos que leem os dados brutos (7 e 8)
TINTA, TINTA_2, GRADE, EIXO = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
CINZA_PG, CINZA_GW = "#5c5c5c", "#b3b3b3"
OPERACOES = [("POST /users", "POST"), ("GET /users/{id}", "GET por id"),
             ("PUT /users/{id}", "PUT"), ("GET /users", "GET lista"),
             ("DELETE /users/{id}", "DELETE")]
NUM = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))  # vírgula decimal


def cor(api):
    return ESTILO[api][0]


def nome(api):
    return ESTILO[api][2]


def curto(api):
    return ESTILO[api][2].split(" ")[0]


def ler_csv(arquivo):
    with open(RESULTADOS / arquivo, newline="") as f:
        linhas = list(csv.DictReader(f))
    for l in linhas:
        for k, v in l.items():
            try:
                l[k] = float(v)
            except ValueError:
                pass
        l["usuarios"] = int(l["usuarios"])
    return [l for l in linhas if l["replicas"] == REPLICAS]


def por_api(linhas, api):
    return sorted((l for l in linhas if l["api"] == api), key=lambda l: l["usuarios"])


def ler_jtl(api, nivel):
    """[(início em ms, tempo de resposta em ms)] de cada requisição."""
    path = RESULTADOS / f"{api}_{REPLICAS}rep" / str(nivel) / "results.jtl"
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return [(int(l["timeStamp"]), int(l["elapsed"])) for l in csv.DictReader(f)]


def cpu_replicas(api, nivel):
    """CPU média de cada réplica da API: {número da réplica: %}."""
    path = RESULTADOS / f"{api}_{REPLICAS}rep" / str(nivel) / "stats.csv"
    amostras = defaultdict(list)
    if path.exists():
        for linha in path.read_text().splitlines():
            partes = linha.split(";")
            if len(partes) == 4 and f"-api-{api}-" in partes[1]:
                try:
                    amostras[int(partes[1].rsplit("-", 1)[1])].append(float(partes[2].rstrip("%")))
                except ValueError:
                    pass
    return {r: mean(v) for r, v in sorted(amostras.items())}


def eixo_usuarios(ax, niveis):
    ax.set_xscale("log")
    ax.set_xticks(niveis)
    ax.xaxis.set_major_formatter(NUM)
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("Usuários simultâneos")


def grade(ax, eixo="y"):
    ax.grid(axis=eixo, color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)


def rotulos_finais(fig, ax, finais, dx=7):
    """Rótulos no fim das linhas, afastados verticalmente quando terminam juntos.
    Chamar depois do tight_layout, com os limites dos eixos já definidos."""
    fig.canvas.draw()
    px_por_pt = fig.dpi / 72
    ultimo = None
    for x, y, texto in sorted(finais, key=lambda f: f[1]):
        py = ax.transData.transform((x, y))[1]
        alvo = py if ultimo is None else max(py, ultimo + 10 * px_por_pt)
        ultimo = alvo
        ax.annotate(texto, (x, y), xytext=(dx, (alvo - py) / px_por_pt),
                    textcoords="offset points", va="center", fontsize=8, color=TINTA)


def legenda_topo(fig, handles=None, ncol=3):
    handles = handles or [Line2D([], [], color=cor(a), marker=ESTILO[a][1], markersize=5,
                                 linewidth=1.5, label=nome(a)) for a in APIS]
    fig.legend(handles=handles, ncol=ncol, frameon=False, fontsize=8, loc="upper center",
               bbox_to_anchor=(0.5, 1.0))


def salvar(fig, arquivo):
    fig.savefig(PASTA / arquivo, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(f"  {arquivo}")


# 1 ---------------------------------------------------------------------------
def tempo_por_operacao(ops):
    t = {(l["api"], l["usuarios"], l["operacao"]): l["tempo_medio_ms"] for l in ops}
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), dpi=200)
    slot = 0.26
    for ax, nivel in zip(axes, [10, 100]):
        maior = (0, 0, "")
        for i, api in enumerate(APIS):
            xs = [j + (i - 1) * slot for j in range(len(OPERACOES))]
            ys = [t.get((api, nivel, op), 0) for op, _ in OPERACOES]
            ax.bar(xs, ys, width=slot - 0.03, color=cor(api), label=nome(api))
            maior = max(maior, max(zip(ys, xs, [api] * len(xs))))
        y, x, api = maior
        ax.annotate(f"{y:.0f} ms", (x, y), xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8, color=TINTA)
        ax.set_xticks(range(len(OPERACOES)), [r for _, r in OPERACOES])
        ax.tick_params(axis="x", length=0)
        ax.yaxis.set_major_formatter(NUM)
        ax.set_ylabel("Tempo médio (ms)")
        ax.set_title(f"{nivel} usuários simultâneos", loc="left", fontsize=9)
        grade(ax)
    axes[0].legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    salvar(fig, "tempo_por_operacao.png")


# 2 ---------------------------------------------------------------------------
def fortran_workers(resumo, antigo):
    series = [(por_api(resumo, "fortran"), "-", cor("fortran"), "4 processos por réplica", "4 proc."),
              (por_api(antigo, "fortran"), "--", "white", "1 processo por réplica", "1 proc.")]
    niveis = [l["usuarios"] for l in series[0][0]]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), dpi=200)
    metricas = [("throughput_rps", "Throughput (req/s)"), ("tempo_medio_ms", "Tempo médio (ms)")]
    finais_por_ax = []
    for ax, (chave, titulo) in zip(axes, metricas):
        finais = []
        for linhas, estilo, preenchimento, rotulo, rot_curto in series:
            xs = [l["usuarios"] for l in linhas]
            ys = [l[chave] for l in linhas]
            ax.plot(xs, ys, color=cor("fortran"), linestyle=estilo, linewidth=1.5, marker="^",
                    markersize=5, markerfacecolor=preenchimento, label=rotulo)
            finais.append((xs[-1], ys[-1], rot_curto))
        eixo_usuarios(ax, niveis)
        ax.yaxis.set_major_formatter(NUM)
        ax.set_ylabel(titulo)
        ax.set_ylim(bottom=0)
        grade(ax)
        ax.legend(frameon=False, fontsize=8, loc="upper left" if chave.startswith("tempo") else "center right")
        finais_por_ax.append(finais)
    fig.tight_layout(w_pad=4)
    for ax, finais in zip(axes, finais_por_ax):
        rotulos_finais(fig, ax, finais)
    salvar(fig, "fortran_workers.png")


# 3 ---------------------------------------------------------------------------
def cpu_componentes(resumo):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), dpi=200, sharey=True)
    for ax, api in zip(axes, APIS):
        linhas = por_api(resumo, api)
        xs = range(len(linhas))
        base = np.zeros(len(linhas))
        for chave, c in [("cpu_api_pct", cor(api)), ("cpu_postgres_pct", CINZA_PG),
                         ("cpu_gateway_pct", CINZA_GW)]:
            ys = np.array([l[chave] for l in linhas])
            ax.bar(xs, ys, bottom=base, width=0.7, color=c, edgecolor="white", linewidth=0.8)
            base += ys
        ax.set_xticks(xs, [str(l["usuarios"]) for l in linhas])
        ax.tick_params(axis="x", length=0)
        ax.set_xlabel("Usuários simultâneos")
        ax.set_title(nome(api), loc="left", fontsize=9)
        grade(ax)
    axes[0].set_ylabel("CPU média (% de 1 núcleo)")
    handles = [Patch(color=cor(a), label=f"Réplicas – {curto(a)}") for a in APIS]
    handles += [Patch(color=CINZA_PG, label="PostgreSQL"), Patch(color=CINZA_GW, label="Gateway")]
    legenda_topo(fig, handles, ncol=5)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    salvar(fig, "cpu_componentes.png")


# 4 ---------------------------------------------------------------------------
def eficiencia(resumo):
    metricas = [
        (lambda l: l["throughput_rps"] / ((l["cpu_api_pct"] + l["cpu_postgres_pct"]
                                           + l["cpu_gateway_pct"]) / 100),
         "Req/s por núcleo de CPU\n(réplicas + PostgreSQL + gateway)", False),
        (lambda l: l["throughput_rps"] / l["mem_api_mb"],
         "Req/s por MB de memória\n(réplicas da API, escala log.)", True),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), dpi=200)
    niveis = [l["usuarios"] for l in por_api(resumo, APIS[0])]
    finais_por_ax = []
    for ax, (f, titulo, log) in zip(axes, metricas):
        finais = []
        for api in APIS:
            linhas = por_api(resumo, api)
            xs, ys = [l["usuarios"] for l in linhas], [f(l) for l in linhas]
            ax.plot(xs, ys, color=cor(api), marker=ESTILO[api][1], markersize=5, linewidth=1.5,
                    label=nome(api))
            finais.append((xs[-1], ys[-1], curto(api)))
        eixo_usuarios(ax, niveis)
        if log:
            ax.set_yscale("log")
        else:
            ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(NUM)
        ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
        ax.set_ylabel(titulo)
        grade(ax)
        finais_por_ax.append(finais)
    legenda_topo(fig)
    fig.tight_layout(rect=(0, 0, 1, 0.92), w_pad=4)
    for ax, finais in zip(axes, finais_por_ax):
        rotulos_finais(fig, ax, finais)
    salvar(fig, "eficiencia.png")


# 5 ---------------------------------------------------------------------------
def tempo_medio_p95(resumo):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), dpi=200, sharey=True)
    finais_por_ax = []
    for ax, api in zip(axes, APIS):
        linhas = por_api(resumo, api)
        xs = [l["usuarios"] for l in linhas]
        finais = []
        for chave, estilo, preench, rotulo in [("tempo_medio_ms", "-", cor(api), "médio"),
                                               ("p95_ms", "--", "white", "p95")]:
            ys = [l[chave] for l in linhas]
            ax.plot(xs, ys, color=cor(api), linestyle=estilo, marker=ESTILO[api][1], markersize=5,
                    markerfacecolor=preench, linewidth=1.5)
            finais.append((xs[-1], ys[-1], rotulo))
        eixo_usuarios(ax, xs)
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(NUM)
        ax.set_title(nome(api), loc="left", fontsize=9)
        grade(ax)
        finais_por_ax.append(finais)
    axes[0].set_ylabel("Tempo de resposta (ms, escala log.)")
    handles = [Line2D([], [], color=TINTA_2, linestyle="-", marker="o", markersize=5, label="Tempo médio"),
               Line2D([], [], color=TINTA_2, linestyle="--", marker="o", markersize=5,
                      markerfacecolor="white", label="p95")]
    axes[0].legend(handles=handles, frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout(w_pad=4)
    for ax, finais in zip(axes, finais_por_ax):
        rotulos_finais(fig, ax, finais)
    salvar(fig, "tempo_medio_p95.png")


# 6 ---------------------------------------------------------------------------
def lei_little(resumo):
    fig, ax = plt.subplots(figsize=(5, 3.4), dpi=200)
    todos = []
    for api in APIS:
        linhas = por_api(resumo, api)
        xs = [1000 * l["usuarios"] / l["throughput_rps"] for l in linhas]  # N/X em ms
        ys = [l["tempo_medio_ms"] for l in linhas]
        todos += xs + ys
        ax.plot(xs, ys, linestyle="none", marker=ESTILO[api][1], markersize=6, color=cor(api),
                markeredgecolor="white", markeredgewidth=0.8, label=nome(api))
    lim = (min(todos) / 1.5, max(todos) * 1.5)
    ax.plot(lim, lim, color=EIXO, linewidth=1, zorder=0)
    ax.annotate("medido = N/X", (lim[1] / 2.2, lim[1] / 2.2), xytext=(-6, 4),
                textcoords="offset points", ha="right", fontsize=8, color=TINTA_2, rotation=0)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    for eixo in (ax.xaxis, ax.yaxis):
        eixo.set_major_formatter(NUM)
        eixo.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_xlabel("Previsto pela Lei de Little, N/X (ms)")
    ax.set_ylabel("Tempo médio medido (ms)")
    grade(ax, "both")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    salvar(fig, "lei_little.png")


# 7 ---------------------------------------------------------------------------
def distribuicao_tempos(jtls):
    fig, ax = plt.subplots(figsize=(5, 3.2), dpi=200)
    pcts = np.linspace(0, 100, 1001)
    for api in APIS:
        tempos = np.array([e for _, e in jtls[api]])
        if not len(tempos):
            continue
        xs = np.percentile(tempos, pcts)
        ax.plot(np.maximum(xs, 0.5), pcts, color=cor(api), linewidth=1.8, label=nome(api))
        # rótulo onde a curva não cruza as outras: à esquerda (Python, Fortran) ou à direita (Spring)
        pct, lado = {"python": (30, -1), "fortran": (88, -1), "spring": (50, 1)}[api]
        ax.annotate(curto(api), (max(np.percentile(tempos, pct), 0.5), pct), xytext=(5 * lado, 0),
                    textcoords="offset points", ha="left" if lado > 0 else "right", va="center",
                    fontsize=8, color=TINTA)
    ax.axhline(95, color=EIXO, linewidth=0.8, zorder=0)
    ax.annotate("p95", (0, 95), xycoords=("axes fraction", "data"), xytext=(3, 3),
                textcoords="offset points", ha="left", va="bottom", fontsize=8, color=TINTA_2)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(NUM)
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_ylim(0, 100)
    ax.set_xlabel(f"Tempo de resposta (ms, escala log.) – {NIVEL} usuários")
    ax.set_ylabel("Requisições concluídas (%)")
    grade(ax, "both")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    salvar(fig, "distribuicao_tempos.png")


# 8 ---------------------------------------------------------------------------
def serie_temporal(jtls, ramp=10, duracao=60):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), dpi=200, sharex=True)
    finais = [[], []]
    for api in APIS:
        reqs = jtls[api]
        if not reqs:
            continue
        t0 = min(ts for ts, _ in reqs)
        contagem, soma = defaultdict(int), defaultdict(int)
        for ts, e in reqs:
            s = (ts + e - t0) // 1000  # segundo em que a requisição terminou
            contagem[s] += 1
            soma[s] += e
        segundos = [s for s in sorted(contagem) if s < duracao]  # depois disso, só sobras
        xs = [s + 0.5 for s in segundos]
        series = [[contagem[s] for s in segundos], [soma[s] / contagem[s] for s in segundos]]
        for i, (ax, ys) in enumerate(zip(axes, series)):
            ax.plot(xs, ys, color=cor(api), linewidth=1.2, label=nome(api))
            finais[i].append((xs[-1], ys[-1], curto(api)))
    for ax, titulo in zip(axes, ["Throughput (req/s)", "Tempo médio (ms, escala log.)"]):
        ax.axvspan(0, ramp, color="#f3f3f3", zorder=0, linewidth=0)
        ax.annotate("ramp-up", (ramp / 2, 0), xycoords=("data", "axes fraction"), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8, color=TINTA_2)
        ax.set_xlim(left=0)
        ax.set_xlabel(f"Tempo de teste (s) – {NIVEL} usuários")
        ax.set_ylabel(titulo)
        ax.yaxis.set_major_formatter(NUM)
        grade(ax)
    axes[0].set_ylim(bottom=0)
    axes[1].set_yscale("log")
    axes[1].yaxis.set_major_formatter(NUM)
    axes[1].yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    legenda_topo(fig, [Line2D([], [], color=cor(a), linewidth=1.5, label=nome(a)) for a in APIS])
    fig.tight_layout(rect=(0, 0, 1, 0.92), w_pad=4)
    for ax, f in zip(axes, finais):
        rotulos_finais(fig, ax, f, dx=4)
    salvar(fig, "serie_temporal.png")


# 9 ---------------------------------------------------------------------------
def cpu_por_replica(niveis=(10, 100, 800)):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), dpi=200, sharey=True)
    slot = 0.28
    for ax, nivel in zip(axes, niveis):
        ticks, rotulos = [], []
        for i, api in enumerate(APIS):
            cpu = cpu_replicas(api, nivel)
            n = len(cpu)
            xs = [i + (j - (n - 1) / 2) * slot for j in range(n)]
            ax.bar(xs, list(cpu.values()), width=slot - 0.04, color=cor(api))
            ticks += xs
            rotulos += [str(r) for r in cpu]
            ax.annotate(curto(api), (i, 0), xycoords=("data", "axes fraction"), xytext=(0, -20),
                        textcoords="offset points", ha="center", va="top", fontsize=9, color=TINTA)
        ax.axhline(100, color=EIXO, linewidth=0.8, zorder=0)
        ax.annotate("limite de 1 CPU", (1, 100), xycoords=("axes fraction", "data"),
                    xytext=(0, 3), textcoords="offset points", ha="right", va="bottom",
                    fontsize=8, color=TINTA_2)
        ax.set_xticks(ticks, rotulos, fontsize=7)
        ax.tick_params(axis="x", length=0)
        ax.set_ylim(0, 112)
        ax.set_title(f"{nivel} usuários simultâneos", loc="left", fontsize=9)
        grade(ax)
    axes[0].set_ylabel("CPU média por réplica (%)")
    fig.tight_layout()
    salvar(fig, "cpu_por_replica.png")


# 10 --------------------------------------------------------------------------
def cpu_gateway(resumo):
    fig, ax = plt.subplots(figsize=(5, 3.2), dpi=200)
    xs_todos, ys_todos = [], []
    for api in APIS:
        linhas = por_api(resumo, api)
        xs = [l["throughput_rps"] for l in linhas]
        ys = [l["cpu_gateway_pct"] for l in linhas]
        xs_todos += xs
        ys_todos += ys
        ax.plot(xs, ys, linestyle="none", marker=ESTILO[api][1], markersize=6, color=cor(api),
                markeredgecolor="white", markeredgewidth=0.8, label=nome(api))
    x, y = np.array(xs_todos), np.array(ys_todos)
    inclinacao = (x @ y) / (x @ x)  # reta pela origem (mínimos quadrados)
    xmax = x.max() * 1.08
    ax.plot([0, xmax], [0, inclinacao * xmax], color=EIXO, linewidth=1, zorder=0)
    ax.annotate(f"≈ {inclinacao * 1000:.0f}% de 1 núcleo\na cada 1000 req/s".replace(".", ","),
                (500, inclinacao * 500), xytext=(-4, 8), textcoords="offset points",
                ha="right", va="bottom", fontsize=8, color=TINTA_2)
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, max(y.max(), inclinacao * xmax) * 1.15)
    ax.xaxis.set_major_formatter(NUM)
    ax.yaxis.set_major_formatter(NUM)
    ax.set_xlabel("Throughput (req/s)")
    ax.set_ylabel("CPU do gateway (% de 1 núcleo)")
    grade(ax, "both")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    salvar(fig, "cpu_gateway.png")


def main():
    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": EIXO, "axes.labelcolor": TINTA,
        "xtick.color": TINTA_2, "ytick.color": TINTA_2, "text.color": TINTA,
        "axes.spines.top": False, "axes.spines.right": False,
    })
    PASTA.mkdir(exist_ok=True)
    resumo = ler_csv("resumo.csv")
    print(f"gráficos em {PASTA}")
    tempo_por_operacao(ler_csv("resumo_operacoes.csv"))
    if (RESULTADOS / "resumo_fortran_1worker.csv").exists():
        fortran_workers(resumo, ler_csv("resumo_fortran_1worker.csv"))
    cpu_componentes(resumo)
    eficiencia(resumo)
    tempo_medio_p95(resumo)
    lei_little(resumo)
    jtls = {api: ler_jtl(api, NIVEL) for api in APIS}
    distribuicao_tempos(jtls)
    serie_temporal(jtls)
    cpu_por_replica()
    cpu_gateway(resumo)


if __name__ == "__main__":
    main()
