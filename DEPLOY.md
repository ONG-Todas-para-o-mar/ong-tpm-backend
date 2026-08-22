# Colocando a plataforma TPM no ar

Runbook para `tpmtodasparaomar.org`.

> Tudo que envolve criar conta, cartão e senha é você quem faz. Este documento é o
> roteiro; o repositório já traz os arquivos de configuração prontos.

---

## Escolhendo onde hospedar

O frontend é estático e roda de graça em qualquer lugar. O custo está no **backend Django**,
que precisa de um processo Python rodando o tempo todo.

| Opção | Custo/mês | Deploy pelo GitHub | Hiberna? |
|---|---|---|---|
| **Render (free)** | **R$ 0** | sim, a cada push | sim, após ~15 min parado (~50s na volta) |
| Render (Starter) | ~R$ 40 (US$ 7) | sim | não |
| Railway (Hobby) | ~R$ 28 (US$ 5) | sim | não |
| Fly.io | ~R$ 15–30 | via GitHub Actions | não |
| VPS Hostinger | ~R$ 30 | não, é `git pull` no servidor | não |
| Hospedagem Django Hostinger | ~R$ 71 | — | não |

**Recomendação: Render no plano free.** É deploy automático a cada push, igual à Netlify,
custa zero e o `render.yaml` já está neste repositório. A hibernação é o único incômodo —
e para a apresentação basta abrir o site alguns minutos antes. Se depois quiserem tirar a
espera, Railway a ~R$ 28 ou Render Starter a ~R$ 40 resolvem, sem mudar nada no código.

De qualquer forma, sai bem abaixo dos R$ 70,99.

### Arquitetura recomendada

```
                 tpmtodasparaomar.org
                          │
                 Cloudflare (DNS + SSL)
                          │
                  Netlify (site em React)
                          │
              /api/*  →  proxy da Netlify
                          │
                  Render (Django + Gunicorn)
                          │
            ┌─────────────┴─────────────┐
      Supabase Postgres         Supabase Storage
      (dados)                   (fotos)
```

**O truque que vale ouro:** a Netlify repassa `/api/*` para o Render. O navegador só
conversa com `tpmtodasparaomar.org`, então **não existe CORS**, não existe preflight, e o
`VITE_API_URL` continua sendo `/api`. Isso já está no `netlify.toml` do repositório do
frontend.

### Custo total

| Item | Custo |
|---|---|
| Domínio `.org` na Cloudflare | ~US$ 10–12/ano |
| Netlify Free | R$ 0 |
| Render Free | R$ 0 |
| Supabase Free | R$ 0 |
| **Total** | **~R$ 5/mês** (só o domínio, diluído) |

---

## Passo 1 — Banco e imagens no Supabase

1. <https://supabase.com> → **New project** → região **South America (São Paulo)**.
2. Guarde a senha do banco; ela não é exibida de novo.

### String de conexão — atenção aqui

Em **Project Settings → Database → Connection string**, escolha **Session pooler**,
não o Transaction pooler:

- O **Transaction pooler** (porta `6543`) roda pgbouncer em modo transação, que quebra os
  prepared statements do Django e é incompatível com o `conn_max_age=600` das settings.
- A **conexão direta** dos projetos novos só responde em IPv6, e o Render sai por IPv4.

A URL fica assim:

```
postgresql://postgres.SEU-REF:SENHA@aws-0-sa-east-1.pooler.supabase.com:5432/postgres
```

### Storage das imagens

1. **Storage → New bucket**, nome `midia`, marque **Public bucket** (as fotos aparecem para
   visitante sem login).
2. **Project Settings → Storage → S3 Access Keys → New access key**. Guarde as duas partes.
3. Anote o **endpoint S3** e a **region** dessa tela.

Sem isso as fotos enviadas pelo painel vão para o disco do servidor e **somem no próximo
deploy** — no Render o disco é efêmero.

---

## Passo 2 — Backend no Render

