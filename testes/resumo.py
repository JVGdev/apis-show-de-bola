#!/usr/bin/env python3
"""Consolida os resultados gerados por testes/run.sh.

Lê testes/resultados/<api>_<N>rep/<usuarios>/{results.jtl,stats.csv} e gera:
  resultados/resumo.csv            uma linha por API e nível de usuários
  resultados/resumo_operacoes.csv  tempo médio de cada operação do CRUD
  resultados/graficos/*.png        gráficos (se o matplotlib estiver instalado)

CPU em % de um núcleo (cada réplica é limitada a 1 CPU, então 3 réplicas = até 300%).
Memória é o pico da soma das réplicas da API.
"""
import csv
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

RESULTADOS = Path(__file__).resolve().parent / "resultados"
UNIDADES_MB = {"B": 1 / 1024**2, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
COLUNAS = ["serie", "api", "replicas", "usuarios", "requisicoes", "tempo_medio_ms", "p95_ms",
           "throughput_rps", "erros_pct", "cpu_api_pct", "mem_api_mb", "cpu_gateway_pct",
           "cpu_postgres_pct"]


def ler_jtl(path):
    """Tempo de resposta, throughput e erros a partir do CSV de resultados do JMeter."""
    with open(path, newline="") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        return None, {}
    tempos = sorted(int(l["elapsed"]) for l in linhas)
    inicio = min(int(l["timeStamp"]) for l in linhas)
    fim = max(int(l["timeStamp"]) + int(l["elapsed"]) for l in linhas)
    erros = sum(l["success"] != "true" for l in linhas)
    por_operacao = defaultdict(list)
    for l in linhas:
        por_operacao[l["label"]].append(int(l["elapsed"]))
    geral = {
        "requisicoes": len(linhas),
        "tempo_medio_ms": mean(tempos),
        "p95_ms": tempos[int(0.95 * (len(tempos) - 1))],
        "throughput_rps": len(linhas) / max((fim - inicio) / 1000, 0.001),
        "erros_pct": 100 * erros / len(linhas),
    }
    return geral, {op: mean(v) for op, v in por_operacao.items()}


def mem_mb(texto):
    """'123.4MiB / 512MiB' -> 123.4"""
    m = re.match(r"([\d.]+)\s*([KMG]?i?B)", texto.split("/")[0].strip())
    return float(m[1]) * UNIDADES_MB.get(m[2], 1) if m else 0.0


def ler_stats(path, api):
    """CPU média e pico de memória das réplicas da API, do gateway e do PostgreSQL."""
    if not path.exists():
        return {}
    amostras = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))  # ts -> grupo -> [cpu, mem]
    with open(path) as f:
        for linha in f:
            partes = linha.strip().split(";")
            if len(partes) != 4:
                continue
            ts, nome, cpu, mem = partes
            if f"-api-{api}-" in nome:
                grupo = "api"
            elif "-gateway-" in nome:
                grupo = "gateway"
            elif "-postgres-" in nome:
                grupo = "postgres"
            else:
                continue
            try:
                amostras[ts][grupo][0] += float(cpu.rstrip("%"))
            except ValueError:
                pass
            amostras[ts][grupo][1] += mem_mb(mem)
    if not amostras:
        return {}
    valores = list(amostras.values())
    return {
        "cpu_api_pct": mean(a["api"][0] for a in valores),
        "mem_api_mb": max(a["api"][1] for a in valores),
        "cpu_gateway_pct": mean(a["gateway"][0] for a in valores),
        "cpu_postgres_pct": mean(a["postgres"][0] for a in valores),
    }


def escrever_csv(path, linhas, colunas):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas, restval="", extrasaction="ignore")
        w.writeheader()
        for l in linhas:
            w.writerow({k: round(v, 1) if isinstance(v, float) else v for k, v in l.items()})


def imprimir_tabela(linhas):
    cab = ["série", "usuários", "req", "médio ms", "p95 ms", "req/s", "erros %",
           "CPU API %", "mem API MB", "CPU gw %", "CPU pg %"]
    chaves = ["serie", "usuarios", "requisicoes", "tempo_medio_ms", "p95_ms", "throughput_rps",
              "erros_pct", "cpu_api_pct", "mem_api_mb", "cpu_gateway_pct", "cpu_postgres_pct"]
    fmt = lambda v: f"{v:.1f}" if isinstance(v, float) else str(v)
    tabela = [cab] + [[fmt(l.get(k, "")) for k in chaves] for l in linhas]
    larguras = [max(len(r[i]) for r in tabela) for i in range(len(cab))]
    for i, r in enumerate(tabela):
        print("  ".join(c.rjust(w) for c, w in zip(r, larguras)))
        if i == 0:
            print("  ".join("-" * w for w in larguras))


