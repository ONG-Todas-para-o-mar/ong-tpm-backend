# Colocando a plataforma TPM no ar

Runbook para `tpmtodasparaomar.org` com **Cloudflare** (domínio e DNS), **Supabase**
(banco e imagens) e **VPS da Hostinger** (aplicação).

> Tudo que envolve criar conta, cartão e senha é você quem faz. Este documento é o
> roteiro; o repositório já traz os arquivos de configuração prontos em `deploy/`.

---

## Arquitetura

```
                    tpmtodasparaomar.org
                            │
                   Cloudflare (DNS + proxy + SSL)
                            │
                    VPS Hostinger (Ubuntu)
                            │
                   Nginx ───┼─── /            → React (build estático)
                            ├─── /api/, /admin → Gunicorn → Django
                            └─── /static/     → estáticos do Django admin
                            │
              ┌─────────────┴─────────────┐
              │                           │
      Supabase Postgres           Supabase Storage
      (dados)                     (fotos de campanha e notícia)
```

**Por que front e back no mesmo domínio:** sai tudo da mesma origem, então não existe CORS
para configurar, o cookie de sessão do `/admin` funciona sem ajuste e o frontend chama
`/api/...` sem precisar saber a URL do backend.

### Custo estimado

| Item | Custo | Observação |
|---|---|---|
| Domínio `.org` na Cloudflare | ~US$ 10–12/ano | Preço de custo, sem markup nem "taxa de renovação" inflada |
| Supabase Free | R$ 0 | 500 MB de banco e 1 GB de storage — folgado para o volume da ONG |
| Hostinger VPS KVM 1 | ~R$ 25–35/mês | Varia muito com o tempo de contrato; confira no checkout |
| **Total** | **~R$ 30–40/mês** | |

Fica no teto do orçamento ou um pouco acima. Confirme os preços na hora da compra — eles mudam.

---

## Passo 1 — Domínio na Cloudflare

1. Crie a conta em <https://dash.cloudflare.com>.
2. **Domain Registration → Register Domains**, busque `tpmtodasparaomar.org` e registre.
   - Se a Cloudflare não permitir registrar na sua conta (algumas contas novas só aceitam
     transferência), registre em Porkbun ou Namecheap e depois aponte os nameservers para
     a Cloudflare. O resto do runbook não muda.
3. Ative **Auto-Renew**. Domínio de ONG que expira é dor de cabeça garantida.
4. Ainda não crie os registros de DNS — precisamos primeiro do IP do VPS (Passo 3).

---

## Passo 2 — Banco e imagens no Supabase

### 2.1 Projeto

1. <https://supabase.com> → **New project**.
2. **Region: South America (São Paulo)** — o banco fica perto do VPS e das pessoas.
3. Guarde a senha do banco num gerenciador; ela não é exibida de novo.

### 2.2 String de conexão — atenção aqui

Em **Project Settings → Database → Connection string**, escolha **Session pooler**,
não o Transaction pooler.

Dois motivos concretos:

- O **Transaction pooler** (porta `6543`) roda o pgbouncer em modo transação, que quebra
  os prepared statements do Django e é incompatível com `conn_max_age`. As settings usam
  `conn_max_age=600`, então daria erro intermitente difícil de diagnosticar.
- A **conexão direta** dos projetos novos do Supabase só responde em IPv6. Se o VPS não
  tiver IPv6, ela simplesmente não conecta. O Session pooler responde em IPv4.

A URL fica assim:

```
postgresql://postgres.SEU-REF:SENHA@aws-0-sa-east-1.pooler.supabase.com:5432/postgres
```

### 2.3 Storage das imagens

1. **Storage → New bucket**, nome `midia`, marque **Public bucket**.
   Precisa ser público: as fotos aparecem no site para visitante sem login.
2. **Project Settings → Storage → S3 Access Keys → New access key**. Guarde as duas partes.
3. Anote também o **endpoint S3** e a **region** mostrados nessa tela.

O Django já sabe falar com esse bucket — é só preencher as variáveis no Passo 4.3.

---

## Passo 3 — VPS na Hostinger

1. Contrate o **VPS KVM 1** com **Ubuntu 24.04**.
2. No painel, cadastre sua **chave SSH** (bem melhor que senha) e anote o **IP** do servidor.
3. Conecte e prepare a máquina:

