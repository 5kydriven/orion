<!-- TEMPLATE_VERSION: 3.0.0-homelab -->
---
id: memory.conventions
tag: [TAG:CONVENTIONS]
title: Server Invariants & Ops Conventions
updated: {{ISO_TIMESTAMP}}
---

# Server Invariants & Ops Conventions `[TAG:CONVENTIONS]`

**Server:** {{SERVER_NAME}} · {{PLATFORM}} · layers: {{RUNTIME_LAYERS}}
Every item is tagged **(observed)** with a citation, or **(declared)** by the user. Never upgrade a recommendation to "observed".

## 1. Source of Truth & Execution
- Config source of truth: {{CONFIG_SOURCE_OF_TRUTH}} (branch `{{INFRA_BRANCH}}`)
- Execution mode: **{{EXECUTION_MODE}}**
- Ops root: `{{OPS_ROOT}}` · task artifacts: `.agent-work/<type>/<slug>/` (mode 700, git-ignored)
- Off-limits: {{OFF_LIMITS}}
- Other lab machines (known, not scanned from here): {{EXTERNAL_HOSTS}}
- Critical services (must stay up / announce downtime): {{CRITICAL_SERVICES}}
- Downtime tolerance / window: {{DOWNTIME_TOLERANCE}} · {{MAINTENANCE_WINDOW}}
{{#IF IS_UNRAID}}
- **Unraid:** root fs lives in RAM. Only `/boot/config` and the array/pools persist. Make changes via the web UI, User Scripts or files under `/boot/config`; never assume edits in `/etc` survive a reboot.
{{/IF}}
{{#IF IS_TRUENAS}}
- **TrueNAS:** system files are managed by the middleware. Use the UI or `midclt call …`; never edit `/etc` directly (it is overwritten on reboot or upgrade).
{{/IF}}
{{#IF IS_NAS_OS}}
- **NAS OS detected:** prefer the vendor UI/API for system-level changes. Files under `/etc` may be regenerated.
{{/IF}}
{{#IF HAS_NIXOS}}
- **NixOS:** all system config is declared in `/etc/nixos` (or the flake). Never edit `/etc` by hand; change the Nix files and rebuild.
{{/IF}}

## 2. Change Invariants (every live change)
1. **Backup → validate → apply → verify → (rollback).** No step is skipped, at any tier.
2. **Stage, don't edit live.** Files outside the repo are copied to `.agent-work/<id>/backups/`, the proposed version is written to `staged/`, and `diff -u` goes into `CHANGES.diff`. Apply = copy staged → live.
3. **Snapshot method:** {{SNAPSHOT_METHOD}}
4. **Image/version policy:** {{IMAGE_TAG_POLICY}}. Record the current tag or digest before any update so rollback can pin it.
5. **Naming:** {{NAMING_CONVENTION}}
6. **Secrets:** {{SECRETS_STRATEGY}}. Reference secrets by variable name only. Never write values into memory, artifacts, diffs or chat.

## 3. Network Invariants
- LAN `{{LAN_CIDR}}`, gateway `{{GATEWAY}}`, resolvers {{DNS_SERVERS}}
- Exposed now (bound to all interfaces): {{EXPOSED_PORTS_SUMMARY}}
- Port allocation: {{PORT_CONVENTION}}. Check `ss -ltnup` and the catalog before claiming a port.
- Remote access: {{REMOTE_ACCESS}}
{{#IF HAS_TAILSCALE}}
- Tailscale is present: `tailscale serve`/`funnel`, exit-node and subnet-route changes alter who can reach this host. They are LARGE changes.
{{/IF}}
{{#IF HAS_WIREGUARD}}
- WireGuard interfaces exist: edits to `wg*.conf`/peers can cut remote access. Keep a second path (LAN/console) open.
{{/IF}}
- **No new WAN exposure** (router port-forward, tunnel, funnel, binding an admin UI to all interfaces) without explicit approval at Gate 1.
{{#IF HAS_DOCKER}}
- Docker-published ports (`-p` / `ports:`) are inserted into iptables directly and **bypass ufw/firewalld rules**. To keep a service LAN-only, bind to a specific IP (`192.168.x.y:8080:80`) or `127.0.0.1` behind the proxy.
{{/IF}}

## 4. Storage & Data
- Data root(s): {{DATA_ROOT}}
- Backups: {{BACKUP_STRATEGY}}
{{#IF HAS_BACKUP_TOOL}}
- Backup tooling exists: before a LARGE change, confirm its **last successful run** covers the touched paths (log or timer `LAST`).
{{/IF}}
{{#IF HAS_NFS_SMB}}
- NFS/SMB shares or network mounts exist: changes to exports, `smb.conf`, mount points or permissions affect **other machines**. List the clients in the blast radius.
{{/IF}}
- A change touching persistent data needs a **verified** backup or snapshot of that exact path or dataset before apply.

## 5. Lockout Protection (SSH, firewall, network)
- SSH: {{SSH_ACCESS_SUMMARY}}
- Before an SSH change: run `sshd -t`, keep the current session open, open a **second** session to test, and only then close the first.
- Before a firewall or network change, arm a dead-man rollback timer and cancel it only after access is confirmed:
  `systemd-run --on-active=5min --unit=agent-rollback-<slug> /bin/sh -c '<restore command>'` → after confirming access: `systemctl stop agent-rollback-<slug>.timer`
- LARGE network changes need console or IPMI access confirmed at Gate 1.

## 6. Validation & Rollback Toolkit (detected tools only)

| Tool | Validate / dry-run | Apply | Rollback |
| :--- | :--- | :--- | :--- |
{{#IF HAS_COMPOSE}}
| Docker Compose | `docker compose -f <file> config -q` · `docker compose images` (record tags) | `docker compose up -d <svc>` | restore compose/.env from backup, pin previous tag → `docker compose up -d <svc>` |
{{/IF}}
{{#IF HAS_PODMAN}}
| Podman / Quadlet | `podman-compose config` or `systemd-analyze --user verify <unit>` | `systemctl daemon-reload && systemctl restart <unit>` | restore unit/compose file → reload + restart |
{{/IF}}
{{#IF HAS_SYSTEMD}}
| systemd unit | `systemd-analyze verify <unit>` | `systemctl daemon-reload && systemctl restart <unit>` | restore unit file → `daemon-reload` + restart |
{{/IF}}
{{#IF HAS_NGINX}}
| nginx | `nginx -t` | `systemctl reload nginx` | restore conf → `nginx -t && systemctl reload nginx` |
{{/IF}}
{{#IF HAS_CADDY}}
| Caddy | `caddy validate --config <Caddyfile> --adapter caddyfile` | `caddy reload --config <Caddyfile>` (or container restart) | restore Caddyfile → validate → reload |
{{/IF}}
{{#IF HAS_TRAEFIK}}
| Traefik | compose `config -q`; check routers via the API/dashboard if enabled | `docker compose up -d <svc>` (labels) or write the dynamic file (hot reload) | restore labels/dynamic file. **The file provider hot-reloads: always stage outside the watched dir** |
{{/IF}}
{{#IF HAS_HAPROXY}}
| HAProxy | `haproxy -c -f /etc/haproxy/haproxy.cfg` | `systemctl reload haproxy` | restore cfg → check → reload |
{{/IF}}
| sshd | `sshd -t` | `systemctl reload ssh` (or `sshd`) | restore `sshd_config` → `sshd -t` → reload (second session open) |
{{#IF HAS_UFW}}
| ufw | `ufw --dry-run <rule>` · `ufw show added` | `ufw <rule>` | dead-man: restore `/etc/ufw/*.rules` backup → `ufw reload` |
{{/IF}}
{{#IF HAS_FIREWALLD}}
| firewalld | `firewall-cmd --check-config` | runtime only first (no `--permanent`), confirm access → `firewall-cmd --runtime-to-permanent` | `firewall-cmd --reload` (drops runtime changes) |
{{/IF}}
{{#IF HAS_NFTABLES}}
| nftables | `nft -c -f <file>` | `nft -f <file>` | `nft list ruleset > backup.nft` first; dead-man: `nft flush ruleset && nft -f backup.nft` |
{{/IF}}
{{#IF HAS_IPTABLES}}
| iptables | `iptables-save > backup.rules` · `iptables-restore --test < new.rules` | `iptables-restore < new.rules` | dead-man: `iptables-restore < backup.rules` |
{{/IF}}
{{#IF HAS_NETPLAN}}
| Netplan | `netplan generate` | `netplan try --timeout 120` (auto-reverts unless confirmed) → `netplan apply` | restore yaml → `netplan apply` |
{{/IF}}
{{#IF HAS_IFUPDOWN}}
| ifupdown(2) | `ifreload -a -s` or `ifquery --check -a` | `ifreload -a` | dead-man: restore `/etc/network/interfaces` → `ifreload -a` |
{{/IF}}
{{#IF HAS_NETWORKMANAGER}}
| NetworkManager | `nmcli connection show <con>` (record current) | `nmcli connection modify … && nmcli connection up <con>` | dead-man: restore `/etc/NetworkManager/system-connections/<con>` → `nmcli connection reload && nmcli connection up <con>` |
{{/IF}}
{{#IF HAS_PROXMOX}}
| Proxmox guest | `qm config <id>` / `pct config <id>` (record) | `qm set …` / `pct set …` | `qm snapshot <id> pre-<slug>` / `pct snapshot <id> pre-<slug>` first → `qm rollback` / `pct rollback`. Backup: `vzdump <id> --mode snapshot` |
{{/IF}}
{{#IF HAS_ZFS}}
| ZFS | `zfs list`, `zpool status` | `zfs set …` / `zfs create …` | `zfs snapshot -r <pool/ds>@pre-<slug>` first. `zfs rollback` **destroys newer data**: needs typed confirmation |
{{/IF}}
{{#IF HAS_LVM}}
| LVM | `lvs`, `vgs` (record free extents) | `lvextend`/`lvcreate` | `lvcreate -s -n pre-<slug> -L <size> <vg>/<lv>` first; shrinking is LARGE + typed confirmation |
{{/IF}}
{{#IF HAS_MDADM}}
| mdadm RAID | `mdadm --detail /dev/mdX`, `cat /proc/mdstat` | `mdadm --manage …` | no undo: every RAID operation is LARGE, needs a verified backup and typed confirmation |
{{/IF}}
{{#IF HAS_BTRFS}}
| Btrfs | `btrfs subvolume list <mnt>` | change | `btrfs subvolume snapshot -r <subvol> <snapdir>/pre-<slug>` first (or `snapper create`) |
{{/IF}}
{{#IF HAS_K8S}}
| Kubernetes | `kubectl diff -f <file>` · `kubectl apply --dry-run=server -f <file>` | `kubectl apply -f <file>` | `kubectl rollout undo <kind>/<name>` or re-apply the previous manifest |
{{/IF}}
{{#IF HAS_HELM}}
| Helm | `helm template …` · `helm upgrade --dry-run …` | `helm upgrade …` | `helm rollback <release> <revision>` |
{{/IF}}
{{#IF HAS_ANSIBLE}}
| Ansible | `ansible-playbook <pb> --check --diff` | `ansible-playbook <pb>` | re-run the playbook from the previous commit |
{{/IF}}
{{#IF HAS_TERRAFORM}}
| Terraform/OpenTofu | `plan -out=<id>.plan` | `apply <id>.plan` | revert commit → plan → apply |
{{/IF}}
{{#IF HAS_NIXOS}}
| NixOS | `nixos-rebuild dry-activate` | `nixos-rebuild test` (not persisted) → `nixos-rebuild switch` | `nixos-rebuild switch --rollback` |
{{/IF}}
{{#IF HAS_APT}}
| apt packages | `apt-get -s upgrade` (simulate) | `apt-get upgrade` / `install` | no clean undo: snapshot first; `apt-mark hold <pkg>`; reinstall the pinned version |
{{/IF}}
{{#IF HAS_DNF}}
| dnf packages | `dnf check-update` · `dnf --assumeno upgrade` | `dnf upgrade` | `dnf history undo <id>` |
{{/IF}}
{{#IF HAS_PACMAN}}
| pacman packages | `checkupdates` (pacman-contrib) | `pacman -Syu` | snapshot first; downgrade from `/var/cache/pacman/pkg/` with `pacman -U` |
{{/IF}}
{{#IF HAS_APK}}
| apk packages | `apk upgrade --simulate` | `apk upgrade` | snapshot first; `apk add <pkg>=<old-version>` |
{{/IF}}

## 7. Destructive Commands (typed confirmation required)
`rm -rf` on data paths · `mkfs` · `wipefs` · `dd of=` · `zpool destroy` / `zfs destroy` / `zfs rollback` · `docker volume rm` / `docker system prune -a` / `docker compose down -v` · `qm destroy` / `pct destroy` · `kubectl delete ns|pvc` · `iptables -F` / `nft flush ruleset` (without dead-man) · `reboot` / `shutdown` · removing kernels.
The user must type the exact command or target name back before the agent runs it, even after Gate 2.

{{#EACH EXTRA_CONVENTIONS}}
- {{CONVENTION}}
{{/EACH}}
