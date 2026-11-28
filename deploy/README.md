# 服务器部署（Nginx + IP 直连）

面向阿里云 ECS（Ubuntu 22.04 / 24.04，2C2G 起），一台机器同时跑：

```text
桌面应用
   │  http://120.79.177.105/api/v1
   ▼
Nginx :80  ──反代──▶  uvicorn 127.0.0.1:8100
                            │
                            └── PostgreSQL 16 + pgvector 127.0.0.1:5432（Docker）
```

公网只开两个端口：

| 端口 | 用途 | 是否对公网 |
| --- | --- | --- |
| 22 | SSH | 是（建议限制来源 IP） |
| 80 | HTTP / Nginx | 是 |
| 8100 | uvicorn | 否，只监听 `127.0.0.1` |
| 5432 | PostgreSQL | 否，只监听 `127.0.0.1` |

## 0. 前置检查

- 服务器是 Ubuntu 22.04 / 24.04，能用 root 或 sudo；
- 仓库是公开的：<https://github.com/Jtanfa/cuotimiao>，服务器可以直接 `git clone`；
- 准备好 DeepSeek API Key；
- 本机代码已经推到 GitHub `main`（服务器拉的是远端）：

  ```bash
  cd /Users/tanfa/Desktop/project/cuotimiao
  git push origin main
  ```

## 1. 配置安全组

阿里云控制台 → ECS → 安全组 → 入方向，只保留两条：

| 协议 | 端口 | 来源 | 说明 |
| --- | --- | --- | --- |
| TCP | 22 | 你的公网 IP `/32` | SSH |
| TCP | 80 | 你的公网 IP `/32`，或 `0.0.0.0/0` | API |

- **删除** 之前放行的 `8100` 和 `5432`；
- 应用层已经没有 IP 白名单，建议把 80 的来源限制成自己的公网 IP（换网络时改这一条即可）；
- 如果服务器上 `ufw` 是开启状态，脚本会自动补 22/80；默认不会主动开启 ufw。

## 2. 上传部署脚本

在本机执行（脚本很小，直接 scp 最省事）：

```bash
cd /Users/tanfa/Desktop/project/cuotimiao
scp deploy/deploy.sh root@120.79.177.105:/root/deploy.sh
```

## 3. 首次部署

登录服务器：

```bash
ssh root@120.79.177.105
```

执行（把两个值换成你自己的）：

```bash
sudo DB_PASSWORD='你的数据库密码' \
     DEEPSEEK_API_KEY='sk-你的Key' \
     bash /root/deploy.sh
```

说明：

- **不传 `DB_PASSWORD` 也可以**：脚本会随机生成一个强密码，保存在
  `/srv/cuotimiao/db/.db_password`（权限 600），重复执行会继续使用它；
- 想固定成自己的密码就传 `DB_PASSWORD`，脚本会同步修改数据库用户密码并写进 `.env`；
- `DEEPSEEK_API_KEY` 第一次必须传；之后重复执行会从已有 `.env` 里读取，不用再传。

脚本会依次完成：

1. 安装 `curl git nginx ufw`、Docker（含 compose 插件）、Python 3.11+；
2. 配置 Docker 国内镜像加速（仅在 `/etc/docker/daemon.json` 不存在时写入）；
3. 2C2G 机器自动创建 2G swap；
4. 创建 `cuotimiao` 用户和 `/srv/cuotimiao` 目录；
5. clone / 更新代码到 `/srv/cuotimiao/app`；
6. 用 Docker 启动 PostgreSQL 16 + pgvector，端口只绑 `127.0.0.1`；
7. 创建 `.venv`、安装后端依赖；
8. 生成 `/srv/cuotimiao/app/backend/.env`（权限 600）；
9. 执行 `alembic upgrade head`；
10. 写 systemd 服务 `cuotimiao-backend.service`（`127.0.0.1:8100 --workers 1`）；
11. 写 Nginx 站点 `/etc/nginx/sites-available/cuotimiao`，监听 80；
12. 本机健康检查，失败时打印后端日志。

## 4. 验证

在服务器上：

