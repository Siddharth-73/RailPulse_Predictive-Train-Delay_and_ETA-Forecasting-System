# Deploying RailPulse to Oracle Cloud (`railpulse.n3ro.in`)

You can host **both** the React/Nginx frontend and the Django/Gunicorn/Celery/Redis backend on a single **Oracle Cloud Always Free** VM, with **Neon PostgreSQL** as the managed database.

---

## 1. Create the Oracle Cloud VM

1. Sign in to **Oracle Cloud Console** → **Compute** → **Instances** → **Create Instance**.
2. **Image:** `Ubuntu 24.04` (Minimal or Standard).
3. **Shape (Important):**
   - Choose **Ampere (`VM.Standard.A1.Flex`)** (Always Free up to 4 OCPUs / 24 GB RAM). Allocate **2 OCPU + 8 GB RAM** (or 12 GB RAM).
   - *(Avoid the 1 GB Micro shape because scikit-learn + Gunicorn + Celery + Redis need > 1 GB RAM.)*
4. **SSH Keys:** Download or paste your SSH public key.
5. **Networking / Ingress Rules:**
   In your VCN's **Default Security List** → **Add Ingress Rules**:
   - Source CIDR `0.0.0.0/0`, Protocol `TCP`, Destination Port `80`
   - Source CIDR `0.0.0.0/0`, Protocol `TCP`, Destination Port `443`

---

## 2. Point `railpulse.n3ro.in` to Your VM

In your DNS provider for `n3ro.in` (e.g., **Cloudflare**):
- Create an **A record**:
  - **Name:** `railpulse`
  - **IPv4 address:** `<YOUR_ORACLE_VM_PUBLIC_IP>`
  - **Proxy status (if using Cloudflare):** **Proxied**. Set Cloudflare SSL/TLS mode to **Full (strict)** and install a Cloudflare Origin Certificate using the steps below. Do not use Flexible mode; it leaves Cloudflare-to-origin traffic unencrypted.

*(If not using Cloudflare proxy, you can set DNS-only and run Caddy/Certbot on the host for Let's Encrypt HTTPS.)*

---

## 3. Install Docker & Open Firewall on the VM

SSH into your Oracle VM:
```sh
ssh ubuntu@<YOUR_ORACLE_VM_PUBLIC_IP>
```

Install Docker & Docker Compose:
```sh
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
```

Oracle Ubuntu images block ports 80/443 in `iptables` by default. Open them:
```sh
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

---

## 4. Clone Repo, Copy ML Model & Configure `.env`

On the VM:
```sh
git clone <YOUR_GITHUB_REPO_URL> RailPulse
cd RailPulse
mkdir -p ml/artifacts ml/data/raw
```

Create `deployment/certs/` on the VM and place the Cloudflare Origin Certificate and private key there as `origin.pem` and `origin.key` (restrict the key file to root and the deployment user). The frontend container enables its HTTPS listener only when both files are present. Cloudflare must connect to origin port 443.

From your **Mac** (in another terminal), upload the trained model artifact and (optionally) one Parquet file for seeding trains:
```sh
scp /Users/Nero/Desktop/RailPulse/ml/artifacts/next_station_delay.joblib ubuntu@<YOUR_ORACLE_VM_PUBLIC_IP>:~/RailPulse/ml/artifacts/
scp /Users/Nero/Desktop/RailPulse/ml/data/raw/2026-11-22.parquet ubuntu@<YOUR_ORACLE_VM_PUBLIC_IP>:~/RailPulse/ml/data/raw/
```

The raw data directory is mounted read-only into the backend container for the admin seeding action.

Create `.env` on the VM (`nano .env`):
```env
DJANGO_SECRET_KEY=<generate-a-long-random-50-char-secret>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=railpulse.n3ro.in,localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://railpulse.n3ro.in
FRONTEND_BASE_URL=https://railpulse.n3ro.in
ADMIN_EMAIL=sharmasiddharth7373@gmail.com

DATABASE_URL=<your-neon-postgresql-connection-string-with-sslmode=require>
REDIS_URL=redis://redis:6379/0

RESEND_API_KEY=<your-resend-key>
DEFAULT_FROM_EMAIL=<verified-sender@n3ro.in>
RESEND_SMTP_PORT=587

RAILRADAR_BASE_URL=https://api.railradar.in
RAILRADAR_API_KEY=<your-railradar-key>
RAILRADAR_MONTHLY_QUOTA=100
RAILRADAR_QUOTA_SAFETY_LIMIT=80
RAILRADAR_CACHE_SECONDS=540
```

---

## 5. Launch the Full Stack

```sh
docker compose up -d --build
```

Create your admin superuser (if not already in Neon) and verify containers:
```sh
docker compose ps
docker compose exec backend python manage.py createsuperuser
```

Enable Cloudflare **Always Use HTTPS** after confirming the origin certificate is active, then open **`https://railpulse.n3ro.in`**.
