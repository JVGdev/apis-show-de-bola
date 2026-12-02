// Gateway HTTP com balanceamento de carga Round Robin.
//
// Cada rota é um prefixo de URL ligado a um serviço do docker compose
// (ex.: /python -> api-python:8000). O DNS interno do Docker resolve o nome
// do serviço para o IP de TODAS as réplicas, então o gateway só precisa
// reconsultar o DNS de tempos em tempos para enxergar réplicas novas
// (docker compose up --scale api-python=5) sem reiniciar nem mudar config.
//
// Configuração por variáveis de ambiente:
//
//	LISTEN_ADDR       endereço de escuta              (padrão ":8080")
//	ROUTES            prefixo=serviço:porta,...        (obrigatório)
//	REFRESH_INTERVAL  intervalo de consulta ao DNS     (padrão "5s")
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"slices"
	"strings"
	"sync/atomic"
	"time"
)

// pool é o conjunto de réplicas de uma API.
type pool struct {
	prefix   string // ex.: "/python"
	service  string // nome do serviço no compose, ex.: "api-python"
	port     string
	backends atomic.Pointer[[]string] // "ip:porta" de cada réplica
	next     atomic.Uint64            // contador do Round Robin
	proxy    *httputil.ReverseProxy
}

type upstreamKey struct{}

// refresh consulta o DNS do Docker e atualiza a lista de réplicas.
// Se a consulta falhar, mantém a lista anterior.
func (p *pool) refresh() {
	ips, err := net.LookupHost(p.service)
	if err != nil {
		log.Printf("%s: falha ao resolver %q: %v", p.prefix, p.service, err)
		return
	}
	slices.Sort(ips) // ordem estável: o DNS do Docker embaralha as respostas
	addrs := make([]string, len(ips))
	for i, ip := range ips {
		addrs[i] = net.JoinHostPort(ip, p.port)
	}
	if old := p.backends.Load(); old == nil || !slices.Equal(*old, addrs) {
		log.Printf("%s -> %s: %d réplica(s) %v", p.prefix, p.service, len(addrs), addrs)
	}
	p.backends.Store(&addrs)
}

// pick escolhe a próxima réplica em Round Robin: um contador atômico
// incrementado a cada requisição, módulo o número de réplicas.
func (p *pool) pick() (string, bool) {
	list := p.backends.Load()
	if list == nil || len(*list) == 0 {
		return "", false
	}
	n := p.next.Add(1) - 1
	return (*list)[n%uint64(len(*list))], true
}

func (p *pool) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	backend, ok := p.pick()
	if !ok {
		writeError(w, http.StatusServiceUnavailable, "nenhuma réplica disponível")
		return
	}
	w.Header().Set("X-Upstream", backend) // permite conferir a distribuição
	ctx := context.WithValue(r.Context(), upstreamKey{}, backend)
	p.proxy.ServeHTTP(w, r.WithContext(ctx))
}

func newProxy(transport http.RoundTripper) *httputil.ReverseProxy {
	return &httputil.ReverseProxy{
		Rewrite: func(pr *httputil.ProxyRequest) {
			backend := pr.In.Context().Value(upstreamKey{}).(string)
			pr.SetURL(&url.URL{Scheme: "http", Host: backend})
			pr.SetXForwarded()
		},
		Transport: transport,
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			log.Printf("erro ao encaminhar %s %s para %s: %v",
				r.Method, r.URL.Path, r.Context().Value(upstreamKey{}), err)
			writeError(w, http.StatusBadGateway, "falha ao contatar a réplica")
		},
	}
}

func writeError(w http.ResponseWriter, status int, msg string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(map[string]string{"error": msg})
}

// parseRoutes lê "/python=api-python:8000,/spring=api-spring:8080".
func parseRoutes(spec string) ([]*pool, error) {
	var pools []*pool
	for _, entry := range strings.Split(spec, ",") {
		entry = strings.TrimSpace(entry)
		if entry == "" {
			continue
		}
		prefix, target, ok := strings.Cut(entry, "=")
		if !ok || !strings.HasPrefix(prefix, "/") {
			return nil, fmt.Errorf("rota inválida %q (esperado /prefixo=servico:porta)", entry)
		}
		service, port, err := net.SplitHostPort(target)
		if err != nil {
			return nil, fmt.Errorf("rota %q: %w", entry, err)
		}
		pools = append(pools, &pool{prefix: strings.TrimSuffix(prefix, "/"), service: service, port: port})
	}
	if len(pools) == 0 {
		return nil, fmt.Errorf("nenhuma rota configurada em ROUTES")
	}
	return pools, nil
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func main() {
	addr := getenv("LISTEN_ADDR", ":8080")
	interval, err := time.ParseDuration(getenv("REFRESH_INTERVAL", "5s"))
	if err != nil {
		log.Fatalf("REFRESH_INTERVAL inválido: %v", err)
	}
	pools, err := parseRoutes(os.Getenv("ROUTES"))
	if err != nil {
		log.Fatal(err)
	}

	// Um único Transport compartilhado, com pool de conexões keep-alive.
	// O padrão do Go é manter só 2 conexões ociosas por réplica: sob carga isso
	// faria o gateway abrir uma conexão TCP nova a cada requisição.
	transport := &http.Transport{
		DialContext: (&net.Dialer{
			Timeout:   3 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
		MaxIdleConns:          4096,
		MaxIdleConnsPerHost:   512,
		IdleConnTimeout:       90 * time.Second,
		ResponseHeaderTimeout: 30 * time.Second,
	}

	mux := http.NewServeMux()
	for _, p := range pools {
		p.proxy = newProxy(transport)
		p.refresh()
		mux.Handle(p.prefix+"/", http.StripPrefix(p.prefix, p))
	}

	// Estado do gateway: rotas e réplicas conhecidas no momento.
	mux.HandleFunc("GET /gateway/status", func(w http.ResponseWriter, r *http.Request) {
		routes := map[string]any{}
		for _, p := range pools {
			list := []string{}
			if b := p.backends.Load(); b != nil {
				list = *b
			}
			routes[p.prefix] = map[string]any{"service": p.service, "backends": list}
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"algorithm": "round-robin", "routes": routes})
	})

	go func() {
		for range time.Tick(interval) {
			for _, p := range pools {
				p.refresh()
			}
		}
	}()

	srv := &http.Server{
		Addr:              addr,
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
	}
	log.Printf("gateway ouvindo em %s (round robin, DNS a cada %s)", addr, interval)
	log.Fatal(srv.ListenAndServe())
}
