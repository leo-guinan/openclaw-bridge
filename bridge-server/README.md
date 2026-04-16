# Bridge Server Deployment

VPS: arc-vps (5.161.247.95)

## Fresh Deploy

```bash
ssh arc-vps

# Create directory and venv
mkdir -p /opt/bridge-server
python3 -m venv /opt/bridge-server/venv
/opt/bridge-server/venv/bin/pip install flask

# Copy bridge code
scp bridge-server/bridge.py arc-vps:/opt/bridge-server/

# Start with PM2
PORT=7890 pm2 start /opt/bridge-server/venv/bin/python \
  --name openclaw-bridge -- /opt/bridge-server/bridge.py
pm2 save
```

## Upgrade from hermes-relay

The bridge server is backwards-compatible with hermes-relay endpoints. To migrate:

```bash
# Stop old relay
pm2 stop hermes-relay

# Deploy new bridge
scp bridge-server/bridge.py arc-vps:/opt/bridge-server/

# Start bridge (same port)
PORT=7890 pm2 start /opt/bridge-server/venv/bin/python \
  --name openclaw-bridge -- /opt/bridge-server/bridge.py
pm2 save
```

The old `/hermes-relay/*` endpoints are aliased to `/bridge/*` so existing
hermes-relay daemon continues working without changes.

## Nginx

Already configured at `arc.metaspn.network/hermes-relay/`. Add bridge location:

```nginx
location /bridge/ {
    proxy_pass http://127.0.0.1:7890/bridge/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

## Verify

```bash
curl https://arc.metaspn.network/bridge/health
# Expected: {"status":"ok","messages_pending":0,...}
```

## Monitoring

```bash
pm2 logs openclaw-bridge --lines 30
pm2 restart openclaw-bridge
```