```bash
ssh root@SEU_IP

apt update && apt upgrade -y
apt install -y python3-venv python3-pip nginx git curl rsync ufw

# Node 20 para compilar o frontend
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt install -y nodejs

# Firewall: só SSH e web
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

# Usuário da aplicação (não rode a aplicação como root)
adduser --system --group --home /srv/tpm --shell /bin/bash tpm
usermod -aG www-data tpm
mkdir -p /srv/tpm /var/www/tpm
chown -R tpm:www-data /srv/tpm /var/www/tpm
```

---

## Passo 4 — Subindo o código

### 4.1 Clonar os dois repositórios

```bash
su - tpm
cd /srv/tpm
git clone https://github.com/ONG-Todas-para-o-mar/ong-tpm-backend.git
git clone https://github.com/ONG-Todas-para-o-mar/ong-tpm-frontend.git
```

### 4.2 Ambiente Python

```bash
cd /srv/tpm/ong-tpm-backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

### 4.3 Variáveis de ambiente

Gere uma chave secreta de verdade:

```bash
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Crie `/srv/tpm/ong-tpm-backend/.env`:

```env
DJANGO_SECRET_KEY=cole-a-chave-gerada-acima
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=tpmtodasparaomar.org,www.tpmtodasparaomar.org
LOG_LEVEL=INFO

DATABASE_URL=postgresql://postgres.SEU-REF:SENHA@aws-0-sa-east-1.pooler.supabase.com:5432/postgres

FRONTEND_URL=https://tpmtodasparaomar.org
CORS_ALLOWED_ORIGINS=https://tpmtodasparaomar.org,https://www.tpmtodasparaomar.org
CSRF_TRUSTED_ORIGINS=https://tpmtodasparaomar.org,https://www.tpmtodasparaomar.org

S3_BUCKET=midia
S3_ENDPOINT_URL=https://SEU-REF.supabase.co/storage/v1/s3
S3_PUBLIC_URL=https://SEU-REF.supabase.co/storage/v1/object/public/midia
S3_ACCESS_KEY=sua-access-key
S3_SECRET_KEY=sua-secret-key
S3_REGION=sa-east-1

ADMIN_EMAIL=diretoria@tpmtodasparaomar.org
ADMIN_PASSWORD=escolha-uma-senha-longa

# E-mail: sem SMTP a recuperação de senha não envia nada.
# Comece com o console e troque quando tiver um provedor (Resend, Brevo, SES).
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=TPM <nao-responda@tpmtodasparaomar.org>
```

Proteja o arquivo — ele tem a senha do banco:

```bash
chmod 600 /srv/tpm/ong-tpm-backend/.env
```

### 4.4 Preparar banco e primeiro admin

```bash
cd /srv/tpm/ong-tpm-backend
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed          # categorias, selos e projetos base
.venv/bin/python manage.py criar_admin   # usa ADMIN_EMAIL e ADMIN_PASSWORD do .env
.venv/bin/python manage.py collectstatic --noinput
```

### 4.5 Frontend

```bash
cd /srv/tpm/ong-tpm-frontend
npm ci
npm run build
sudo rsync -a --delete dist/ /var/www/tpm/
```

O arquivo `.env.production` do repositório já define `VITE_API_URL=/api`, que é o certo
para front e back no mesmo domínio. Só mude se separar os dois em domínios diferentes.

### 4.6 Serviço e Nginx

```bash
exit   # voltar para root

cd /srv/tpm/ong-tpm-backend
cp deploy/tpm-api.service /etc/systemd/system/tpm-api.service
systemctl daemon-reload
systemctl enable --now tpm-api
systemctl status tpm-api --no-pager

cp deploy/nginx-tpm.conf /etc/nginx/sites-available/tpm
ln -s /etc/nginx/sites-available/tpm /etc/nginx/sites-enabled/tpm
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

Teste local antes de mexer no DNS:

```bash
curl -i http://127.0.0.1:8000/api/health/     # {"status":"ok","banco":"ok"}
curl -I http://127.0.0.1/                     # 200, servido pelo Nginx
```

---

## Passo 5 — DNS e certificado

**A ordem aqui importa.** Faça exatamente nesta sequência.

### 5.1 Apontar o DNS sem proxy

No painel da Cloudflare, em **DNS → Records**:

| Tipo | Nome | Conteúdo | Proxy |
|---|---|---|---|
| A | `@` | IP do VPS | **DNS only** (nuvem cinza) |
| A | `www` | IP do VPS | **DNS only** (nuvem cinza) |

O proxy fica desligado agora porque o Let's Encrypt precisa alcançar o servidor
diretamente para validar o domínio.

### 5.2 Emitir o certificado

Espere o DNS propagar (`dig tpmtodasparaomar.org +short` tem que devolver o IP do VPS) e rode:

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d tpmtodasparaomar.org -d www.tpmtodasparaomar.org
```

