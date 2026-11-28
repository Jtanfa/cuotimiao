#!/usr/bin/env bash
# 错题喵后端一键部署：Ubuntu 22.04/24.04 + Nginx + PostgreSQL(pgvector) + systemd
#
# 用法：
#   sudo DEEPSEEK_API_KEY=sk-xxx bash deploy.sh
#
# 升级：把代码推到 GitHub 后，在服务器上再执行一次即可
#   （拉代码 -> 装依赖 -> 迁移 -> 重启）。
#
# 端口：
#   公网只开 22(SSH) + 80(HTTP)
#   Nginx :80 反代 127.0.0.1:8100
#   PostgreSQL 只监听 127.0.0.1:5432
set -Eeuo pipefail
trap 'echo "[失败] 第 $LINENO 行执行出错，请查看上面的输出" >&2' ERR

APP_USER="${APP_USER:-cuotimiao}"
APP_DIR="${APP_DIR:-/srv/cuotimiao/app}"
DATA_ROOT="${DATA_ROOT:-/srv/cuotimiao}"
REPO_URL="${REPO_URL:-https://github.com/Jtanfa/cuotimiao.git}"
BRANCH="${BRANCH:-main}"
SERVER_IP="${SERVER_IP:-120.79.177.105}"
HTTP_PORT="${HTTP_PORT:-80}"
API_PORT="${API_PORT:-8100}"
DB_NAME="${DB_NAME:-cuotimiao}"
DB_USER="${DB_USER:-cuotimiao}"
# 不写死密码：优先用环境变量，其次读上次生成的，最后随机生成一个
DB_PASSWORD="${DB_PASSWORD:-}"
DB_PORT="${DB_PORT:-5432}"
DEEPSEEK_API_KEY="${DEEPSEEK_API_KEY:-}"
DEEPSEEK_BASE_URL="${DEEPSEEK_BASE_URL:-https://api.deepseek.com}"
ENABLE_SWAP="${ENABLE_SWAP:-1}"
ENABLE_UFW="${ENABLE_UFW:-0}"

ENV_FILE="$APP_DIR/backend/.env"
SERVICE_FILE="/etc/systemd/system/cuotimiao-backend.service"
NGINX_SITE="/etc/nginx/sites-available/cuotimiao"
DB_COMPOSE="$DATA_ROOT/db/docker-compose.yml"
DB_SECRET_FILE="$DATA_ROOT/db/.db_password"

log() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31m[错误] %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "请用 root 运行：sudo DEEPSEEK_API_KEY=sk-xxx bash $0"
export DEBIAN_FRONTEND=noninteractive

log "1/10 安装系统依赖"
apt-get update -y
apt-get install -y ca-certificates curl git nginx ufw

PY=python3
if ! $PY -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
  apt-get install -y software-properties-common
  add-apt-repository -y ppa:deadsnakes/ppa
  apt-get update -y
  apt-get install -y python3.11 python3.11-venv
  PY=python3.11
fi

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker
docker compose version >/dev/null 2>&1 || die "docker compose 插件不可用，请先安装 docker-compose-plugin"

if [[ ! -f /etc/docker/daemon.json ]]; then
  cat >/etc/docker/daemon.json <<'JSON'
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run"
  ],
  "max-concurrent-downloads": 10,
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
JSON
  systemctl restart docker
fi

if [[ "$ENABLE_SWAP" == "1" && ! -f /swapfile ]]; then
  log "1.1 创建 2G swap（2C2G 机器建议保留）"
  fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
  echo 'vm.swappiness=10' >/etc/sysctl.d/99-cuotimiao-swap.conf
  sysctl -q -p /etc/sysctl.d/99-cuotimiao-swap.conf
fi

log "2/10 创建用户和目录"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
  getent group "$APP_USER" >/dev/null || groupadd "$APP_USER"
  useradd -m -s /bin/bash -g "$APP_USER" "$APP_USER"
fi
install -d -o "$APP_USER" -g "$APP_USER" -m 755 \
  "$DATA_ROOT" "$DATA_ROOT/db" "$DATA_ROOT/backup" "$APP_DIR"

