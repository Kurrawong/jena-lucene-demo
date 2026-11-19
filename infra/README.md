# Azure VM for the example

`main.bicep` creates one Ubuntu 24.04 VM with a public IP and DNS name, and an NSG that allows 80 and 443 from the internet and 22 from one address range. On first boot, `cloud-init.yaml` installs Docker, writes `compose/compose.yaml` and `compose/Caddyfile` to `/opt/jena-lucene-demo/compose`, and starts the stack. Caddy obtains a Let's Encrypt certificate for `<label>.<location>.cloudapp.azure.com`.

## Size

The default size is `Standard_B2s` (2 vCPU, 4 GiB). Measured locally on 2026-11-18, idle after start, the containers used Fuseki 284 MiB, sqlib 230 MiB and Caddy 12 MiB. Fuseki's heap is capped at 768 MiB. The estimate that the stack needs about 2 GB under load, with the OS and Docker, is a guess and has not been measured. `Standard_B1ms` (2 GiB) is probably too small.

## Deploy

Requires the Azure CLI, signed in to the target subscription, and `just`. From `infra/`:

```bash
export DEMO_SSH_PUBLIC_KEY="$(cat ~/.ssh/id_ed25519.pub)"
export DEMO_SSH_SOURCE_CIDR=203.0.113.7/32
export DEMO_DNS_LABEL=jena-lucene-demo
export DEMO_GHCR_USER=<github user>
export DEMO_GHCR_TOKEN=<token with read:packages>
just deploy
```

`DEMO_GHCR_USER` and `DEMO_GHCR_TOKEN` are needed while `ghcr.io/recalcitrantsupplant/sqlib` does not pull anonymously (checked 2026-11-18); the token is written to `/root/.docker/config.json` on the VM. Leave both unset once the package is public. `DEMO_RESOURCE_GROUP` (default `jena-lucene-demo`), `DEMO_LOCATION` (default `australiaeast`) and `DEMO_VM_SIZE` are optional.

`just deploy` runs `az group create` and then:

```bash
az deployment group create --resource-group jena-lucene-demo --name jena-lucene-demo --parameters main.bicepparam --query properties.outputs
```

The outputs give the site URL and the SSH command. Certificate issuance starts once the containers are up, a few minutes after the deployment returns.

## Change, inspect, remove

| Recipe | Effect |
| --- | --- |
| `just build` | Compiles `main.bicep` offline |
| `just what-if` | Lists what a deployment would change |
| `just seed` | Loads `queries/raw`, `queries/parameterised` and a backend for the VM's Fuseki into the VM's sqlib through an SSH tunnel, then restarts sqlib read-only. It leaves out the index-config library, whose tools write to a store inside sqlib. Run `just push` first |
| `just push` | Copies `compose/`, including a wrybill build in `compose/wrybill/`, to the VM and restarts the stack. cloud-init runs on the first boot only, so this is how a change reaches a running VM |
| `just teardown` | Deletes the resource group and everything in it |
