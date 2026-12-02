# OBLIX: running it on the server

This file has two parts:

- **Part A: first-time server setup.** Done once, in order.
- **Part B: updating the server after a code change.** Done every time. [Go straight to Part B](#part-b-after-a-code-change-every-time)

## At a glance

| What | Value |
|---|---|
| Domain | `https://oblix.travomapping.com` (API: `https://oblix.travomapping.com/api/...`) |
| Server user | `ubuntu` |
| Project folder | `/var/www/ScriptEngine/Python-Application/oblix` |
| Backend (FastAPI) | `127.0.0.1:8019`, service `oblix-backend` |
| Frontend (Next.js dashboard) | `127.0.0.1:3019`, service `oblix-frontend` |
| nginx file | `/etc/nginx/sites-available/oblix.travomapping.com` |
| Backend settings | `backend/.env` (same DB and same keys as the local PC) |
| Frontend settings | `frontend/.env.local` |

Only ports 80 and 443 are open to the outside. Ports 8019 and 3019 are reachable only inside the server, and nginx forwards requests to them.

### Using nano

- **Paste:** right-click, or `Ctrl+Shift+V`.
- **Save:** `Ctrl+O`, then `Enter`.
- **Exit:** `Ctrl+X`.

### Never do these

- **`python -m app.cli generate-secrets`:** the local PC and the server share one DB and one set of keys. New keys would break every stored supplier credential and every client token.
- **`python -m app.cli create-admin`:** the admin already exists in the DB.
- **`sudo git pull`:** it makes root the owner of the files. Always run `git pull` without `sudo`.

---

## Part A: first-time server setup

### A1. Prerequisites

```bash
sudo apt update
sudo apt install -y git nginx python3-venv
python3 --version     # 3.12 or newer
node -v               # 20.9 or newer (this server has v20.20.2 from nvm)
```

Two more things must be in place:

- **DNS:** the A record for `oblix.travomapping.com` must point to the server's IP. These two commands should print the same IP:
  ```bash
  curl -4 -s https://ifconfig.me; echo
  getent hosts oblix.travomapping.com
  ```
- **Database:** the server's public IP must be in the OVH database's **Authorized IPs**.

### A2. Get the code

```bash
cd /var/www/ScriptEngine/Python-Application
sudo git clone https://github.com/RoknuzzamanRokon/oblix.git
sudo chown -R ubuntu:ubuntu /var/www/ScriptEngine/Python-Application/oblix
```

`/var/www` is owned by root, so the clone needs `sudo`. The `chown` hands the folder to the ubuntu user, so `git pull` and every later command run without `sudo`.

### A3. Backend: Python environment and `.env`

```bash
cd /var/www/ScriptEngine/Python-Application/oblix/backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

Then create the `.env` file:

```bash
nano /var/www/ScriptEngine/Python-Application/oblix/backend/.env
```

Copy the local PC's `backend/.env` and paste it in unchanged. The key names are listed in `backend/.env.example`, for example `OBLIX_ENVIRONMENT`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `OBLIX_TOKEN_PEPPER`, `OBLIX_ENCRYPTION_KEYS` and `OBLIX_ACTIVE_KEY_VERSION`. Keep `OBLIX_ENVIRONMENT=development` for now. You switch it in A9, once HTTPS works.

Save, then run:

```bash
cd /var/www/ScriptEngine/Python-Application/oblix/backend
chmod 600 .env
.venv/bin/alembic upgrade head      # changes nothing if the DB is already up to date
```

### A4. Frontend: build

```bash
nano /var/www/ScriptEngine/Python-Application/oblix/frontend/.env.local
```

Paste this one line:

```
OBLIX_BACKEND_URL=http://127.0.0.1:8019
```

Save, then build:

```bash
cd /var/www/ScriptEngine/Python-Application/oblix/frontend
npm ci
npm run build
```

`.env.local` must exist **before** the build, because the build reads this address.

### A5. Backend service (systemd)

```bash
sudo nano /etc/systemd/system/oblix-backend.service
```

Paste this exactly:

```ini
[Unit]
Description=OBLIX backend (FastAPI)
After=network-online.target
Wants=network-online.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/ScriptEngine/Python-Application/oblix/backend
ExecStart=/var/www/ScriptEngine/Python-Application/oblix/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8019 --no-access-log
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Save, then start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable oblix-backend
sudo systemctl restart oblix-backend
sleep 5
sudo systemctl status oblix-backend --no-pager
curl http://127.0.0.1:8019/api/v1/health/ready     # {"status":"ok","database":"ok"}
```

### A6. Frontend service (systemd)

First find node's full path:

```bash
command -v node      # for example: /home/ubuntu/.nvm/versions/node/v20.20.2/bin/node
```

Then open the service file:

```bash
sudo nano /etc/systemd/system/oblix-frontend.service
```

Paste this. The node path at the start of `ExecStart` must match the output of the command above:

```ini
[Unit]
Description=OBLIX frontend (Next.js)
After=network-online.target oblix-backend.service
Wants=network-online.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/ScriptEngine/Python-Application/oblix/frontend
Environment=NODE_ENV=production
ExecStart=/home/ubuntu/.nvm/versions/node/v20.20.2/bin/node /var/www/ScriptEngine/Python-Application/oblix/frontend/node_modules/next/dist/bin/next start -p 3019 -H 127.0.0.1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Save, then start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable oblix-frontend
sudo systemctl restart oblix-frontend
sleep 5
sudo systemctl status oblix-frontend --no-pager
curl -I http://127.0.0.1:3019/login     # HTTP/1.1 200 OK
```

If you later change the node version with nvm, update this `ExecStart` path too, then run `sudo systemctl daemon-reload` and `sudo systemctl restart oblix-frontend`.

### A7. nginx

```bash
sudo nano /etc/nginx/sites-available/oblix.travomapping.com
```

Paste this:

```nginx
server {
    listen 80;
    server_name oblix.travomapping.com;

    client_max_body_size 10m;

    # API -> FastAPI
    location /api/ {
        proxy_pass http://127.0.0.1:8019;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 600s;
        proxy_send_timeout 600s;
        proxy_connect_timeout 20s;
    }

    # Dashboard -> Next.js
    location / {
        proxy_pass http://127.0.0.1:3019;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Save, then enable it:

```bash
sudo ln -sf /etc/nginx/sites-available/oblix.travomapping.com /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo ufw allow 'Nginx Full'
curl http://oblix.travomapping.com/api/v1/health
```

Two settings are deliberate:

- **`X-Forwarded-For $remote_addr`:** the backend takes the first IP in this header as the client's IP. nginx sets the header itself, so nobody can send a fake IP to get around the login limit or mislead the audit log.
- **`600s`:** long supplier searches are not cut off halfway.

### A8. SSL (certbot)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d oblix.travomapping.com --redirect
sudo certbot renew --dry-run
```

Certbot adds the HTTPS (443) block to the A7 nginx file and sets up the redirect from HTTP to HTTPS. The certificate renews automatically.

### A9. Production mode (after HTTPS works)

```bash
nano /var/www/ScriptEngine/Python-Application/oblix/backend/.env
```

Change the line `OBLIX_ENVIRONMENT=development` to `OBLIX_ENVIRONMENT=production`. Do this only in the server's `.env`. The local PC stays on `development`.

Save, then restart:

```bash
sudo systemctl restart oblix-backend
sleep 5
curl https://oblix.travomapping.com/api/v1/health/ready
```

What production mode changes:
- The login cookie works only over HTTPS.
- `/api/docs` is turned off.
- The backend refuses to start if any secret is missing.

### A10. Delete old request logs every day (cron)

```bash
crontab -e
```

Add this line at the end (without `sudo`, so it runs as the ubuntu user):

```
15 3 * * * cd /var/www/ScriptEngine/Python-Application/oblix/backend && ./.venv/bin/python -m app.cli prune-request-logs --days 7 >> /home/ubuntu/oblix-prune.log 2>&1
```

Run `crontab -l` to check that it was saved. Set up the cron job on the server only, not on the local PC, because both use the same DB.

### A11. Final check

```bash
curl https://oblix.travomapping.com/api/v1/health/ready
```

- **Dashboard:** `https://oblix.travomapping.com`. Log in with the existing admin.
- **Postman:** set `baseUrl` to `https://oblix.travomapping.com`, without `/api` at the end.
- **Other apps:** `https://oblix.travomapping.com/api/v1/connections/{supplier}/{operation}`.

---

## Part B: After a code change (every time)

> [!IMPORTANT]
> **Do this part every time you change frontend or backend code.** `git pull` alone does not put the new code live. The backend needs a restart, and the frontend needs a build and then a restart.

### B1. Local PC: push the code to main

```powershell
cd D:\Rokon\ofc_git\oblix
git checkout main
git merge <branch-name>      # if the work is on another branch
git push origin main
```

### B2. Server: pull the new code and see which files changed

```bash
cd /var/www/ScriptEngine/Python-Application/oblix
git pull origin main
git diff --stat HEAD@{1} HEAD      # files changed by this pull
```

### B3. Run the commands that match what changed

> [!TIP]
> **If you are not sure, run all of them.** They are safe to run again and again:
>
> ```bash
> cd /var/www/ScriptEngine/Python-Application/oblix/backend
> .venv/bin/pip install -r requirements.txt
> .venv/bin/alembic upgrade head
> cd ../frontend
> npm ci
> npm run build
> sudo systemctl restart oblix-backend oblix-frontend
> ```

To run only what is needed, match the `git diff --stat` output against this table:

| What changed | What to run |
|---|---|
| `backend/app/...` (Python code) | `sudo systemctl restart oblix-backend` |
| `backend/requirements.txt` | `cd backend && .venv/bin/pip install -r requirements.txt`, then `sudo systemctl restart oblix-backend` |
| `backend/alembic/versions/...` (new migration) | `cd backend && .venv/bin/alembic upgrade head`, then `sudo systemctl restart oblix-backend` |
| `backend/.env` | `sudo systemctl restart oblix-backend` |
| `frontend/src/...` or `frontend/next.config.ts` | `cd frontend && npm run build`, then `sudo systemctl restart oblix-frontend` |
| `frontend/package.json` or `package-lock.json` | `cd frontend && npm ci && npm run build`, then `sudo systemctl restart oblix-frontend` |
| `frontend/.env.local` | `cd frontend && npm run build`, then `sudo systemctl restart oblix-frontend` |
| nginx file | `sudo nginx -t && sudo systemctl reload nginx` |
| `/etc/systemd/system/oblix-*.service` | `sudo systemctl daemon-reload`, then restart that service |
| Only `docs/`, `postman/`, `*.md` | Nothing to do |

A note on migrations: the server and the local PC use the same DB, so running `alembic upgrade head` once updates the DB for both.

### B4. Check that the update worked

```bash
sleep 5
sudo systemctl status oblix-backend oblix-frontend --no-pager
curl https://oblix.travomapping.com/api/v1/health/ready
```

Open the dashboard in the browser and press `Ctrl+Shift+R` so the new frontend loads.

While `npm run build` runs, the dashboard may misbehave for a minute or two. It is back to normal after the frontend restart.

---

## Troubleshooting

### Reading the logs

```bash
sudo journalctl -u oblix-backend -n 100 --no-pager      # last 100 backend lines
sudo journalctl -u oblix-backend -f                     # live (Ctrl+C to stop)
sudo journalctl -u oblix-frontend -n 100 --no-pager
sudo tail -n 50 /var/log/nginx/error.log
```

### Common problems

| What you see | Likely cause and fix |
|---|---|
| **502 Bad Gateway** | The backend or frontend is not running. Check `systemctl status`, then the logs. |
| **504 Gateway Timeout** | nginx's timeout is too short. Check that A7's `proxy_read_timeout 600s` is there: `sudo nginx -T \| grep -A10 "location /api/"`. |
| Permission error on `git pull` | `sudo chown -R ubuntu:ubuntu /var/www/ScriptEngine/Python-Application/oblix`, then `git pull` again (without sudo). |
| Pulled, but the dashboard shows nothing new | `npm run build` and `sudo systemctl restart oblix-frontend` were skipped, or the browser cache is stale (`Ctrl+Shift+R`). |
| Backend won't start, DB error in the log | Check that the server's IP is in OVH's Authorized IPs and that `DB_*` in `.env` is correct. |
| Login doesn't work | In production mode, login works only over HTTPS. Open the site with `https://`. |
| `OPERATION_NOT_SUPPORTED` on a supplier call | In the dashboard, open Suppliers, then that supplier, then Capabilities, and turn on availability or content. |