```bash
curl http://127.0.0.1/health
curl http://120.79.177.105/health
curl http://120.79.177.105/api/v1/subjects
systemctl status cuotimiao-backend nginx
journalctl -u cuotimiao-backend -n 50 --no-pager
```

在本机浏览器或桌面端确认：

- `http://120.79.177.105/health` 返回 `{"code":0,...}`；
- `http://120.79.177.105/docs` 能打开 Swagger；
- 上传图片识别能在 30 秒内返回；
- 聊天能回复、工具调用正常、待确认录入能点「确认录入」。

## 5. 重新打包客户端

服务端地址从 `:8100` 变成了 80，客户端必须重新构建：

```bash
VITE_API_BASE_URL=http://120.79.177.105/api/v1 npm run tauri build
```

Windows（GitHub Actions）把 `VITE_API_BASE_URL` 改成同一个值后再出包。

> 这个地址是构建时写死的，以后换服务器或端口都要重新打包。

## 6. 以后升级

本机推送代码：

```bash
git push origin main
```

服务器上再跑一次同一个脚本：

```bash
sudo bash /root/deploy.sh
```

会执行：拉代码 → 装依赖 → `alembic upgrade head` → 重启后端。`.env`、数据库数据卷、聊天检查点都会保留。

## 7. 常用运维

```bash
# 后端日志
journalctl -u cuotimiao-backend -f
journalctl -u cuotimiao-backend -n 200 --no-pager

# Nginx 日志
tail -f /var/log/nginx/cuotimiao.access.log
tail -f /var/log/nginx/cuotimiao.error.log

# 数据库
docker exec -it cuotimiao-db psql -U cuotimiao -d cuotimiao -c '\dt'

# 数据库密码
cat /srv/cuotimiao/db/.db_password

# 资源
free -h
docker stats --no-stream
```

备份：

```bash
mkdir -p /srv/cuotimiao/backup

# 数据库
docker exec cuotimiao-db pg_dump -U cuotimiao -Fc cuotimiao \
  > /srv/cuotimiao/backup/cuotimiao-$(date +%F).dump

# 聊天检查点等本地数据
tar czf /srv/cuotimiao/backup/cuotimiao-data-$(date +%F).tgz \
  -C /srv/cuotimiao/app/backend data
```

## 8. 常见问题

| 现象 | 排查 |
| --- | --- |
| 外网打不开 `http://IP/health` | 安全组是否放行 80、`ufw status`、`systemctl status nginx` |
| 80 端口被拦截 / 返回奇怪页面 | 大陆机器 80 可能受备案策略影响；改 `HTTP_PORT=8080` 重跑，安全组加 8080，客户端地址带 `:8080` |
| 502 Bad Gateway | `systemctl status cuotimiao-backend`，`journalctl -u cuotimiao-backend -n 100` |
| 上传返回 413 | Nginx `client_max_body_size` 已设 12m；图片不要超过 10MB |
| 聊天 504 | Nginx `proxy_read_timeout` 已设 120s；检查 DeepSeek 出网 |
| `13001` 识别忙 | 上一道题还在识别，等 30 秒超时或处理结束 |
| `15003` 聊天不可用 | DeepSeek Key / 模型名 / 服务器出网 |
| 重启后待确认录入消失 | 聊天检查点在 `backend/data/chat_checkpoints.sqlite`，确认磁盘持久化且只开 `--workers 1` |
| 数据库认证失败 | `.env` 里的密码是 URL 编码后的值；以 `/srv/cuotimiao/db/.db_password` 为准 |
| 客户端请求被 CORS 拦 | `CORS_ORIGINS` 必须包含 `tauri://localhost` 和 `http://tauri.localhost` |

## 9. 安全提醒

- 目前是 **HTTP 明文**（没有域名和证书），聊天内容、题目图片会明文经过公网，公共 Wi-Fi 下不建议使用；
- 应用层没有 token，**安全组来源 IP 是唯一门禁**，不要长期对 `0.0.0.0/0` 放开；
- DeepSeek Key 和数据库密码只存在服务器 `.env` / `.db_password`，不要提交进仓库；
- 数据库容器只绑 `127.0.0.1`，任何时候都不要把 5432 开到公网。
