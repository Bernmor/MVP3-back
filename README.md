# Backend (Flask) — Movie Dashboard API

## Visão geral

API REST em Flask com SQLAlchemy e PostgreSQL. Expõe endpoints para usuários, listas (watchlist), filmes assistidos, notas e estatísticas. Também faz proxy para a API externa do TMDB para busca e detalhes de filmes.

## Stack

- Python 3.12
- Flask + flask-openapi3 (docs em `/openapi`)
- SQLAlchemy (+ SQLAlchemy-Utils)
- PostgreSQL (psycopg2)

## Pré‑requisitos

- Docker e Docker Compose (recomendado) OU
- Python 3.12, PostgreSQL em execução, e variáveis de ambiente configuradas

## Inicialização rápida (Docker Compose – recomendado)

1. Abra o arquivo `mvp3-front/docker-compose.yml` e garanta que o serviço `backend` receba sua chave do TMDB:

```yaml
services:
  backend:
    environment:
      - DATABASE_URL=${DATABASE_URL:-postgresql+psycopg2://postgres:postgres@db:5432/mvp3_db}
      - FLASK_ENV=production
      - TMDB_API_KEY=${TMDB_API_KEY}    # adicione esta linha
```

1. Crie um arquivo `.env` ao lado do `docker-compose.yml` (em `mvp3-front/`) com sua chave:

```bash
TMDB_API_KEY=SEU_TOKEN_TMDB_AQUI
```

1. Suba a stack a partir de `mvp3-front/`:

```bash
cd mvp3-front
docker compose up -d --build
```

1. Acessos:

   - Frontend: `http://localhost:8080`
   - API: `http://localhost:5000`
   - Documentação (Swagger/Redoc): `http://localhost:5000/openapi`

1. Desligar:

```bash
docker compose down
# para remover o volume do banco (dados serão apagados):
docker compose down -v
```

## Execução local (sem Docker)

1. Banco de dados: tenha um PostgreSQL acessível e crie a base `mvp3_db` (ou ajuste `DATABASE_URL`).

1. Dependências e ambiente:

```bash
cd mvp-3-back
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/mvp3_db
export TMDB_API_KEY=SEU_TOKEN_TMDB_AQUI
python wait_for_db.py && python app.py
```

1. Acessos:

   - API: `http://localhost:5000`
   - Docs: `http://localhost:5000/openapi`

1. Parar: `Ctrl+C` no terminal que roda o servidor.

## Configuração (variáveis de ambiente)

- `DATABASE_URL`: URL completa do SQLAlchemy. Ex.: `postgresql+psycopg2://postgres:postgres@db:5432/mvp3_db`
  - Alternativamente, você pode usar `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (o código monta a URL se `DATABASE_URL` não estiver presente).
- `TMDB_API_KEY` (obrigatória para rotas de filmes do TMDB): chave v3 do TMDB.
- `FLASK_ENV`: `production` (padrão em Docker) ou `development`.

## Principais rotas

- Autenticação/Usuário
  
  - `POST /api/v1/register`
  - `POST /api/v1/login`
  - `GET /api/v1/user` | `GET /api/v1/user/<user_id>` | `DELETE /api/v1/user/<user_id>`

- Watchlist e Assistidos
  
  - `GET /api/v1/users/<user_id>/watchlist`
  - `POST /api/v1/users/<user_id>/movies/<movie_id>/watchlist`
  - `DELETE /api/v1/users/<user_id>/movies/<movie_id>/watchlist`
  - `GET /api/v1/users/<user_id>/watched`
  - `POST /api/v1/users/<user_id>/movies/<movie_id>/watched`
  - `DELETE /api/v1/users/<user_id>/movies/<movie_id>/watched`
  - `PUT /api/v1/users/<user_id>/movies/<movie_id>/rating` (nota/comentário)

- Notas de filmes
  
  - `GET /api/v1/users/<user_id>/notes`
  - `POST /api/v1/users/<user_id>/notes`
  - `PUT /api/v1/users/<user_id>/notes/<note_id>`
  - `DELETE /api/v1/users/<user_id>/notes/<note_id>`

- Estatísticas
  
  - `PUT /api/v1/users/<user_id>/stats` (calcula e persiste)
  - `GET /api/v1/users/<user_id>/stats`

- Filmes (proxy TMDB)
  
  - `GET /api/v1/movies/<movie_id>`
  - `GET /api/v1/movies/search?query=...&page=...`

## API Externa (TMDB)

- **Nome**: The Movie Database (TMDB) API v3
- **Cadastro**: necessário criar conta e solicitar uma API Key (v3) em `https://www.themoviedb.org/settings/api`.
- **Termos/Licença**: uso sujeito aos Termos de Uso do TMDB e política de atribuição. Consulte `https://www.themoviedb.org/terms-of-use` e `https://www.themoviedb.org/documentation/api/terms-of-use`. É necessária atribuição adequada ao TMDB ao exibir dados/arte.
- **Rotas utilizadas**:
  - `GET /3/movie/{movie_id}` — detalhes do filme
  - `GET /3/search/movie` — busca por filmes
- **Como a chave é usada**: defina `TMDB_API_KEY` no ambiente do backend. Sem essa variável, as rotas acima retornarão erro indicando configuração ausente.

## Observações

- A documentação interativa (Swagger/Redoc/RapiDoc) está disponível em `/openapi`.
- O app cria/atualiza tabelas automaticamente na inicialização via SQLAlchemy (sem migrações formais).
