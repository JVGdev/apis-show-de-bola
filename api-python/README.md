# API de Usuários - Python

CRUD de usuários com FastAPI + SQLAlchemy (async) + PostgreSQL.

## Rodar

```
docker compose up --build
```

API em http://localhost:8000/users e documentação em http://localhost:8000/docs

## Rotas

- `POST /users`
- `GET /users`
- `GET /users/{id}`
- `PUT /users/{id}`
- `DELETE /users/{id}`

## No compose do grupo

```yaml
  api-python:
    build: ./api-python
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/usersdb
      DB_SCHEMA: python_schema
    deploy:
      replicas: 3
    depends_on:
      postgres:
        condition: service_healthy
```
