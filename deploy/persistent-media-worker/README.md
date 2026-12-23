# Persistent FFmpeg media worker

This is the first persistent-host worker lane for General AI. It is not a
Colab notebook, quick tunnel, or temporary runtime.

## Capabilities

- `voice-effects`: offline FFmpeg pitch/EQ effects. This is not voice cloning.
- `shorts`: MP4 slideshow assembly with optional audio and SRT captions.

The worker uses a small CPU-only image; it does not install FaceFusion or GPU
libraries. On startup it registers with the stable Cloudflare control plane
and sends a heartbeat every 45 seconds. The manager health-probes the worker
before dispatching jobs.

## Persistent HTTPS ingress

The Compose stack includes a pinned Caddy gateway. Caddy obtains and renews a
public TLS certificate automatically and proxies HTTPS traffic to the worker.
No temporary tunnel is used.

The persistent host must have:
- Docker Engine and Docker Compose.
- A stable public IP and a DNS A record pointing `WORKER_DOMAIN` to that IP.
- Inbound TCP ports 80 and 443 open in the host firewall and cloud network rules.
- Manager registration secret and a distinct worker API key.

## Start

Copy `.env.example` to `.env`, set the domain and secrets, then run:

```sh
docker compose -f docker-compose.media-worker.yml up -d --build
docker compose -f docker-compose.media-worker.yml logs -f media-worker
```

Verify `https://$WORKER_DOMAIN/health`, then inspect the manager's authenticated
`/pool/registry` and `/api/capabilities`. A local health check alone does not
prove manager registration or successful inference.

## Provisioning boundary

The repository does not yet contain verified persistent-host credentials,
network identifiers, or a confirmed free VM allocation. This stack configures
the service and HTTPS ingress but does not claim a cloud VM has been created.
It must not fall back to Colab, trycloudflare, or paid infrastructure.
