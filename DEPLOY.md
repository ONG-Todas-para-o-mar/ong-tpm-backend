# Colocando a plataforma TPM no ar

Runbook para `tpmtodasparaomar.org`.

> Tudo que envolve criar conta, cartão e senha é você quem faz. Este documento é o
> roteiro; o repositório já traz os arquivos de configuração prontos.

---

## Escolhendo onde hospedar

O frontend é estático e roda de graça em qualquer lugar. O custo está no **backend Django**,
que precisa de um processo Python de pé o tempo todo.

### Sem hibernação (recomendado para o site oficial)

| Opção | Custo/mês | Deploy pelo GitHub | Observação |
|---|---|---|---|
| **Railway (Hobby)** | **US$ 5 ≈ R$ 28** | sim, a cada push | O plano já inclui US$ 5 de uso; um Django deste porte consome bem menos |
| Render (Starter) | US$ 7 ≈ R$ 40 | sim, a cada push | Preço fixo, 512 MB |
| Fly.io | ~US$ 3–5 ≈ R$ 17–28 | via GitHub Actions | Mais barato, mas o deploy exige um passo a mais |
| DigitalOcean App Platform | US$ 5 ≈ R$ 28 | sim, a cada push | Equivalente ao Render |
| VPS Hostinger KVM 1 | ~R$ 30 | não, é `git pull` no servidor | Você administra o servidor |
| Hospedagem Django Hostinger | ~R$ 71 | — | O que vocês estavam vendo |

**Recomendação: Railway.** É o mais barato entre os que publicam direto do GitHub, não
hiberna e o `Procfile` deste repositório já funciona lá sem ajuste.

### Custo real do site no ar

| Item | Custo | Por quê |
|---|---|---|
| Domínio `.org` (Cloudflare) | ~US$ 11/ano ≈ **R$ 5/mês** | Preço de custo, sem markup |
| Frontend (Netlify Free) | **R$ 0** | 100 GB de tráfego/mês, muito além do necessário |
| Backend (Railway Hobby) | **~R$ 28/mês** | Sem hibernação |
| Banco + imagens (Supabase Free) | **R$ 0** | 500 MB de banco e 1 GB de storage |
| Monitor de uptime (UptimeRobot) | **R$ 0** | Avisa se cair |
| **Total** | **~R$ 33/mês** | |

Menos da metade dos R$ 70,99 — e com deploy automático, que o plano da Hostinger não dá.

### Se quiserem apertar mais

- **Render Free (R$ 0)**: só o domínio, ~R$ 5/mês. Mas hiberna após 15 min parado e a
  primeira visita seguinte espera ~50s. Serve para homologação, não para o site oficial.
- **Fly.io (~R$ 17)**: mais barato que o Railway, ao custo de configurar o deploy por
  GitHub Actions em vez de conectar o repositório e pronto.

### O que ainda não está coberto nesse valor

Duas coisas que um site "de verdade" costuma ter e que aqui ficam de fora do plano gratuito:

1. **Backup do banco com retenção.** O Supabase Free não faz. O plano Pro custa US$ 25/mês
   (~R$ 140) — caro para o porte da ONG. A alternativa sem custo é a equipe rodar um dump
   periódico e guardar fora da plataforma:

   ```bash
   pg_dump "$DATABASE_URL" --no-owner --format=custom --file=tpm-$(date +%F).dump
   ```

   > **Não versione esse arquivo.** O banco tem nome, e-mail, telefone e CPF de doadores;
   > os repositórios são públicos e isso seria vazamento de dado pessoal. Guarde num drive
   > privado da organização.

2. **E-mail transacional.** Sem SMTP, o link de recuperação de senha não sai. Resend e Brevo
   têm plano gratuito com folga para o volume da ONG — custo R$ 0, só configuração.

### Arquitetura

```
                 tpmtodasparaomar.org
                          │
                 Cloudflare (DNS + SSL)
                          │
                  Netlify (site em React)
                          │
              /api/*  →  proxy da Netlify
                          │
                Railway ou Render (Django + Gunicorn)
                          │
            ┌─────────────┴─────────────┐
      Supabase Postgres         Supabase Storage
      (dados)                   (fotos)
```