1. <https://render.com> → entre com a conta do GitHub.
2. **New + → Blueprint** → escolha `ONG-Todas-para-o-mar/ong-tpm-backend`.
   O Render lê o `render.yaml` e monta o serviço sozinho.
3. Preencha as variáveis marcadas como "sync: false":

| Variável | Valor |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | `ong-tpm-backend.onrender.com,tpmtodasparaomar.org` |
| `DATABASE_URL` | a URL do Session pooler do Passo 1 |
| `FRONTEND_URL` | `https://tpmtodasparaomar.org` |
| `CORS_ALLOWED_ORIGINS` | `https://tpmtodasparaomar.org` |
| `CSRF_TRUSTED_ORIGINS` | `https://tpmtodasparaomar.org` |
| `S3_BUCKET` | `midia` |
| `S3_ENDPOINT_URL` | `https://SEU-REF.supabase.co/storage/v1/s3` |
| `S3_PUBLIC_URL` | `https://SEU-REF.supabase.co/storage/v1/object/public/midia` |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | do Passo 1 |
| `S3_REGION` | `sa-east-1` |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | o primeiro acesso ao painel |

4. Deploy. As migrations rodam sozinhas no start.
5. No **Shell** do Render, popule os dados iniciais:

```bash
python manage.py seed
python manage.py criar_admin
```

6. Teste: `https://ong-tpm-backend.onrender.com/api/health/` deve devolver
   `{"status":"ok","banco":"ok"}`.

---

## Passo 3 — Frontend na Netlify

1. <https://netlify.com> → entre com a conta do GitHub.
2. **Add new site → Import an existing project** → `ong-tpm-frontend`.
   O `netlify.toml` já define build e publish; não mexa em nada.
3. **Antes do primeiro deploy**, edite o `netlify.toml` no repositório trocando
   `https://SEU-BACKEND.onrender.com` pela URL real do Render, nos três blocos de redirect.
4. Deploy. A Netlify publica a cada push na `main`.

---

## Passo 4 — Domínio na Cloudflare

1. <https://dash.cloudflare.com> → **Register Domains** → `tpmtodasparaomar.org`.
   Ative **Auto-Renew**.
2. Na Netlify: **Domain management → Add a domain** → `tpmtodasparaomar.org`.
   A Netlify mostra os registros de DNS necessários.
3. Na Cloudflare, em **DNS → Records**, crie o que a Netlify pediu:

| Tipo | Nome | Conteúdo | Proxy |
|---|---|---|---|
| CNAME | `www` | `SEU-SITE.netlify.app` | **DNS only** |
| A ou ALIAS | `@` | o que a Netlify indicar | **DNS only** |

> **Deixe em DNS only (nuvem cinza).** A Netlify emite e renova o certificado sozinha; com
> o proxy da Cloudflare ligado por cima, os dois brigam pelo SSL e o site cai em loop de
> redirecionamento. Se quiser mesmo usar o proxy, o modo SSL precisa ser **Full (strict)**.

4. Espere o certificado (alguns minutos) e confira `https://tpmtodasparaomar.org`.
5. Volte no Render e ajuste `DJANGO_ALLOWED_HOSTS`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`
   e `CSRF_TRUSTED_ORIGINS` com o domínio final.

---

## Passo 5 — Monitor de uptime

Cadastre um monitor gratuito (UptimeRobot, Better Stack) em
`https://tpmtodasparaomar.org/api/health/` a cada 5 minutos.

Serve para três coisas: avisa se o site cair, evita que o projeto do Supabase entre em pausa
(o plano gratuito suspende projetos parados por 7 dias) e mantém o Render acordado boa parte
do tempo.

---

## Depois do primeiro deploy

Não há comando de deploy: **push na `main` já publica**. A Netlify recompila o site e o
Render recompila a API, cada um no seu tempo.

Para rodar um comando pontual no backend, use o **Shell** do Render:

```bash
python manage.py seed
python manage.py criar_admin
python manage.py migrate
```

