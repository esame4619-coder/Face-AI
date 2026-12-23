# OCI persistent worker host (Always Free candidate)

This is infrastructure-as-code only. The current GitHub workflow validates formatting and configuration; it does not create cloud resources.

- The configured compute shape is VM.Standard.A1.Flex (defaults: 2 OCPUs, 12 GB RAM).
- OCI Free Tier terms, capacity, region availability, account eligibility, image availability, boot-volume/network allowances, and signup verification can change. The shape and tags do not guarantee zero cost.
- Do not apply until the OCI console confirms that the proposed instance and every related resource fit the account's current Always Free allowances.
- No NAT Gateway, load balancer, paid support, billing upgrade, or paid fallback is configured.
- Public ingress currently allows SSH, HTTP, and HTTPS. Restrict SSH source CIDR before production use.

Required inputs must be configured only in protected GitHub secrets/variables after account verification: tenancy/user/compartment OCIDs, API-key fingerprint, region, private key, region-valid image OCID, and SSH public key. Never commit or paste private keys, worker tokens, or credentials into chat or logs.

There is deliberately no automatic apply/deploy step. Any future apply must use a protected GitHub Environment with required reviewers and fail closed if cost or eligibility is uncertain.