**O truque que vale ouro:** a Netlify repassa `/api/*` para o backend. O navegador só
conversa com `tpmtodasparaomar.org`, então **não existe CORS**, não existe preflight, e o
`VITE_API_URL` continua sendo `/api`. Isso já está no `netlify.toml` do repositório do
frontend.

---

## Passo 1 — Banco e imagens no Supabase

1. <https://supabase.com> → **New project** → região **South America (São Paulo)**.
2. Guarde a senha do banco; ela não é exibida de novo.

### String de conexão — atenção aqui

Em **Project Settings → Database → Connection string**, escolha **Session pooler**,
não o Transaction pooler:

- O **Transaction pooler** (porta `6543`) roda pgbouncer em modo transação, que quebra os
  prepared statements do Django e é incompatível com o `conn_max_age=600` das settings.
- A **conexão direta** dos projetos novos só responde em IPv6, e essas plataformas saem por IPv4.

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
deploy** — nessas plataformas o disco é efêmero.

---

## Passo 2 — Backend no Railway

1. <https://railway.app> → entre com a conta do GitHub → **New Project → Deploy from GitHub repo**
   → `ONG-Todas-para-o-mar/ong-tpm-backend`.
2. O Railway detecta o Python pelo `requirements.txt` e o `.python-version`, e usa o
   `Procfile` deste repositório para subir o Gunicorn. Não precisa configurar build.
3. Em **Settings → Networking**, clique em **Generate Domain**. Guarde a URL
   (`...up.railway.app`) — ela vai no `netlify.toml` no Passo 3.
4. Em **Variables**, preencha:

| Variável | Valor |
|---|---|
| `DJANGO_SECRET_KEY` | gere uma: `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ADMIN_URL` | `dj-admin` |
| `DJANGO_ALLOWED_HOSTS` | `SEU-APP.up.railway.app,tpmtodasparaomar.org` |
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

5. Em **Settings → Deploy → Pre-Deploy Command**, coloque:

   ```
   python manage.py migrate --noinput && python manage.py collectstatic --noinput
   ```

   O `release:` do `Procfile` é entendido pelo Render e pelo Heroku; no Railway o
   equivalente é esse campo.

6. Faça o deploy e popule os dados iniciais. No Railway isso vai em
   **Settings → Deploy → Custom Start Command**, temporariamente, ou pelo CLI:

   ```bash
   railway run python manage.py seed
   railway run python manage.py criar_admin
   ```

7. Teste: `https://SEU-APP.up.railway.app/api/health/` deve devolver
   `{"status":"ok","banco":"ok"}`.

### Alternativa: Render

Se preferirem o Render, o `render.yaml` já está no repositório e o caminho é ainda mais
curto: **New + → Blueprint** → escolher o repositório → preencher as mesmas variáveis da
tabela acima. As migrations rodam no start, e os comandos iniciais saem pelo **Shell** do
painel.

O `render.yaml` vem com `plan: free` — **troque para `starter`** se não quiser hibernação.

---

## Passo 3 — Frontend na Netlify

1. <https://netlify.com> → entre com a conta do GitHub.
2. **Add new site → Import an existing project** → `ong-tpm-frontend`.
   O `netlify.toml` já define build e publish; não mexa em nada.
3. **Antes do primeiro deploy**, edite o `netlify.toml` no repositório trocando
   `https://SEU-BACKEND.onrender.com` pela URL real do backend (Railway ou Render), nos três
   blocos de redirect.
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
5. Volte no backend e ajuste `DJANGO_ALLOWED_HOSTS`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`
   e `CSRF_TRUSTED_ORIGINS` com o domínio final.

---

## Passo 5 — Monitor de uptime

Cadastre um monitor gratuito (UptimeRobot, Better Stack) em
`https://tpmtodasparaomar.org/api/health/` a cada 5 minutos.

Serve para duas coisas: avisa se o site cair e evita que o projeto do Supabase entre em pausa
— o plano gratuito suspende projetos parados por 7 dias.

---

## Depois do primeiro deploy

Não há comando de deploy: **push na `main` já publica**. A Netlify recompila o site e o
Railway (ou Render) recompila a API, cada um no seu tempo.

Para rodar um comando pontual no backend, use o `railway run` ou o **Shell** do Render:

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
| Primeira visita demora ~50s | Só acontece no Render free: o serviço estava hibernando. No Railway ou no Render Starter não ocorre |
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
