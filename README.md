# 🌊 TPM API — Backend da ONG Todas para o Mar

API REST desenvolvida com **Django + Django REST Framework** para gerenciar doações, campanhas e gamificação da plataforma **Todas para o Mar (TPM)** — uma ONG dedicada ao surf feminino.

---

## 📋 Índice

- [Visão Geral](#visão-geral)
- [Stack Tecnológica](#stack-tecnológica)
- [Arquitetura do Projeto](#arquitetura-do-projeto)
- [Modelos de Dados](#modelos-de-dados)
- [Endpoints da API](#endpoints-da-api)
- [Autenticação](#autenticação)
- [Permissões](#permissões)
- [Configuração e Instalação](#configuração-e-instalação)
- [Variáveis de Ambiente](#variáveis-de-ambiente)
- [Rodando os Testes](#rodando-os-testes)
- [Documentação Interativa](#documentação-interativa)

---

## Visão Geral

A TPM API é o núcleo do sistema de doações da ONG. Ela oferece:

- **Cadastro e autenticação** de doadores via JWT
- **Gerenciamento de campanhas** (metas) com acompanhamento de progresso em tempo real
- **Processamento de doações** com rastreamento de status (pendente → confirmada)
- **Sistema de gamificação** com badges desbloqueados automaticamente por critério de valor doado
- **Ranking público** dos maiores doadores (opt-in)
- **Dashboard público e administrativo** com métricas e séries temporais
- **Logs de impacto** vinculados a campanhas
- **Documentação OpenAPI** gerada automaticamente (Swagger / ReDoc)

---

## Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| Framework Web | Django 5.1 |
| API REST | Django REST Framework 3.15 |
| Autenticação | JWT via `djangorestframework-simplejwt` |
| CORS | `django-cors-headers` |
| Filtros & Busca | `django-filter` |
| Documentação OpenAPI | `drf-spectacular` |
| Gateway de Pagamento | Mercado Pago SDK |
| Configuração | `python-decouple` |
| Testes | Pytest + `pytest-django` |
| Banco de Dados | SQLite (dev) |
| Fuso Horário | America/Recife (UTC-3) |

---

## Arquitetura do Projeto

```
ong-tpm-backend/
├── manage.py
├── pytest.ini
├── requirements.txt
├── .env.example
│
├── tpm_api/                  # Configuração central do projeto Django
│   ├── settings.py           # Settings com decouple (env vars)
│   ├── urls.py               # Roteamento raiz + OpenAPI
│   ├── wsgi.py
│   └── asgi.py
│
└── core/                     # App principal
    ├── models.py             # Modelos de domínio
    ├── serializers.py        # Serializers DRF
    ├── views.py              # ViewSets e Views genéricas
    ├── urls.py               # Roteamento da API
    ├── permissions.py        # Permissões customizadas
    ├── signals.py            # Lógica reativa (badges, totais)
    ├── admin.py              # Interface administrativa
    └── tests.py              # Testes automatizados (pytest)
```

---

## Modelos de Dados

```
User (AbstractUser)
 └── Doador (1:1)
      └── DoadorBadge (M:M → Badge)

Categoria
 └── MetaCampanha (FK)
      └── Doacao (FK)
      └── ImpactoLog (FK)
```

| Modelo | Descrição |
|---|---|
| `User` | Usuário customizado com flags `is_admin_ong` e `is_public_in_ranking` |
| `Doador` | Perfil do doador com totais acumulados, localização e histórico |
| `Categoria` | Categorias de campanhas (ex.: surf, educação) |
| `MetaCampanha` | Campanha com meta financeira, prazo e progresso em tempo real |
| `Doacao` | Transação financeira com status `pendente`, `confirmada` ou `falha` |
| `Badge` | Conquista desbloqueada por valor total doado |
| `DoadorBadge` | Relação doador ↔ badge com data de obtenção |
| `ImpactoLog` | Registro de impacto (texto, valor numérico, mídia) vinculado a uma meta |

### Lógica Reativa via Signals

Ao **confirmar** uma doação (`status = confirmada`), os signals disparam automaticamente:

1. `total_doado` do `Doador` é incrementado atomicamente via `F()`
2. `valor_atual` da `MetaCampanha` é incrementado
3. Todos os `Badge`s cujo `criterio_valor ≤ total_doado` são desbloqueados para o doador
4. `confirmada_em` é preenchido automaticamente

---

## Endpoints da API

Prefixo base: `/api/`

### Autenticação

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `POST` | `/api/auth/register/` | Cadastro de novo doador | Público |
| `POST` | `/api/auth/login/` | Obter par de tokens JWT | Público |
| `POST` | `/api/auth/refresh/` | Renovar access token | Público |

### Usuário

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET / PATCH` | `/api/me/` | Perfil do usuário logado | 🔒 Autenticado |
| `GET` | `/api/doadores/me/` | Perfil completo do doador logado | 🔒 Autenticado |

### Campanhas (Metas)

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/metas/` | Listar campanhas (filtrável por `ativa`, `categoria`) | Público |
| `POST` | `/api/metas/` | Criar campanha | 🔑 Admin ONG |
| `GET` | `/api/metas/{id}/` | Detalhe da campanha | Público |
| `PUT/PATCH` | `/api/metas/{id}/` | Editar campanha | 🔑 Admin ONG |
| `DELETE` | `/api/metas/{id}/` | Excluir campanha | 🔑 Admin ONG |
| `GET` | `/api/metas/{id}/progresso/` | Progresso percentual da campanha | Público |

### Doações

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/doacoes/` | Listar doações do usuário | 🔒 Autenticado |
| `POST` | `/api/doacoes/` | Registrar nova doação | 🔒 Autenticado |
| `GET` | `/api/doacoes/{id}/` | Detalhe de uma doação | 🔒 Dono ou Admin |

### Categorias, Badges & Impacto

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/categorias/` | Listar categorias | Público |
| `GET` | `/api/badges/` | Listar badges disponíveis | Público |
| `GET` | `/api/impacto/` | Listar logs de impacto | Público |

### Dashboard & Ranking

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/ranking/` | Top 50 doadores (opt-in) | Público |
| `GET` | `/api/dashboard/publico/` | Métricas públicas + série 14 dias | Público |
| `GET` | `/api/dashboard/admin/` | Métricas admin (por método, pendentes) | 🔑 Admin ONG |

---

## Autenticação

A API usa **JWT (JSON Web Tokens)** via `djangorestframework-simplejwt`.

- **Access Token**: válido por **60 minutos**
- **Refresh Token**: válido por **7 dias**, com rotação automática habilitada

**Uso:**
```http
Authorization: Bearer <access_token>
```

**Fluxo:**
```
POST /api/auth/login/  →  { "access": "...", "refresh": "..." }
POST /api/auth/refresh/ com o refresh token  →  novo access token
```

---

## Permissões

| Permissão | Lógica |
|---|---|
| `IsAdminOng` | Usuário autenticado com `is_admin_ong = True` |
| `IsAdminOngOrReadOnly` | Leitura pública; escrita apenas para admin ONG |
| `IsOwnerOrAdmin` | Acesso ao objeto se for o dono (doador) ou admin ONG |

> O perfil de `Doador` é criado automaticamente via signal ao cadastrar um novo usuário que não é admin.

---

## Configuração e Instalação

### Pré-requisitos

- Python 3.11+
- pip

### Passo a passo

```bash
# 1. Clone o repositório
git clone https://github.com/seu-usuario/ong-tpm-backend.git
cd ong-tpm-backend

# 2. Crie e ative um ambiente virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure as variáveis de ambiente
copy .env.example .env
# Edite o arquivo .env com suas configurações

# 5. Execute as migrações
python manage.py migrate

# 6. Crie um superusuário (opcional, para acesso ao /admin)
python manage.py createsuperuser

# 7. Inicie o servidor de desenvolvimento
python manage.py runserver
```

A API estará disponível em: `http://localhost:8000/api/`

---

## Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto baseado no `.env.example`:

```env
# Django
DJANGO_SECRET_KEY=change-me-in-prod
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# CORS (origens permitidas para o frontend)
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# Banco de dados (SQLite por padrão)
DATABASE_URL=sqlite:///db.sqlite3

# Mercado Pago (modo sandbox para desenvolvimento)
MP_ACCESS_TOKEN=TEST-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
MP_WEBHOOK_SECRET=change-me

# URL do frontend (para redirecionamentos)
FRONTEND_URL=http://localhost:5173
```

---

## Rodando os Testes

O projeto usa **pytest** com `pytest-django`.

```bash
# Rodar todos os testes
pytest

# Com verbose
pytest -v

# Coberturas de teste incluídas:
# ✅ Registro cria perfil Doador automaticamente
# ✅ Login retorna par de tokens JWT
# ✅ /me/ exige autenticação
# ✅ Listagem de metas é pública
# ✅ Criação de meta exige admin ONG
# ✅ Doação confirmada atualiza totais do doador e da meta
# ✅ Badge é desbloqueado ao atingir critério de valor
# ✅ Ranking exclui doadores com total zero
# ✅ Dashboard público retorna zeros no estado inicial
```

---

## Documentação Interativa

Com o servidor rodando, acesse:

| Interface | URL |
|---|---|
| **Swagger UI** | [http://localhost:8000/api/schema/swagger/](http://localhost:8000/api/schema/swagger/) |
| **ReDoc** | [http://localhost:8000/api/schema/redoc/](http://localhost:8000/api/schema/redoc/) |
| **Schema OpenAPI (JSON)** | [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/) |
| **Django Admin** | [http://localhost:8000/admin/](http://localhost:8000/admin/) |

---

## Licença

Este projeto é desenvolvido para fins sociais pela ONG **Todas para o Mar**. 🌊
