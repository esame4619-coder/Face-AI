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

## Requirements

- Persistent Linux host with Docker Compose.
- Stable public HTTPS origin for the worker. The Compose service binds to
  loopback; terminate TLS with a persistent reverse proxy.
- Manager registration secret and a distinct worker API key.
- Enough disk, memory, and CPU for the media limits.

Temporary tunnel URLs are deliberately not supported. This configuration does
not create a paid cloud resource and has no paid fallback.

## Start on an already provisioned host

Copy `.env.example` to `.env`, fill the values on the host, then run:

```sh
docker compose -f docker-compose.media-worker.yml up -d --build
docker compose -f docker-compose.media-worker.yml logs -f media-worker
```

Verify the HTTPS `/health` endpoint and then inspect the manager's authenticated
`/pool/registry` and `/api/capabilities`. Local health alone does not prove
manager registration or successful inference.

## Provisioning boundary

The repository currently has no verified persistent VM, OCI tenancy credentials,
network/subnet identifiers, SSH public key, or stable domain/TLS origin. This
worker package prepares the service but does not claim a VM has been created.
It must not fall back to Colab, trycloudflare, or paid infrastructure.