---

## O Django admin mudou de endereço

O painel da ONG (React) mora em `/admin/`. Se o Django admin ficasse no mesmo caminho,
qualquer proxy em `/admin/` mandaria `/admin/campanhas` para o Django e **derrubaria o
painel inteiro**. Por isso ele agora fica em:

```
https://tpmtodasparaomar.org/dj-admin/
```

Dá para mudar pela variável `DJANGO_ADMIN_URL` — só não use `admin`. Há um teste
automatizado garantindo que `/admin/` continue livre para o React.

---

## Alternativa: VPS próprio

Se preferirem um servidor só de vocês (Hostinger VPS KVM 1, ~R$ 30/mês), o repositório traz
tudo em `deploy/`:

| Arquivo | Uso |
|---|---|
| `deploy/nginx-tpm.conf` | serve o React e faz proxy de `/api/` e `/dj-admin/` |
| `deploy/tpm-api.service` | Gunicorn sob systemd |
| `deploy/deploy.sh` | atualiza os dois repos, migra, compila o front e reinicia |

Resumo do preparo, como `root` no Ubuntu 24.04:

```bash
apt update && apt install -y python3-venv python3-pip nginx git curl rsync ufw
curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt install -y nodejs
ufw allow OpenSSH && ufw allow 'Nginx Full' && ufw --force enable
adduser --system --group --home /srv/tpm --shell /bin/bash tpm
usermod -aG www-data tpm
mkdir -p /srv/tpm /var/www/tpm && chown -R tpm:www-data /srv/tpm /var/www/tpm
```

Como `tpm`: clonar os dois repos em `/srv/tpm`, criar o `.venv`, escrever o `.env`
(mesmas variáveis do Passo 2), rodar `migrate`, `seed`, `criar_admin` e `collectstatic`,
e compilar o frontend com `npm ci && npm run build`.

Depois, como `root`: copiar `deploy/tpm-api.service` para `/etc/systemd/system/`,
`deploy/nginx-tpm.conf` para `/etc/nginx/sites-available/tpm`, habilitar os dois e emitir o
certificado com `certbot --nginx` — **com o DNS em "DNS only"**, senão a validação falha.

Atualizações depois: `./deploy/deploy.sh`.

---

## Quando algo der errado

| Sintoma | Onde olhar |
|---|---|
| Primeira visita demora ~50s | Normal no Render free: o serviço estava hibernando |
| Painel `/admin/` dá 404 ou tela do Django | Proxy pegando `/admin/`. Só `/api/` e `/dj-admin/` vão para o backend |
| Site em loop de redirecionamento | Proxy da Cloudflare ligado junto com o SSL da Netlify → deixe em **DNS only** |
| `DisallowedHost` | Domínio faltando em `DJANGO_ALLOWED_HOSTS` |
| CSRF falha no `/dj-admin/` | Falta o domínio em `CSRF_TRUSTED_ORIGINS` |
| API não conecta no banco | Está usando o **Transaction pooler** (6543) ou a conexão direta só-IPv6. Troque pelo **Session pooler** |
| Foto some depois do deploy | `S3_BUCKET` vazio → está gravando no disco efêmero |
| Foto sobe mas não aparece | Bucket não está **Public**, ou `S3_PUBLIC_URL` errado |
| CSS do `/dj-admin/` quebrado | Faltou `collectstatic` no build |
| Recuperação de senha não chega | `EMAIL_BACKEND` ainda é o de console — configure SMTP |

---

## Pendências conhecidas

- **E-mail transacional**: enquanto o `EMAIL_BACKEND` for o de console, o link de
  recuperação de senha só aparece no log. Resend e Brevo têm plano gratuito suficiente.
- **Backup do banco**: o plano gratuito do Supabase não faz backup com retenção. Vale um
  `pg_dump` semanal enquanto não houver plano pago.
- **Gateway de pagamento**: as doações entram como pendentes e a equipe confirma no painel.
