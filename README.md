# 🌊 TPM API — Backend da ONG Todas para o Mar

API REST desenvolvida com **Django + Django REST Framework** para gerenciar doações, campanhas, notícias e os **selos de sócio** da plataforma **Todas para o Mar (TPM)** — ONG feminista e antirracista que democratiza o surf na Baía de Maracaípe, Ipojuca · PE.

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
- [Deploy](#deploy)
- [Fora do escopo desta entrega](#fora-do-escopo-desta-entrega)

---

## Visão Geral

A TPM API é o núcleo do sistema de doações da ONG. Ela oferece:

- **Cadastro e autenticação** de doadores via JWT, com recuperação e troca de senha
- **Gerenciamento de campanhas** (metas) com CRUD completo, upload de foto e progresso em tempo real
- **Painel de notícias** com rascunho, publicação, destaque e slug automático
- **TPM na Mídia e Fique por dentro**: vídeos do YouTube e posts do Instagram gerenciados pelo painel
- **Processamento de doações** com rastreamento de status (pendente → confirmada / falha) e confirmação manual pela equipe
- **Selos de sócio** concedidos automaticamente por valor acumulado ou por meses de contribuição recorrente, além de selos de atribuição manual
- **Ranking público** dos maiores doadores (opt-in, com filtro de sócios)
- **Dashboard público e administrativo** com métricas, séries temporais e distribuição por método
- **Caixa de mensagens** do formulário de contato
- **Logs de impacto** vinculados a campanhas
- **Exportação CSV** das doações (delimitador `;` e BOM, pronto para Excel pt-BR)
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
| Imagens | `Pillow` |
| Arquivos estáticos | `whitenoise` |
| Configuração | `python-decouple` |
| Testes | Pytest + `pytest-django` |
| Banco de Dados | SQLite (dev) · PostgreSQL via `DATABASE_URL` (prod) |
| Servidor WSGI | `gunicorn` |
| Fuso Horário | America/Recife (UTC-3) |

---

## Arquitetura do Projeto

Monolito modular (decisão de arquitetura documentada com SAAM/ATAM/CBAM na disciplina).

```
ong-tpm-backend/
├── manage.py
├── pytest.ini
├── requirements.txt
├── .env.example
├── Dockerfile / Procfile / render.yaml   # deploy
│
├── tpm_api/                  # Configuração central do projeto Django
│   ├── settings.py           # Settings com decouple (env vars)
│   ├── urls.py               # Roteamento raiz + OpenAPI + media em DEBUG
│   ├── wsgi.py
│   └── asgi.py
│
└── core/                     # App principal
    ├── models.py             # Modelos de domínio
    ├── serializers.py        # Serializers DRF
    ├── views.py              # ViewSets e Views genéricas
    ├── urls.py               # Roteamento da API
    ├── permissions.py        # Permissões customizadas
    ├── signals.py            # Lógica reativa (selos, totais, sócio)
    ├── admin.py              # Interface administrativa
    ├── management/commands/seed.py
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
      ├── Doacao (FK)
      ├── ImpactoLog (FK)
      └── Noticia (FK, opcional)

Mensagem       (independente — caixa de entrada do contato)
Video          (independente — aba "TPM na Mídia")
PostInstagram  (independente — aba "Fique por dentro")
```

| Modelo | Descrição |
|---|---|
| `User` | Usuário customizado com flags `is_admin_ong` e `is_public_in_ranking` |
| `Doador` | Perfil do doador com totais acumulados, localização e marcação de sócio (`socio`, `socio_desde`) |
| `Categoria` | Categorias de campanhas (Surf, Educação, Saúde, Cultura, Ambiental, Empreendedorismo) |
| `MetaCampanha` | Campanha com meta financeira, prazo, região, foto e progresso em tempo real |
| `Noticia` | Matéria com resumo, conteúdo, categoria, capa, destaque, rascunho/publicada e slug automático |
| `Doacao` | Transação com status `pendente`, `confirmada` ou `falha` e flag `recorrente` |
| `Badge` | **Selo de sócio**, concedido por valor (`tipo=valor`), por recorrência (`tipo=recorrencia`) ou manualmente (`tipo=manual`) |
| `DoadorBadge` | Relação doador ↔ selo com data de obtenção |
| `ImpactoLog` | Registro de impacto (tipo, descrição, valor numérico, unidade) vinculado a uma meta |
| `Mensagem` | Contato recebido pelo site, com marcação de lida/respondida |
| `Video` | Aparição na mídia. Aceita a URL inteira do YouTube e guarda só o id de 11 caracteres |
| `PostInstagram` | Publicação do Instagram exibida no site; guarda o permalink e deriva o código do embed |

### Lógica Reativa via Signals

Ao **confirmar** uma doação (`status = confirmada`), os signals disparam automaticamente:

1. A confirmação é **idempotente** — só processa na primeira vez (`confirmada_em` funciona como trava)
2. `total_doado` do `Doador` é incrementado atomicamente via `F()`
3. `valor_atual` da `MetaCampanha` é incrementado
4. Se a doação for `recorrente`, o doador vira **sócio** (`socio=True`, `socio_desde`)
5. Selos elegíveis são concedidos:
   - `tipo=valor` → `criterio_valor ≤ total_doado`
   - `tipo=recorrencia` → meses distintos com doação recorrente confirmada ≥ `criterio_meses`
   - `tipo=manual` → nunca automático; só pela ação `/api/badges/{id}/atribuir/`

---

## Endpoints da API

Prefixo base: `/api/`

### Autenticação

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `POST` | `/api/auth/register/` | Cadastro de novo doador (aceita cpf, phone, city, state, cep) | Público |
| `POST` | `/api/auth/login/` | Obter par de tokens JWT | Público |
| `POST` | `/api/auth/refresh/` | Renovar access token | Público |
| `POST` | `/api/auth/senha/` | Trocar a própria senha | 🔒 Autenticado |
| `POST` | `/api/auth/senha/recuperar/` | Enviar link de redefinição por e-mail | Público |
| `POST` | `/api/auth/senha/redefinir/` | Redefinir senha com `uid` + `token` | Público |

### Usuário

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET / PATCH` | `/api/me/` | Perfil do usuário logado | 🔒 Autenticado |
| `GET / PATCH` | `/api/doadores/me/` | Painel do doador: selos, resumo, posição no ranking, histórico | 🔒 Autenticado |
| `GET` | `/api/doadores/` | Lista de doadores (busca por nome/e-mail) | 🔑 Admin ONG |

### Campanhas (Metas)

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/metas/` | Listar campanhas (filtros `ativa`, `categoria`; busca por título) | Público |
| `POST` | `/api/metas/` | Criar campanha (aceita `multipart` com `imagem`) | 🔑 Admin ONG |
| `GET` | `/api/metas/{id}/` | Detalhe da campanha, com `impactos` embutidos | Público |
| `PUT/PATCH` | `/api/metas/{id}/` | Editar campanha | 🔑 Admin ONG |
| `DELETE` | `/api/metas/{id}/` | Excluir campanha | 🔑 Admin ONG |
| `GET` | `/api/metas/{id}/progresso/` | Progresso percentual da campanha | Público |

### Notícias

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/noticias/` | Listar (público vê só publicadas; admin vê rascunhos) | Público |
| `POST` | `/api/noticias/` | Criar notícia (aceita `multipart` com `imagem`) | 🔑 Admin ONG |
| `GET` | `/api/noticias/{slug}/` | Detalhe pelo slug | Público |
| `PATCH` | `/api/noticias/{slug}/` | Editar / publicar / despublicar | 🔑 Admin ONG |
| `DELETE` | `/api/noticias/{slug}/` | Excluir notícia | 🔑 Admin ONG |

> Publicar preenche `publicada_em` automaticamente; despublicar limpa o campo.

### Mídia e redes

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/videos/` | Vídeos da aba TPM na Mídia (público vê só os publicados) | Público |
| `POST/PATCH/DELETE` | `/api/videos/{id}/` | Gerenciar vídeos | 🔑 Admin ONG |
| `GET` | `/api/instagram/` | Posts da aba Fique por dentro | Público |
| `POST/PATCH/DELETE` | `/api/instagram/{id}/` | Gerenciar publicações | 🔑 Admin ONG |

> Em `POST /api/videos/` dá para colar o endereço inteiro (`youtu.be/...`, `watch?v=...`,
> `/shorts/...`, com ou sem query string) — a API reduz ao id e devolve `embed_url` e `thumbnail`.

### Doações

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/doacoes/` | Listar (doador vê as próprias; admin vê todas) | 🔒 Autenticado |
| `POST` | `/api/doacoes/` | Registrar nova doação (nasce `pendente`) | 🔒 Autenticado |
| `GET` | `/api/doacoes/{id}/` | Detalhe de uma doação | 🔒 Dono ou Admin |
| `POST` | `/api/doacoes/{id}/confirmar/` | Confirmar recebimento | 🔑 Admin ONG |
| `POST` | `/api/doacoes/{id}/falhar/` | Marcar como falha (com observação) | 🔑 Admin ONG |
| `GET` | `/api/doacoes/exportar/` | Exportar CSV (respeita os filtros da query) | 🔑 Admin ONG |

> O doador **não** pode alterar o `status` da própria doação — só a equipe confirma.

### Selos de sócio

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/badges/` | Listar selos com contagem de portadores | Público |
| `POST/PATCH/DELETE` | `/api/badges/{id}/` | Gerenciar selos | 🔑 Admin ONG |
| `POST` | `/api/badges/{id}/atribuir/` | Conceder selo manual a um doador | 🔑 Admin ONG |
| `POST` | `/api/badges/{id}/remover/` | Remover selo de um doador | 🔑 Admin ONG |
| `GET` | `/api/socios/` | Selos + portadores públicos + totais | Público |

### Categorias, Impacto & Contato

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/categorias/` | Listar categorias | Público |
| `POST/PATCH/DELETE` | `/api/categorias/{id}/` | Gerenciar categorias | 🔑 Admin ONG |
| `GET` | `/api/impacto/` | Listar registros de impacto (filtro `meta`) | Público |
| `POST/PATCH/DELETE` | `/api/impacto/{id}/` | Gerenciar registros de impacto | 🔑 Admin ONG |
| `POST` | `/api/mensagens/` | Enviar mensagem pelo formulário de contato | Público |
| `GET/PATCH/DELETE` | `/api/mensagens/` | Caixa de entrada da equipe | 🔑 Admin ONG |

### Dashboard & Ranking

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| `GET` | `/api/ranking/` | Top 100 doadores (opt-in; `?socios=true` filtra sócios) | Público |
| `GET` | `/api/dashboard/publico/` | Métricas públicas + série de 14 dias | Público |
| `GET` | `/api/dashboard/admin/?dias=N` | Métricas admin, série, metas ativas e doações recentes | 🔑 Admin ONG |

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

> O `username` do Django é o e-mail. O frontend renova o access token automaticamente quando ele expira.

---

## Permissões

| Permissão | Lógica |
|---|---|
| `IsAdminOng` | Usuário autenticado com `is_admin_ong = True` |
| `IsAdminOngOrReadOnly` | Leitura pública; escrita apenas para admin ONG |
| `IsOwnerOrAdmin` | Admin acessa tudo; o dono só tem leitura da própria doação |

> O perfil de `Doador` é criado automaticamente via signal ao cadastrar um novo usuário que não é admin.

---

## Configuração e Instalação

### Pré-requisitos

- Python 3.11+
- pip

### Passo a passo

```bash
# 1. Clone o repositório
git clone https://github.com/ONG-Todas-para-o-mar/ong-tpm-backend.git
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

# 6. Popule categorias, selos, projetos base e notícias de exemplo
python manage.py seed

# 7. Crie o usuário administrador da ONG
python manage.py createsuperuser
python manage.py shell -c "from core.models import User; u=User.objects.get(username='SEU_EMAIL'); u.is_admin_ong=True; u.save()"

# 8. Inicie o servidor de desenvolvimento
python manage.py runserver
```

A API estará disponível em: `http://localhost:8000/api/`

> `python manage.py seed --sem-noticias` popula tudo menos as notícias de exemplo.

---

## Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto baseado no `.env.example`:

```env
# Django
DJANGO_SECRET_KEY=change-me-in-prod
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# Banco: vazio = SQLite local; em prod use a URL do Postgres
DATABASE_URL=

# Frontend / CORS
FRONTEND_URL=http://localhost:5173
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CSRF_TRUSTED_ORIGINS=

# E-mail (recuperação de senha) — em dev imprime no terminal
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=TPM <nao-responda@tpmar.org>
```

---

## Rodando os Testes

O projeto usa **pytest** com `pytest-django`.

```bash
pytest          # roda tudo
pytest -v       # verboso
```

A suíte cobre, entre outros casos:

- ✅ Registro cria perfil `Doador` e grava os dados de contato
- ✅ E-mail duplicado é rejeitado no cadastro
- ✅ Login retorna par de tokens JWT
- ✅ Criação e edição de meta exigem admin ONG
- ✅ Detalhe da meta traz os registros de impacto
- ✅ Doação confirmada atualiza totais e **não soma duas vezes** ao ser salva de novo
- ✅ Doador não consegue confirmar a própria doação
- ✅ Admin confirma pela action e o CSV sai com valores em formato pt-BR
- ✅ Selo por valor, selo por recorrência e selo manual (que não é automático)
- ✅ Notícia em rascunho é invisível ao público; publicar define `publicada_em` e slug
- ✅ Formulário de contato é público; a caixa de entrada exige admin
- ✅ Ranking respeita opt-out de privacidade, filtra sócios e usa o selo de maior ordem
- ✅ Painel do doador retorna resumo, posição e próximo selo
- ✅ Troca de senha e fluxo completo de recuperação
- ✅ Extração do id do YouTube e do código do Instagram a partir de várias formas de link
- ✅ Vídeo e post despublicados somem para o público e continuam visíveis para o admin

---

## Documentação Interativa

Com o servidor rodando, acesse:

| Interface | URL |
|---|---|
| **Swagger UI** | [http://localhost:8000/api/schema/swagger/](http://localhost:8000/api/schema/swagger/) |
| **ReDoc** | [http://localhost:8000/api/schema/redoc/](http://localhost:8000/api/schema/redoc/) |
| **Schema OpenAPI (JSON)** | [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/) |
| **Django Admin** | [http://localhost:8000/dj-admin/](http://localhost:8000/dj-admin/) |

---

## Deploy

> **Passo a passo completo para `tpmtodasparaomar.org`** (Cloudflare + Supabase + VPS
> Hostinger), incluindo DNS, certificado e as armadilhas de cada etapa:
> **[DEPLOY.md](DEPLOY.md)**.

Resumo do custo, sem hibernação: **~R$ 33/mês** — domínio ~R$ 5, backend no Railway ~R$ 28,
e frontend (Netlify), banco e imagens (Supabase) no plano gratuito.

O repositório também traz caminhos prontos para plataformas gerenciadas:

| Arquivo | Uso |
|---|---|
| `Dockerfile` | Imagem única: `collectstatic` no build, `migrate` + `gunicorn` no start |
| `Procfile` | **Railway** / Heroku / Dokku (2 workers, cabe nos 512 MB dos planos de entrada) |
| `render.yaml` | Render.com com Postgres gerenciado provisionado junto |
| `deploy/` | Nginx, unit do systemd e script de deploy para VPS Ubuntu |

> **O Django admin fica em `/dj-admin/`, não em `/admin/`.** O painel da ONG (React) usa
> `/admin/`; servindo os dois no mesmo domínio, um proxy em `/admin/` mandaria
> `/admin/campanhas` para o Django e derrubaria o painel. Configurável por `DJANGO_ADMIN_URL`.

Checklist de produção:

1. `DJANGO_DEBUG=False` e `DJANGO_SECRET_KEY` gerado (não use o default)
2. `DATABASE_URL` apontando para o Postgres
3. `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` e `CSRF_TRUSTED_ORIGINS` com o domínio real
4. `EMAIL_BACKEND` SMTP configurado (senão a recuperação de senha não envia nada)
5. `S3_BUCKET` e companhia apontando para o bucket de imagens — sem isso as fotos enviadas
   pelo painel ficam no disco do servidor e somem no próximo deploy
6. `python manage.py criar_admin` para o primeiro acesso (lê `ADMIN_EMAIL` e `ADMIN_PASSWORD`)
7. Um monitor de uptime batendo em `/api/health/`

Com `DEBUG=False` o Django já liga HSTS, cookies seguros, `X-Frame-Options: DENY` e redirect para HTTPS.

---

## Fora do escopo desta entrega

- **Gateway de pagamento**: as doações são registradas como `pendente` e confirmadas manualmente pela equipe no painel. A escolha do gateway ainda não foi definida pela ONG.
- **Loja / venda de produtos**.

---

## Licença

Este projeto é desenvolvido para fins sociais pela ONG **Todas para o Mar**. 🌊
