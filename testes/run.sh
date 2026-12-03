#!/usr/bin/env bash
# Testes de carga e estresse de uma API, sempre passando pelo gateway.
#
# Uso:  ./testes/run.sh <python|spring|fortran> [usuários simultâneos...]
#   ex: ./testes/run.sh python 10 50 100 200 400 800
#
# Para cada nível de usuários roda o testes/crud.jmx no JMeter por DURATION
# segundos e, em paralelo, coleta CPU e memória dos contêineres (docker stats).
# Antes há um aquecimento de WARMUP segundos que não entra nos resultados
# (a JVM do Spring, por exemplo, fica mais rápida depois de aquecida).
#
# Variáveis: DURATION=60 RAMP=10 WARMUP=30 COOLDOWN=10 GATEWAY=localhost:8080
#
# Resultados em testes/resultados/<api>_<réplicas>rep/<usuários>/:
#   results.jtl  cada requisição feita (formato CSV do JMeter)
#   stats.csv    amostras de CPU/memória: timestamp;contêiner;cpu;memória
#   relatorio/   relatório HTML do JMeter (abrir relatorio/index.html)
# Depois de rodar as APIs: python3 testes/resumo.py
set -euo pipefail
cd "$(dirname "$0")/.."

API=${1:?"uso: $0 <python|spring|fortran> [usuarios...]"}
shift
LEVELS=("$@")
[ ${#LEVELS[@]} -gt 0 ] || LEVELS=(10 50 100 200 400 800)
DURATION=${DURATION:-60}
RAMP=${RAMP:-10}
WARMUP=${WARMUP:-30}
COOLDOWN=${COOLDOWN:-10}
GATEWAY=${GATEWAY:-localhost:8080}

if ! curl -sf -o /dev/null "http://$GATEWAY/$API/users"; then
    echo "erro: http://$GATEWAY/$API/users não responde (o ambiente está no ar? docker compose up -d)" >&2
    exit 1
fi
REPLICAS=$(docker compose ps -q "api-$API" | wc -l)
OUT=testes/resultados/${API}_${REPLICAS}rep
mkdir -p "$OUT"

# Roda o plano do JMeter: rodar <usuários> <duração> <jtl> <log> [args extras]
rodar() {
    local users=$1 duration=$2 jtl=$3 log=$4
    shift 4
    jmeter -n -t testes/crud.jmx -JAPI="$API" -JHOST="${GATEWAY%:*}" -JPORT="${GATEWAY##*:}" \
        -JTHREADS="$users" -JRAMP="$RAMP" -JDURATION="$duration" -l "$jtl" -j "$log" "$@"
}

# Amostra CPU e memória de todos os contêineres até ser encerrado.
coletar_stats() {
    while true; do
        docker stats --no-stream --format '{{.Name}};{{.CPUPerc}};{{.MemUsage}}' | sed "s/^/$(date +%s);/"
    done
}
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT

# Esvazia a tabela da API. Iterações interrompidas no fim de cada nível deixam
# usuários sem DELETE, e o GET /users devolve a tabela inteira: sem limpar, o
# custo da lista cresceria de um nível (e de uma rodada) para o outro.
# Sem RESTART IDENTITY: o Hibernate da Spring reserva blocos da sequência.
[ "$API" = python ] && SCHEMA=python_schema || SCHEMA=$API
limpar_tabela() {
    docker compose exec -T postgres psql -U postgres -d usersdb -q -c "TRUNCATE $SCHEMA.users" > /dev/null
}

echo "== $API ($REPLICAS réplicas): aquecimento de ${WARMUP}s"
limpar_tabela
rodar 20 "$WARMUP" "$OUT/aquecimento.jtl" "$OUT/aquecimento.log" > /dev/null
rm -f "$OUT/aquecimento.jtl" "$OUT/aquecimento.log"

for users in "${LEVELS[@]}"; do
    dir=$OUT/$users
    rm -rf "$dir"
    mkdir -p "$dir"
    echo "== $API ($REPLICAS réplicas): $users usuários simultâneos por ${DURATION}s"
    limpar_tabela
    coletar_stats > "$dir/stats.csv" &
    stats_pid=$!
    rodar "$users" "$DURATION" "$dir/results.jtl" "$dir/jmeter.log" -e -o "$dir/relatorio" | grep -E '^summary =' || true
    kill "$stats_pid" 2>/dev/null || true
    wait "$stats_pid" 2>/dev/null || true
    sleep "$COOLDOWN"
done

echo "Pronto: $OUT  (resumo: python3 testes/resumo.py)"
