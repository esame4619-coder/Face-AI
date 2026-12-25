# OCI persistent worker host (Always Free candidate)

This directory defines an OCI ARM host candidate and a first-boot bootstrap. The Terraform workflow validates configuration only; it never creates or modifies cloud resources.

## Cost and eligibility guardrails

- Compute shape: `VM.Standard.A1.Flex`; defaults are 2 OCPUs and 12 GB RAM.
- The 4 OCPU / 24 GB limits are tenancy-wide Always Free candidate ceilings, not a promise that the selected allocation is free or available.
- OCI Free Tier terms, capacity, region availability, account eligibility, image availability, boot-volume/network allowances, and signup verification can change. The Terraform tag does not guarantee zero cost.
- Review the OCI Console cost estimate and Free Tier usage before any apply. Do not proceed if any item is not explicitly within the account's current Always Free allowance.
- No NAT Gateway, load balancer, paid support, billing upgrade, or paid fallback is configured.
- Public ingress allows SSH only from the required `ssh_ingress_cidr`, plus HTTP/HTTPS for Caddy. Use your trusted public IP as a /32 for SSH.

## Image and bootstrap

Terraform discovers the latest Oracle Linux 9 image compatible with `VM.Standard.A1.Flex` in the selected compartment/region. First boot installs Docker Engine and Compose, then checks out this repository's `infra/general-ai-agent-foundation` branch under `/opt/general-ai/Face-AI`. It does not start the worker until protected deployment secrets are supplied.

## Required OCI inputs

Terraform needs tenancy/user/compartment OCIDs, API-key fingerprint, region, private-key path, SSH public key, and trusted SSH source CIDR. Keep private keys outside the repository. The private key is not needed by the Terraform validation-only workflow.

Before creating resources, the account owner must verify in the OCI Console that the chosen region has A1 capacity and that the exact compute, boot volume, public IP, and networking resources remain within current Always Free allowances. Never run `terraform apply` just because `terraform validate` passes.

## Protected GitHub deployment configuration

Create a GitHub Environment named `oci-worker-production` and configure required reviewers before enabling deployment. Add these environment secrets:
- `OCI_HOST`: public IPv4 address of the verified VM.
- `OCI_SSH_PRIVATE_KEY`: private key matching the public key supplied to Terraform.
- `OCI_SSH_KNOWN_HOSTS`: verified SSH host-key line for the VM (do not use an unchecked `ssh-keyscan` at deployment time).
- `WORKER_REGISTRATION_TOKEN`: the manager's worker registration token.
- `WORKER_API_KEY`: a distinct long random worker API key.

Add these environment variables:
- `WORKER_DOMAIN`: optional stable DNS name with an A record pointing to the VM public IP. If omitted, deployment derives `<OCI_HOST>.nip.io` automatically, avoiding a separate DNS setup; keep the OCI public IP attached to the instance.
- `OCI_SSH_USER`: optional; defaults to `opc`.

The manual workflow `Deploy Persistent General AI Media Worker` writes the environment file over strict SSH, builds and starts the CPU-only FFmpeg worker and Caddy HTTPS gateway, then checks the public health and capability endpoints. It does not create the VM. A custom DNS record is optional because the workflow can derive a HTTPS hostname from the VM public IP using nip.io. Manager registry confirmation and real media-job tests remain required before declaring the capability live.

Never paste private keys, tokens, or credentials into chat, issues, workflow logs, or repository files.