# Cor fixa por API (a cor segue a API, nunca a posição na legenda); marcador
# diferente por API para o gráfico funcionar também impresso em preto e branco.
ESTILO = {
    "python": ("#257de0", "o", "Python (FastAPI)"),
    "spring": ("#f47230", "s", "Java (Spring Boot)"),
    "fortran": ("#00b894", "^", "Fortran (FastCGI)"),
}


def graficos(linhas):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import NullLocator, ScalarFormatter
    except ImportError:
        print("\nmatplotlib não instalado: gráficos não gerados (pip install --user matplotlib)")
        return

    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": "#191919",
        "xtick.color": "#666666", "ytick.color": "#666666", "text.color": "#191919",
        "axes.spines.top": False, "axes.spines.right": False,
    })
    pasta = RESULTADOS / "graficos"
    pasta.mkdir(exist_ok=True)
    series = sorted({(l["api"], l["replicas"]) for l in linhas})
    max_rep = {api: max(r for a, r in series if a == api) for api, _ in series}
    niveis = sorted({l["usuarios"] for l in linhas})
    metricas = [
        ("throughput_rps", "Throughput (req/s)", "throughput.png"),
        ("tempo_medio_ms", "Tempo médio de resposta (ms)", "tempo_medio.png"),
        ("erros_pct", "Requisições com erro (%)", "erros.png"),
        ("cpu_api_pct", "CPU das réplicas (% de 1 núcleo)", "cpu.png"),
        ("mem_api_mb", "Memória das réplicas (MB)", "memoria.png"),
    ]
    for chave, titulo, arquivo in metricas:
        fig, ax = plt.subplots(figsize=(5, 3.2), dpi=200)
        finais = []  # último ponto de cada série, para o rótulo direto
        for api, rep in series:
            pts = sorted((l["usuarios"], l[chave]) for l in linhas
                         if (l["api"], l["replicas"]) == (api, rep) and chave in l)
            if not pts:
                continue
            cor, marcador, nome = ESTILO.get(api, ("#666666", "o", api))
            curto = nome.split(" ")[0]
            if len({r for a, r in series if a == api}) > 1:
                nome, curto = f"{nome} – {rep} rép.", f"{curto} {rep}r"
            xs, ys = zip(*pts)
            ax.plot(xs, ys, color=cor, marker=marcador, markersize=5, linewidth=1.5,
                    linestyle="-" if rep == max_rep[api] else "--", label=nome)
            finais.append((xs[-1], ys[-1], curto))
        ax.set_xscale("log")
        ax.set_xticks(niveis)
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xlabel("Usuários simultâneos")
        ax.set_ylabel(titulo)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
        # Legenda acima do gráfico: dentro dele, acaba cobrindo alguma linha.
        ax.legend(frameon=False, fontsize=8, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
        fig.tight_layout()
        # Rótulos no fim das linhas, afastados verticalmente quando as linhas terminam juntas.
        fig.canvas.draw()
        px_por_pt = fig.dpi / 72
        ultimo = None
        for x, y, texto in sorted(finais, key=lambda f: f[1]):
            py = ax.transData.transform((x, y))[1]
            alvo = py if ultimo is None else max(py, ultimo + 10 * px_por_pt)
            ultimo = alvo
            ax.annotate(texto, (x, y), xytext=(7, (alvo - py) / px_por_pt),
                        textcoords="offset points", va="center", fontsize=8, color="#191919")
        fig.savefig(pasta / arquivo, bbox_inches="tight", pad_inches=0.05)
        plt.close(fig)
    print(f"\ngráficos em {pasta}")


def main():
    linhas, operacoes = [], []
    for serie in sorted(p for p in RESULTADOS.glob("*_*rep") if p.is_dir()):
        api, rep = serie.name.rsplit("_", 1)
        niveis = sorted((p for p in serie.iterdir() if p.is_dir() and p.name.isdigit()),
                        key=lambda p: int(p.name))
        for nivel in niveis:
            jtl = nivel / "results.jtl"
            if not jtl.exists():
                continue
            geral, por_operacao = ler_jtl(jtl)
            if geral is None:
                continue
            base = {"serie": serie.name, "api": api, "replicas": int(rep[:-3]),
                    "usuarios": int(nivel.name)}
            linhas.append({**base, **geral, **ler_stats(nivel / "stats.csv", api)})
            operacoes += [{**base, "operacao": op, "tempo_medio_ms": t}
                          for op, t in sorted(por_operacao.items())]
    if not linhas:
        print(f"nenhum resultado em {RESULTADOS} (rode testes/run.sh antes)")
        return
    escrever_csv(RESULTADOS / "resumo.csv", linhas, COLUNAS)
    escrever_csv(RESULTADOS / "resumo_operacoes.csv", operacoes,
                 ["serie", "api", "replicas", "usuarios", "operacao", "tempo_medio_ms"])
    imprimir_tabela(linhas)
    graficos(linhas)


if __name__ == "__main__":
    main()