log "3/10 拉取代码"
if [[ -d "$APP_DIR/.git" ]]; then
  sudo -H -u "$APP_USER" git -C "$APP_DIR" fetch --prune origin "$BRANCH"
  sudo -H -u "$APP_USER" git -C "$APP_DIR" reset --hard "origin/$BRANCH"
else
  if [[ -n "$(ls -A "$APP_DIR" 2>/dev/null)" ]]; then
    die "$APP_DIR 已存在且不是 git 仓库，请先清空或改 APP_DIR"
  fi
  sudo -H -u "$APP_USER" git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
fi

log "4/10 启动 PostgreSQL（pgvector，仅监听 127.0.0.1）"
if [[ -z "$DB_PASSWORD" ]]; then
  if [[ -s "$DB_SECRET_FILE" ]]; then
    DB_PASSWORD="$(cat "$DB_SECRET_FILE")"
  else
    DB_PASSWORD="$($PY -c 'import secrets; print(secrets.token_urlsafe(18))')"
  fi
fi
printf '%s' "$DB_PASSWORD" >"$DB_SECRET_FILE"
chmod 600 "$DB_SECRET_FILE"

cat >"$DB_COMPOSE" <<YAML
services:
  db:
    image: pgvector/pgvector:pg16
    container_name: cuotimiao-db
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${DB_NAME}
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: "${DB_PASSWORD}"
    ports:
      - "127.0.0.1:${DB_PORT}:5432"
    volumes:
      - cuotimiao_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${DB_USER} -d ${DB_NAME}"]
      interval: 5s
      timeout: 5s
      retries: 20

volumes:
  cuotimiao_pgdata:
    name: cuotimiao_pgdata
YAML
chmod 600 "$DB_COMPOSE"

docker compose -f "$DB_COMPOSE" up -d
for _ in $(seq 1 30); do
  [[ "$(docker inspect -f '{{.State.Health.Status}}' cuotimiao-db 2>/dev/null || true)" == "healthy" ]] && break
  sleep 2
done
[[ "$(docker inspect -f '{{.State.Health.Status}}' cuotimiao-db 2>/dev/null || true)" == "healthy" ]] \
  || die "PostgreSQL 未就绪，查看：docker compose -f $DB_COMPOSE logs"

# 已有数据卷时 compose 里的密码不会自动生效，这里强制对齐一次
DB_PASSWORD_SQL="${DB_PASSWORD//\'/\'\'}"
docker exec cuotimiao-db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" \
  -c "ALTER USER \"$DB_USER\" WITH PASSWORD '$DB_PASSWORD_SQL';" >/dev/null

log "5/10 准备 Python 环境"
if [[ ! -x "$APP_DIR/backend/.venv/bin/python" ]]; then
  sudo -H -u "$APP_USER" "$PY" -m venv "$APP_DIR/backend/.venv"
fi
sudo -H -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install --upgrade pip wheel >/dev/null
sudo -H -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -e "$APP_DIR/backend"
install -d -o "$APP_USER" -g "$APP_USER" \
  "$APP_DIR/backend/data/tmp/recognition" \
  "$APP_DIR/backend/data/uploads/recognition"

log "6/10 生成 .env"
# 重复执行时保留已有的 DeepSeek Key，也可以用环境变量强制覆盖
if [[ -z "$DEEPSEEK_API_KEY" && -f "$ENV_FILE" ]]; then
  DEEPSEEK_API_KEY="$(grep -E '^DEEPSEEK_API_KEY=' "$ENV_FILE" | head -1 | cut -d= -f2- || true)"
fi
[[ -n "$DEEPSEEK_API_KEY" ]] || die "缺少 DeepSeek Key：sudo DEEPSEEK_API_KEY=sk-xxx bash $0"

# 数据库密码里的 @ 等字符必须 URL 编码，否则连接串会被截断
DB_PASSWORD_ENC="$($PY -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$DB_PASSWORD")"

cat >"$ENV_FILE" <<ENV
APP_ENV=prod
APP_TIMEZONE=Asia/Shanghai
DATABASE_URL=postgresql+psycopg://${DB_USER}:${DB_PASSWORD_ENC}@127.0.0.1:${DB_PORT}/${DB_NAME}

CORS_ORIGINS=tauri://localhost,https://tauri.localhost,http://tauri.localhost

