# Ajrak House

A small e-commerce shop for hand-block-printed Sindhi textiles, built as three Flask microservices
with PostgreSQL. It's the CSC418 DevOps final project of Muhammad Hassam Raza (FA23-BSE-106): Jenkins builds,
tests and ships it to DockerHub, deploys it to Kubernetes (Minikube), and Prometheus and Grafana monitor it.

```
browser ──► frontend (8000) ──► catalog-service (5001) ──► PostgreSQL (PVC)
                    │                      ▲
                    └──► orders-service (5002) ┘ reserves stock, stores orders ──► PostgreSQL
```

| Service | What it does | Image |
|---|---|---|
| `frontend` | Storefront UI; forwards `/api/*` to the other two | `hassamra800/ajrak-frontend` |
| `catalog-service` | Products and stock; atomic stock reservation | `hassamra800/ajrak-catalog` |
| `orders-service` | Places orders by reserving stock in the catalog, then stores them | `hassamra800/ajrak-orders` |

Every service exposes `/healthz` and Prometheus metrics at `/metrics`.

## Run locally

```bash
for s in catalog:catalog-service orders:orders-service frontend:frontend; do docker build -t local/ajrak-${s%%:*}:dev ${s##*:}; done
docker compose up -d        # http://localhost:8000
```

## Layout

| Path | Contents |
|---|---|
| `*/tests` | pytest unit tests per service |
| `functional-tests/` | Selenium tests (screenshot saved for every failed test) |
| `k8s/` | Namespace, PV/PVC + PostgreSQL, Deployments + Services, HPA |
| `monitoring/` | Prometheus (+RBAC, scrape config), kube-state-metrics, Grafana with dashboard |
| `load-tests/locustfile.py` | Locust shopper traffic |
| `Jenkinsfile` | Fetch, build, unit test, images, functional test, deploy, monitoring, cleanup |