O certbot edita o arquivo do Nginx sozinho, adicionando o bloco `443` e o redirect de
`80`. A renovação automática já vem configurada — confira com `certbot renew --dry-run`.

### 5.3 Ligar o proxy da Cloudflare

1. Em **SSL/TLS → Overview**, escolha **Full (strict)**.
2. Só então volte no DNS e mude os dois registros para **Proxied** (nuvem laranja).

> **Armadilha:** se deixar o modo em **Flexible**, a Cloudflare fala HTTP com o seu
> servidor, o Django (com `DEBUG=False`) responde com redirect para HTTPS, a Cloudflare
> refaz a requisição em HTTP e o site entra em **loop infinito de redirecionamento**.
> Se isso acontecer, o modo SSL é o primeiro lugar para olhar.

### 5.4 Monitor de uptime

Cadastre um monitor gratuito (UptimeRobot, Better Stack) apontando para
`https://tpmtodasparaomar.org/api/health/` a cada 5 minutos.

Duas vantagens: você é avisado se o site cair, e o banco do Supabase não entra em pausa
por inatividade — o plano gratuito suspende projetos parados por 7 dias.

---

## Atualizações depois do primeiro deploy

Todo o processo virou um script:

```bash
su - tpm
cd /srv/tpm/ong-tpm-backend
./deploy/deploy.sh
```

Ele puxa os dois repositórios, instala dependências novas, roda as migrations, compila o
frontend, publica em `/var/www/tpm`, reinicia o Gunicorn e confere o `/api/health/` no fim.

---

## Quando algo der errado

| Sintoma | Onde olhar |
|---|---|
| Site em loop de redirecionamento | SSL/TLS da Cloudflare em **Flexible** → troque para **Full (strict)** |
| `502 Bad Gateway` | `systemctl status tpm-api` e `journalctl -u tpm-api -n 50` |
| `500` em qualquer rota | `journalctl -u tpm-api -f` — quase sempre variável faltando no `.env` |
| API não conecta no banco | Está usando o **Transaction pooler** (`6543`) ou a conexão direta só-IPv6. Troque pelo **Session pooler** |
| Foto some depois do redeploy | `S3_BUCKET` vazio → está gravando no disco. Preencha as variáveis do Storage |
| Foto sobe mas não aparece | Bucket não está **Public**, ou `S3_PUBLIC_URL` está errado |
| `413 Request Entity Too Large` | `client_max_body_size` no Nginx menor que o upload |
| `DisallowedHost` | Domínio faltando em `DJANGO_ALLOWED_HOSTS` |
| CSS do `/admin` quebrado | Faltou `collectstatic`, ou o `alias` de `/static/` aponta para o lugar errado |
| Recuperação de senha não chega | `EMAIL_BACKEND` ainda é o de console — configure SMTP |

Logs úteis:

```bash
journalctl -u tpm-api -f              # aplicação
tail -f /var/log/nginx/tpm-error.log  # nginx
```

---

## Pendências conhecidas

- **E-mail transacional**: enquanto o `EMAIL_BACKEND` for o de console, o link de
  recuperação de senha só aparece no log do servidor. Resend e Brevo têm plano gratuito
  suficiente para o volume da ONG.
- **Backup do banco**: o plano gratuito do Supabase não faz backup automático com
  retenção. Vale um `pg_dump` semanal via cron enquanto não houver plano pago.
- **Gateway de pagamento**: as doações entram como pendentes e a equipe confirma no
  painel. Quando o gateway for escolhido, o campo `gateway_ref` já existe no modelo.