RECOGNITION_PROVIDER=deepseek
DEEPSEEK_BASE_URL=${DEEPSEEK_BASE_URL}
DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
DEEPSEEK_VISION_MODEL=deepseek-flash
DEEPSEEK_OCR_ENABLED=true
DEEPSEEK_OCR_PURPOSE=text_recognition
DEEPSEEK_THINKING=false
RECOGNITION_TIMEOUT_SECONDS=30
VISION_MAX_IMAGE_MB=10
VISION_KEEP_ORIGINAL=false

CHAT_PROVIDER=deepseek
DEEPSEEK_CHAT_MODEL=deepseek-flash
DEEPSEEK_CHAT_THINKING=false
CHAT_TIMEOUT_SECONDS=90
CHAT_HISTORY_LIMIT=20
CHAT_MAX_TOOL_ROUNDS=4
CHAT_CHECKPOINT_PATH=${APP_DIR}/backend/data/chat_checkpoints.sqlite

UPLOAD_TMP_DIR=${APP_DIR}/backend/data/tmp/recognition
UPLOAD_DIR=${APP_DIR}/backend/data/uploads/recognition
LOG_LEVEL=INFO
ENV
chown "$APP_USER:$APP_USER" "$ENV_FILE"
chmod 600 "$ENV_FILE"

log "7/10 数据库迁移"
sudo -H -u "$APP_USER" bash -c "cd '$APP_DIR/backend' && set -a && . ./.env && set +a && .venv/bin/alembic upgrade head"

log "8/10 配置 systemd"
cat >"$SERVICE_FILE" <<UNIT
[Unit]
Description=cuotimiao backend
After=network.target docker.service
Requires=docker.service

[Service]
Type=simple
User=${APP_USER}
Group=${APP_USER}
WorkingDirectory=${APP_DIR}/backend
EnvironmentFile=${ENV_FILE}
ExecStart=${APP_DIR}/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port ${API_PORT} --workers 1
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now cuotimiao-backend
systemctl restart cuotimiao-backend

log "9/10 配置 Nginx"
rm -f /etc/nginx/sites-enabled/default
cat >"$NGINX_SITE" <<NGINX
server {
    listen ${HTTP_PORT} default_server;
    listen [::]:${HTTP_PORT} default_server;
    server_name _;

    # 识别图片最大 10MB，留一点 multipart 余量
    client_max_body_size 12m;

    access_log /var/log/nginx/cuotimiao.access.log;
    error_log  /var/log/nginx/cuotimiao.error.log;

    location / {
        proxy_pass http://127.0.0.1:${API_PORT};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 10s;
        # 聊天最长 90 秒，这里给足余量
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }
}
NGINX
ln -sfn "$NGINX_SITE" /etc/nginx/sites-enabled/cuotimiao
nginx -t
systemctl enable --now nginx
systemctl reload nginx

if [[ "$ENABLE_UFW" == "1" ]]; then
  ufw allow OpenSSH
  ufw allow "${HTTP_PORT}/tcp"
  ufw --force enable
elif ufw status 2>/dev/null | grep -q '^Status: active'; then
  # 已经开着 ufw 的机器补一下规则，避免 Nginx 起不来
  ufw allow OpenSSH
  ufw allow "${HTTP_PORT}/tcp"
fi

log "10/10 健康检查"
for _ in $(seq 1 30); do
  curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null \
  || { journalctl -u cuotimiao-backend -n 50 --no-pager; die "后端未启动"; }
curl -fsS "http://127.0.0.1:${HTTP_PORT}/health" >/dev/null \
  || die "Nginx 反代失败，检查 nginx -t 和错误日志"

if [[ "$HTTP_PORT" == "80" ]]; then BASE_URL="http://${SERVER_IP}"; else BASE_URL="http://${SERVER_IP}:${HTTP_PORT}"; fi
printf '\n\033[1;32m部署完成\033[0m\n'
printf '  健康检查：%s/health\n' "$BASE_URL"
printf '  API 地址：%s/api/v1\n' "$BASE_URL"
printf '  日志：journalctl -u cuotimiao-backend -f\n'
printf '\n安全组只需要放行：22(SSH) + %s(HTTP)，不要开 8100 和 5432\n' "$HTTP_PORT"
