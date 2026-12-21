# SKYSERVER → Orion: current architecture and proposed Proxmox rebuild

**Date:** 2026-12-20, Asia/Manila  
**Status:** VM100 preparation accepted. Preservation capture failed on uncovered `/tmp` tmpfs. Source rebooted December21 and14 containers are active again. Whole-source preservation is NOT complete; revised fresh-source fix staged and tested,pending fresh Apply.  
**Audience:** Owner and architecture planner agent.  
**Purpose:** Review the current deployment, challenge the proposed design, and produce an implementable architecture before migrating production services.

## Current verified preparation state

- Orion usable RAM **7.66 GiB**, VM100 **4 vCPU / 4 GiB RAM**, ballooning disabled; do not reuse older 16 GB/8+2 GB assumptions.
- VM100 running, **128 GiB OS + 192 GiB data**, data serial `skyserver-data`; `/srv/homelab-data` ext4 UUID `145bc6f1-1158-4105-a2a9-58252e201e49`, about186 GiB available. Root UUID `b3a2eb95-1ff8-4a33-8542-aedea76394aa` preserved. Disk letters are unstable.
- Guest restart completed; data mount, root UUID, guest agent, reserved `192.168.1.56/24` and gateway `.1` verified afterwards. `onboot: 1` enabled; actual Orion host reboot not performed. Guest DNS resolution PASS; owner final acceptance recorded.
- Cold OS archive under `/var/lib/vz/vm100-before-data.OHetbwTO` passed actual isolated restore/boot in temporary VM101, subsequently removed with exact owner authorization. Archive predates new data filesystem/memory configuration; it is not a current full-layout backup.
- Current source state (December21): host booted10:42:21;Docker/socket/containerd/Ente/mount/cron/time-sync active,14 containers running. Earlier21-service health evidence is historical. Missing formerly running workloads remain stopped;their stored files are in capture scope. Yesterday's uncaptured RAM-backed/tmp was lost on reboot. No source erasure; whole-source capture paused during indexing,not complete. VM100 Docker setup and application restoration remain unexecuted;infra guest deferred.
- Evidence: `.agent-work/chg/orion-apps-storage-network/EXECUTION_LOG.md`; completion `/root/vm100-onboot-finish.XuWbrKPH` on Orion. Later chronological notes below are retained history and may describe superseded intermediate states.

## 1. Request and decision status

The owner wants to use the move to Proxmox to improve scalability and maintainability, rather than simply transfer the existing deployment unchanged.

- Completed and accepted: install Proxmox on Orion; create and verify Debian VM 100 as a migration destination.
- Completed: read-only source workload inventory and backup-readiness assessment.
- Proposed after planner feedback: retain Coolify/Traefik together in VM 100; prepare independent recovery first; use separate OS/data disks; move supporting services to an infrastructure guest in stages.
- Planner review received through the owner on December 20: broadly supports the grouped-guest design, prioritizes backup/restore, and recommends deferring HA/Ceph. Its recommendations are incorporated below, with validation limits called out.
- Pending: final service placement, storage/network design, resource sizing, backup destination, and owner approval. Optional native Pi-hole LXC remains an alternative to Docker in the infrastructure VM.
- No application migration, production cutover, guest disk expansion, new guest, SSH setup, or cluster/HA deployment has occurred under this proposal.

This file is a planning handoff, not an execution runbook or authorization to change the server. The earlier one-VM migration sequence remains historical planning input; do not execute it before resolving this rebuild design.

## 2. Evidence and freshness

| Evidence | Date | Limitation |
| --- | --- | --- |
| Source Docker inventory, mounts, current image IDs, directory sizes, memory, service state and backup checksums | 2026-12-20 | A point-in-time sample; no peak-load test or full application restore performed |
| Orion and VM 100 installation, network, guest agent and restart verification | 2026-12-19 | User-console evidence; remote administrative access was not established |
| Generated local catalogs | 2026-12-19 | Describe original SKYSERVER, not remote Orion; generic backup/image detection has known limitations |

Source measurements below come from the readiness audit. Orion addresses, free capacity and guest configuration require fresh confirmation before any change.

## 3. Current physical and virtual infrastructure

| System | Verified or recorded configuration | Current role |
| --- | --- | --- |
| Original SKYSERVER | Bare-metal Debian 13; Intel Core i5-4278U, 4 logical CPUs; about 15.5 GiB RAM; Samsung 860 EVO 500 GB SSD | All production services |
| Orion | Proxmox VE 9.3.1; Intel Core i5-3210M, 2 cores / 4 threads; about 7.66 GiB usable RAM (latest owner evidence); existing MX500 SSD and local directory storage | Destination hypervisor |
| VM 100 `skyserver-apps` | Debian 13.8; 4 vCPU; fixed 4096 MiB RAM; 128 GiB OS plus 192 GiB data qcow2 on local; VirtIO SCSI/NIC; CPU x86-64-v2-AES | Running; no production apps; data mount restart-verified; onboot enabled |

- Source LAN address: `192.168.1.41`; source Tailscale address: `100.109.211.113`.
- Orion management: `192.168.1.43:8006`; bridge `vmbr0`; LAN gateway `192.168.1.1`.
- VM100 uses DHCP `192.168.1.56`; owner confirms enabled GN630V router reservation for MAC `BC:24:11:A6:FE:D2`, and address/gateway persisted after restart.
- VM guest agent, DNS, gateway, NTP and normal restart passed verification. VM automatic startup is now enabled (`onboot: 1`), verified in configuration; Orion itself was not rebooted. Guest SSH remains outside the completed scope.
- Historical pre-backup baseline (superseded by current summary below): owner console refreshed Orion storage on December 20: `local` active, 430395108 KiB (~410.46 GiB) available; root ext4 `df` rounds to 411 GiB free. VM 100 is the only listed guest and is stopped. Preserve that state for the backup-only change; the reason for the stop is not established. Recheck capacity before allocating/copying.
- No cluster, shared storage, storage replication, HA or independent backup platform is established by the reviewed evidence.

## 4. Current production architecture

```mermaid
flowchart TD
    Clients[Internet clients] --> CF[Cloudflare]
    CF --> Tunnel[cloudflared on SKYSERVER]
    Tunnel --> Proxy[Coolify-managed Traefik]
    Proxy --> Apps[Application containers on SKYSERVER]
    LAN[LAN clients] --> DNS[Pi-hole on 192.168.1.41]
    Phone[Android Obsidian vault] --> Sync[Syncthing over LAN or Tailscale]
    Apps --> State[Bind mounts and Docker volumes on source SSD]
    Sync --> State
    Source[Original SKYSERVER: production] -. migration pending .-> Guest[Orion VM 100: Debian installed]
```

Docker Compose runs the workloads. Coolify also manages its platform, proxy and deployed application resources. Some authoritative runtime configuration lives outside the Git repository.

### Running workload inventory

| Workload | Containers | Persistent state and deployment dependencies |
| --- | ---: | --- |
| Coolify platform | 3 | `/data/coolify/source` Compose files/overrides and private environment; `/data/coolify/{applications,backups,databases,images,services,ssh}`; `coolify-db` and `coolify-redis` volumes |
| Traefik and support | 4 | Traefik, error pages, log rotation, Sentinel; `/data/coolify/proxy` and `/data/coolify/sentinel`; Docker socket access for discovery/monitoring |
| Ente Photos | 4 | Web, Museum API, PostgreSQL, S3 storage; `ente/data/{postgres,objects,runtime}`; private configuration and recovery secrets; guarded filesystem and systemd lifecycle |
| Nextcloud | 2 | App and PostgreSQL; `nextcloud_nextcloud_data` and `nextcloud_db_data` volumes |
| Beszel | 2 | Hub and agent; `beszel/beszel_data`, `beszel/beszel_agent_data`, socket path |
| Uptime Kuma | 1 | `uptime-kuma/data`; monitor configuration; Docker socket mount |
| Pi-hole | 1 | `pihole/etc-pihole`, private admin secret; explicit source-IP bindings for DNS and admin |
| Obsidian Syncthing | 1 | `vaults/skyserver-brain` and `obsidian-sync/obsidian-sync-state`; LAN/Tailscale listeners; Android peer configuration |
| Landing page | 1 | nginx image, `projects/skyserver/index.html`, live Compose definition |
| CPSU scholarship API | 1 | Coolify application; current image ID prefix `490e199ad7f3`; no persistent mounts; live Compose metadata refers to `/artifacts/bwuormvjtlmb7xtalkccuzbu/docker-compose.yaml` |
| Cloudflare Tunnel | 1 | Existing tunnel configuration and private credential; live Compose metadata points to `cloudflared/compose.named-tunnel.example.yml` |
| **Total** | **21** | All running; containers with a reported health check were healthy at audit time |

Nginx Proxy Manager and several rehearsal containers are stopped. Their existence does not establish active routing or current recovery readiness. Preserve retained artifacts; classify what belongs in the rebuild explicitly.

### Configuration and routing concerns

- Repository/source of truth: `/home/tagpuno619/homelab`.
- Live Coolify platform and proxy definitions are under `/data/coolify`, outside the repository. Confirm runtime ownership before replacing them with repository snapshots.
- Preserve platform-managed names such as `coolify-db` and Compose project `source` where upstream behavior depends on them.
- Existing Docker networks include `coolify`, `source_default`, `homelab-proxy`, `uptime-kuma-web` and application-specific networks. Docker bridge networks do not span VMs.
- Public hostnames include `skydriven.xyz`, `photos.skydriven.xyz`, `ente-api.skydriven.xyz`, `ente-s3.skydriven.xyz` and `cpsu-scholarship-api.skydriven.xyz`. Reconfirm complete live routing before cutover.
- Pi-hole binds source address `192.168.1.41` on DNS port 53 and admin port 8081.
- Syncthing uses source LAN/Tailscale addresses on TCP 22000; its admin interface is loopback-only on 8384.
- Existing Cloudflare Access behavior, signed S3 URLs, API access and application authentication must survive any proxy change. Ente API/S3 must remain compatible with native clients.

## 5. Current capacity and recovery findings

### Storage and resources

- Source root filesystem: about 441 GiB total, 166 GiB used, 253 GiB available. Used space includes Ente's preallocation and nonproduction Docker artifacts; it is not the transfer size.
- Source memory sample: about 3.3 GiB used and 12 GiB available, with zero swap used. This is not peak demand or evidence of performance on Orion's older CPU.
- Ente uses an exactly **128,000,000,000-byte** preallocated loopback filesystem (about 119.2 GiB). Current mounted usage is small, around 74 MiB by `df`; its allocation is still reserved on the underlying disk.
- Existing Ente guards verify backing-file size, filesystem identity, mount relationship, marker and persistent subdirectories. Its startup is controlled by a mount unit, `ente.service` and capacity timer; Docker auto-restart is intentionally disabled.
- A 128 GiB guest disk cannot comfortably retain that allocation alongside Debian, swap, Docker and the other services.
- Production named volumes: Coolify PostgreSQL ~75.55 MB; Redis ~0.93 MB; Nextcloud PostgreSQL ~73.97 MB; Nextcloud data/config ~863.1 MB. Docker reports these sizes in decimal units.
- Syncthing state is about 3.4 GiB, almost entirely retained cleanup recovery data. The actual vault is about 228 KiB. Do not delete the recovery directory as an incidental migration cleanup.
- Unused images, build cache, stopped rehearsals, an unused test database volume and a BuildKit volume also consume source space. Do not copy the entire Docker engine directory as the deployment method.

### Backup readiness

| Recovery artifact | Observed result | Limit |
| --- | --- | --- |
| Whole-lab archive `20261113T063515682786Z` | SHA-256 checked PASS on December 20; restore marker dated November 16 | Historical topology; not a current full recovery proof |
| Whole-lab archive `20261124T201501563035Z` | SHA-256 checked PASS; archive mtime November 25 local time | Latest completed whole-lab archive found; no restore marker; container manifest predates Ente/Obsidian deployment |
| `20261125T201502101231Z.partial` | No completion checksum or restore marker | Incomplete; not an accepted recovery point |
| Latest whole-lab backup log, December 20 | Permission denied accessing `ente/.storage/data.ext4` | Current execution fails preflight |
| Ente-specific backup directory | Exists, protected | Contents/latest restore evidence not inspected |

Existing whole-lab archives are on the same physical SSD as production. No current independent recovery copy is established. A checksum proves archive integrity, not application recovery.

`scripts/backup.py` stops services and restarts containers directly. Its privilege requirements and interaction with Ente's guarded lifecycle need review before reuse. `scripts/verify-backup.py` tests archive extraction and PostgreSQL copies; it does not prove every application's recovery. Preserve private permissions when fixing backup execution.

## 6. Architecture goals and constraints

Goals:

- Separate routine infrastructure maintenance from application deployment.
- Make guest setup and service deployment repeatable from versioned configuration plus privately restored state.
- Give every service a clear configuration owner and a tested backup/restore procedure.
- Support adding capacity or moving a workload to another guest/host when justified.
- Fit the initial Orion hardware without excessive guest count or operational complexity.

Constraints:

- Orion has about 7.66 GiB usable RAM (latest measured capacity) and an older dual-core/four-thread CPU. vCPU assignments share physical capacity.
- Preserve production data, application identities, recovery keys, native-client behavior and existing public access semantics.
- Do not add WAN exposure, reformat source storage, change router settings, or convert original SKYSERVER before approved migration and recovery validation.
- RPO/RTO and production cutover window remain to be defined. Different-host manual backup on Orion and VM100 reserved IP are established; recurring backup repair is pending.

### Hardware constraint clarified by owner

The owner confirms only two x86 hosts (original SKYSERVER and Orion), no external backup disk/NAS, and an **Orange Pi One reserved for quorum duties only**. Do not plan monitoring, PBS or backup storage on that Orange Pi. Its OS/network and eventual quorum suitability still need separate verification.

The working backup path uses the existing hosts:

| Phase | Authoritative production | Backup on a different physical host | Constraint |
| --- | --- | --- | --- |
| Before migration | Original SKYSERVER | Private archive on Orion, outside VM 100's virtual disk | Refresh Orion capacity; verify transfer and real isolated recovery |
| After app cutover | Orion application VM | Original SKYSERVER retained as a backup/recovery host | Establish reverse-direction current backups before source state becomes stale |
| Original SKYSERVER conversion | Orion | No continuity strategy established yet | Do not wipe the disk holding the only different-host recovery copy; conversion requires a separately verified preservation plan |

This permits migration preparation without buying a NAS, subject to capacity/access checks. It does not establish offline/off-site or immutable recovery, and no current cross-host backup exists yet. Preserve the source host as a recovery target until its conversion can retain recoverability. Keeping both machines in the same room/power environment leaves correlated physical failure risks.

The next scoped change is `chg/two-node-migration-backup`: fix backup execution/lifecycle, create a fresh private different-host copy and verify an isolated restore. Owner approved its scope on December 20 and supplied refreshed Orion console evidence. Detailed plan proposes a manual initial recovery point, Orion-console pull from existing source SSH, and restoring the transferred bytes in source-host isolated scratch. This does not require starting VM 100 or Docker on Proxmox, and does not establish full replacement-host recovery. Guest disk reorganization, application cutover, source conversion and quorum configuration are excluded from that change. Source's existing unprivileged 04:15 cron is failing; a successful manual run will not be described as a repaired schedule.

## 7. Approaches for planner comparison

| Approach | Advantage | Cost / limitation | Review status |
| --- | --- | --- | --- |
| One Debian VM for all services | Lowest migration and administration effort | Shared maintenance/failure impact; limited separation | Original migration baseline |
| **A few Debian VMs grouped by role** | Independent guest maintenance and clearer growth boundaries | Cross-guest routing, more OS maintenance and explicit service ownership | **Working recommendation supported by planner feedback; final design pending** |
| Many service-specific VMs/LXCs | Finer resource and recovery isolation | More deployments/patching; higher guest count; Docker-in-LXC adds a different operating model | Alternative for planner to evaluate |

Working scope excludes HA, Ceph, Kubernetes and distributed database redesign. For the intended two modest hosts, prioritize independently stored backups, tested manual recovery and explicit quorum design if clustering is pursued.

## 8. Proposed target architecture — subject to review

### Initial guest layout

| Guest | Proposed role | Initial resource proposal | Placement concerns |
| --- | --- | --- | --- |
| Existing VM 100 `skyserver-apps` | Ente, Nextcloud, Syncthing, Coolify, its local Traefik/support containers, custom apps and landing page | 4 vCPU / 4 GiB RAM applied for isolated tests; 128 GiB OS + 192 GiB data | Cold-start/load validation required; preserve separate application databases; tunnel may remain local initially |
| New Debian infrastructure VM, ID/name TBD | Pi-hole, Uptime Kuma and Beszel hub; optional later tunnel placement | Deferred until measured capacity supports it; no allocation approved | Build after app destination validation; keep infrastructure web administration private unless separately approved |
| Monitoring agents | Per relevant guest/host | Budget with each monitored system | Choose a supported host-monitoring installation separately; Docker is proposed inside guests |

Only VM100 currently has a 4 GiB guest allocation. The previous 8+2 GiB proposal was invalid for measured Orion memory. Load-test this allocation before production and decide whether more RAM or different placement is needed. Guest separation on one host improves maintenance boundaries but does not survive an Orion hardware failure.

**Optional Pi-hole placement:** use a lightweight unprivileged LXC running native Pi-hole instead of Docker in the infrastructure VM. This is a packaging change from the current Docker deployment, requiring its own installation, configuration migration, patching and restore procedure. Docker-in-VM remains the consistency-first baseline until selected otherwise. Either choice allows DNS to start independently of VM 100.

**Monitoring failure domains:** Kuma and Beszel hub on Orion can observe app-guest failure but cannot report when their own host fails. Accept this limitation explicitly during transition. Once another host or independent backup box exists, evaluate relocating them off Orion, with a plan for observing that host too. If sharing PBS hardware, assess extra dependencies/resource use and preserve the backup system's recovery independence. Remote monitoring does not make application recovery automatic.

### Ingress recommendation after planner feedback

- Keep Coolify, Traefik and Docker discovery together in VM 100. The earlier independent-edge-proxy alternative is deferred.
- Keep the existing source tunnel in service while destination applications are isolated. Move production origin routing/connector placement only after the relevant tests pass.
- For the initial cutover, a destination tunnel connector local to VM 100 preserves the existing container-network routing pattern. A later move to the infrastructure VM is optional and requires an explicitly reachable private VM 100 ingress endpoint.
- Do not publish infrastructure administration simply to make the split convenient. Define private access independently of application ingress.
- Docker labels/bridge networks remain local to their guest. Do not expose the Docker API to bridge the two VMs.

The precise connector location during each cutover stage and the handling of unmigrated source routes remain runbook decisions. Preserve TLS, Host headers, trusted proxies, existing access controls and health checks end to end.

### Storage proposal

- Prefer distinct virtual OS and application-data disks, with stable mounts and documented ownership. Separation helps administration; both disks may still share Orion's single physical failure domain.
- Planner preference: a modest OS disk, with the data disk sized for Ente's 119.2 GiB reservation plus other persistent data, growth and operating headroom. Final sizes and placement of Docker images/volumes remain to be chosen.
- Existing VM 100 already has a 128 GiB system disk. Achieving a smaller OS disk is not a routine resize: assess retaining that disk and adding data storage versus rebuilding the still-nonproduction guest with the chosen layout. Do not shrink or repartition it in place as an incidental optimization.
- The previous **256 GiB** recommendation was a provisional total sizing target for the single-app-VM migration. It is not an approved root-disk expansion or a finalized two-disk allocation.
- Calculate final storage for OS, images, application growth, Ente's 119.2 GiB reservation, logs, retained recovery data and working space. Budget independent backups separately.
- Choose whether to preserve Ente's existing capped loopback design initially or replace it with a dedicated capped filesystem. A replacement requires revised guards, startup ordering, backup semantics, equivalent quota behavior and recovery tests.
- Explicitly include all persistent guest disks in the selected backup mechanism; verify actual inclusion and restore behavior.

### Deployment and configuration proposal

- Debian guests run Docker/Compose. Keep hypervisor duties focused on guest hosting, storage, networking and backup integration.
- Infrastructure deployment uses versioned Compose; Coolify retains ownership of its platform and deployed custom apps. Assign Ente, Nextcloud, Syncthing and landing-page ownership explicitly.
- Pin tested images and preserve/export exact currently running images when registry retrieval or rebuild reproducibility is uncertain. Do not combine migration with unrelated app upgrades.
- Introduce repeatable guest provisioning, for example cloud-init plus Ansible, only after choosing the operating workflow. No provisioning tool is currently established.
- Keep secrets outside Git; specify private delivery, permissions, rotation ownership and recovery. No secret values belong in the planner's output.
- Use private guest addresses, stable service names and explicit allowed ports for cross-guest traffic. Final addressing, VLANs/firewall rules and any host network changes require a separate reviewed plan.
- Assign and verify a conflict-free static address or DHCP reservation for each guest before its cutover. Record its MAC/address/name mapping; current DHCP leases are not reservations. Coordinate router-controlled reservations through an explicitly scoped action.
- Do not create a dependency where guests need Pi-hole to reach the resources required to start/recover Pi-hole itself. Define boot and DNS fallback behavior.
- Configure autostart for the production guests after validation: Pi-hole's guest first, application guest later, with suitable startup delays and reverse shutdown order. Host-local start ordering is not a DNS readiness probe or cross-host dependency manager; verify actual DNS availability and application recovery behavior.
- During isolated testing, observe guest and host RAM, swap, CPU and disk I/O under concurrent representative workloads. Exercise Ente upload/thumbnail workflows and Nextcloud uploads/previews/background work, not just idle pages. Establish acceptable response time and resource-pressure limits before cutover; the CPU generation names alone do not quantify the performance difference.

### Recovery and future expansion proposal

- Use guest-level backups plus application-consistent database/data recovery points. Define retention and independently verify recovery.
- Select independent storage; evaluate Proxmox Backup Server against hardware and storage actually available. A backup VM on the same SSD alone does not provide independent recovery.
- Backup storage on separate hardware is the first priority: an external disk with a defined disconnect/off-site policy or an independent backup box are candidate starting points. A connected USB disk has a different failure profile from an independently managed backup server; document what each protects against. Complete at least one real isolated application restore before any production cutover, and validate all migrated stateful services before their own cutovers.
- Given the owner's actual hardware, use the other x86 host as the initial backup target, with the transition/retention constraints above. External disk/PBS-box options are future alternatives, not available implementation inputs. The Orange Pi remains quorum-only.
- After successful migration and an agreed observation period, consider converting original SKYSERVER into the second Proxmox host.
- Recommended eventual cluster order: Orion creates the cluster while retaining its migrated guests; the converted SKYSERVER joins empty, before receiving guests. Joining-node restrictions and inherited cluster storage configuration must be checked against the installed release.
- Retain `x86-64-v2-AES` as the intended common CPU baseline. It is a reasonable candidate for these Intel generations, but boot on Orion alone does not prove migration compatibility: verify enabled features on both hosts, compatible Proxmox/QEMU machine versions and guest boot/restore on node 2 before claiming portability. Live migration is not a prerequisite for this manual-recovery design.
- A two-node cluster needs explicit quorum planning, potentially an independent QDevice. A QDevice supplies quorum arbitration, not guest data storage or application redundancy.
- Keep HA and Ceph out of this rebuild. Use independent backups and documented manual restore/restart procedures; verify destination capacity and guest disk accessibility. A cluster and QDevice do not replicate local disks or perform manual recovery for the operator.

## 9. Migration stages and acceptance criteria

| Stage | Planned work | Required evidence before progressing |
| --- | --- | --- |
| 1. Architecture review | Resolve remaining topology, ownership, addresses, disks, recovery targets and sequencing | Planner feedback incorporated, tradeoffs and owner acceptance |
| 2. Backup first | Correct execution privileges/lifecycle, capture required persistent state and images, copy to independent storage, perform a real isolated restore | Fresh recovery point, checksums at backup destination, coverage manifest and successful application restore; temporary restore capacity identified |
| 3. VM 100 preparation | Fresh Orion/guest checks; approved OS/data disk layout, stable address/access and runtime setup | Existing guest preserved or deliberately rebuilt under scope; mounts/capacity/access correct; host healthy |
| 4. App restore and load test | Restore VM 100 privately; retain local Coolify/Traefik; validate each stateful app and representative concurrent load | Data/media recovery, application checks, resource-pressure limits and guarded startup pass; destination tunnel inactive |
| 5. Infrastructure guest | Build Pi-hole/Kuma/Beszel guest after app validation; optional native Pi-hole LXC by separate selection | Stable addresses, private access, tested restore and DNS readiness; autostart order verified |
| 6. Cutover in dependency groups | Final consistent sync per group, then deliberate ingress/client changes; move tunnel only after isolation tests pass | Agreed outage windows, explicit source/destination route map, monitoring and per-group rollback conditions |
| 7. Acceptance | Validate browser/mobile/DNS/sync and approved guest restart/startup checks | Owner acceptance, agreed observation period, independent recovery for current data |
| 8. Second host / cluster | Orion creates cluster; converted SKYSERVER joins empty; add independent quorum witness if clustering selected | Accepted migration, recoverability, compatible guest baseline, storage/quorum/capacity design; no HA/Ceph |

If step 2 cannot fit an isolated restore on available temporary storage, scope minimal destination preparation to support that test before changing the VM disk layout. Record the dependency explicitly; do not drop the backup/restore requirement.

Cutover specifics to preserve:

- Keep the destination tunnel connector inactive during isolated tests; adding a connector to the existing tunnel can send production traffic to it.
- Treat an application, its database and required object/file storage as one consistency group. Service-by-service migration does not mean moving those components independently while writes continue.
- During partial cutover, existing hostnames may need to reach both old and new origins. Define this mapping before moving the connector. DNS-only changes are insufficient when existing tunnel ingress points at a single container hostname; avoid uncontrolled mixed-origin traffic. Proxy/tunnel support may move as a group where staged routing would add unnecessary risk.
- Do not run two copies of the same Syncthing identity concurrently. Coordinate phone endpoint changes and verify a harmless bidirectional note edit.
- Do not duplicate Tailscale machine identity through ordinary directory copying. Decide how guest membership and private endpoints will be established.
- Coordinate Pi-hole listener addresses and client DNS settings; keep management and backup recovery possible while DNS is moved.
- Validate Ente login, original media downloads, signed uploads, API/S3 compatibility and capacity guards; validate Nextcloud login and file reads/writes; validate custom API behavior and deployment reproducibility.
- Before cutover, the source is authoritative. After the destination accepts writes, rollback must reconcile those writes before source writers resume. Switching traffic back alone is insufficient.
- Retain source disks, backups, installer and recovery directories; deletion and host conversion require their own authorization.

## 10. Planner feedback received and remaining review

The owner supplied an external planner's opinion on December 20. The revised working proposal incorporates:

- Backup-preflight correction, independent backup and a real restore before disk reorganization/cutover.
- Separate OS/data disks; preserve Ente reservation and headroom.
- Local Coolify/Traefik in VM 100; destination tunnel activation follows isolated tests.
- Infrastructure guest afterwards; Pi-hole LXC remains optional.
- Stable guest addresses, autostart with DNS first, and workload-based CPU/memory testing.
- Monitoring outside Orion's failure domain when independent hardware becomes available.
- Manual recovery backed by independent storage, no HA/Ceph; eventual Orion-created cluster with an empty joining node.

Qualifications added during integration: CPU compatibility still requires both-host verification; smaller OS disks may require rebuilding the empty guest; same-host monitoring cannot detect its own host outage; staged service migration needs a mixed-origin routing plan and consistent data groups. No benchmark proves a particular CPU slowdown factor, and no PBS/QDevice hardware is established yet.

Remaining owner/planner decisions: independent backup hardware/capacity, RPO/RTO/retention, final OS/data disk sizes, retain/rebuild VM 100, stable addresses, optional Pi-hole LXC, final tunnel location, per-group cutover order/outages, observation-period duration and independent monitoring location.

For the next review, return a Markdown recommendation that:

1. Identifies incorrect assumptions and evidence that must be refreshed; separates observations from proposals.
2. Selects a guest layout that fits Orion and the intended second host, with resource/capacity budgets and reasons for each boundary.
3. Resolves ingress and Coolify ownership, with a concrete traffic diagram and application endpoint model.
4. Defines the virtual disk/mount design, Ente cap/guard treatment and database ownership.
5. Defines configuration management, private secret delivery and repeatable application deployment.
6. Specifies backup destinations, consistency method, retention, proposed RPO/RTO and restore tests.
7. Describes startup dependencies, failure behavior, monitoring and patching responsibilities.
8. Gives a staged migration/cutover/rollback strategy and a later second-host/cluster strategy, including joining-node constraints.
9. Lists decisions needing owner input and changes requiring separate operational approval.

Review the actual maintenance burden as well as scalability. Recommend keeping an existing component when rebuilding it has no concrete benefit. Do not execute commands or infer production authorization from this handoff.

## 11. References

Local evidence (paths relative to repository root):

- `.agent-work/audit/orion-migration-readiness/REPORT.md` — December 20 audit; private/ignored task artifact, so it may not accompany a shared copy of this document.
- `.agent-work/chg/orion-debian-vm/CHANGE_RECORD.md`, `VERIFICATION_REPORT.md` and `STATE.json` — accepted VM installation evidence in the same task directory.
- `.agents/memory/catalogs/{hosts,services,storage,network}.md` — local SKYSERVER inventory and scanner limitations.
- `ente/README.md`, `ente/ops/manage.py`, `ente/ops/ente.service` — capped storage and guarded lifecycle.
- `obsidian-sync/README.md`, `pihole/README.md` — private sync and DNS dependencies.
- `scripts/backup.py`, `scripts/verify-backup.py` — current backup/restore tooling.
- `records/proposals/CHG-20261116-002-backup-and-disaster-recovery.md` — earlier backup proposal, not proof of implementation.

Upstream references used in the architecture discussion; confirm current details and installed-version applicability during detailed design:

- [Proxmox FAQ: containers and Docker in QEMU VMs](https://github.com/proxmox/pve-docs/blob/master/pve-faq.adoc)
- [Proxmox cluster management: membership and quorum](https://github.com/proxmox/pve-docs/blob/master/pvecm.adoc)
- [Proxmox VM management: CPU models, migration and startup ordering](https://github.com/proxmox/pve-docs/blob/master/qm.adoc)

Operational authority: `.agents/rules/ops-guardrails.md`. Live changes require an approved scoped runbook and Apply Gate in the relevant task's `STATE.json`. This documentation request authorizes the handoff file only.

## Execution update — backup milestone, 2026-12-20

Run 20261220T041234296906Z now has a complete checksum-verified recovery bundle on Orion, outside stopped VM100, plus source and returned copies. Safe extraction and all-member metadata checks passed. Three copied PostgreSQL stores queried application tables; copied Nextcloud CLI booted; an authenticated file download matched the selected member in the immutable source archive. Private fixtures are stopped and retained. Owner production regression checks and final acceptance remain pending.

This is a manual recovery point. The existing scheduled backup remains failing/unmodified. Full Ente native media recovery and replacement-host restoration remain unverified. Preserve SKYSERVER as the live rollback source and different-host backup target during migration; do not convert it to Proxmox yet. The next planned implementation stage is VM100 OS/data disk layout and stable networking, followed by isolated workload restoration and load checks, before service cutover. Its live changes need a separate reviewed Apply scope.

Owner final regression confirmation: `all working`. Backup milestone accepted for the limited DB/Nextcloud/file recovery scope. Next: review VM100 OS/data disk layout, stable addressing and isolated restoration before cutover. Full Ente/replacement-host tests and recurring backup repair remain pending.

### VM100 storage preparation progress

Owner phase2 execution completed: original128 GiB scsi0 retained; new192 GiB scsi1 qcow2 attached with serial skyserver-data; VM100 running. Prior cold OS backup retained under /var/lib/vz/vm100-before-data.OHetbwTO and passed compression/VMA/checksum validation; actual isolated VM restore rehearsal remains pending. No guest data filesystem created yet. Guest previously reported DHCP192.168.1.56, agent active; router saved reservation confirmation pending. Detailed evidence: .agent-work/chg/orion-apps-storage-network/EXECUTION_LOG.md.

### Blocking capacity correction — Orion RAM

Latest owner Orion free output reports7.7 GiB total RAM (available5.2 GiB,swap unused), conflicting with earlier15–16 GiB planning. VM100 still configured8 GiB maximum. Treat earlier8 GiB apps +2 GiB infra sizing as unvalidated and unsuitable for this observed host capacity. Confirm host/balloon details and revise resource layout before starting additional guests or migrating workloads. VM100 data disk attached; no filesystem formatted, no application cutover.

Confirmed Orion usable RAM7.66GiB;VM100 ballooning disabled,max8GiB,current host use about642MiB. Prior8GiB apps plus2GiB infra proposal superseded. Proposed4GiB app VM for isolated testing,infra guest deferred;production sizing requires measured load and may require RAM upgrade or different placement. Memory change not applied yet.

Memory correction applied with owner approval: VM100 now4096MiB,balloon0,running;previous config retained /root/vm100-memory.JKoTotZn. This supersedes8GiB VM allocation in earlier sections. Guest verification and isolated workload load tests pending.

Guest verification after4GiB correction passed: about3.83GiB usable,agent active,.56 persisted. Device enumeration changed: data192GiB skyserver-data is now/dev/sda;OS128GiB drive-scsi0 is/dev/sdb,root UUID unchanged. Never use hard-coded sda/sdb for destructive operations; resolve intended serial,size and root exclusion at execution,then mount by UUID. No guest data filesystem yet.

Actual cold VM OS restore rehearsal PASS: backup restored to isolated VM101 with NIC removed before boot,1GiB RAM;original root UUID/agent verified and loopback-only networking observed. VM101 stopped;VM100 running again. Evidence /root/vm100-restore-rehearsal.JmODsb9Y. Temporary101 disk commitment must be removed or separately budgeted before migration;no deletion authorized yet. Full source application migration/Ente recovery remains pending.

Temporary VM101 and its test OS disk removed under exact owner confirmation `qm destroy 101`;original cold archive/rehearsal evidence retained. VM100 running,Orion406GiB free. Temporary capacity exception closed. Permanent disks128GiB OS +192GiB unformatted data remain;4GiB guest RAM.

Final DNS verification: VM100 getent ahostsv4 deb.debian.org returned exit0 and IPv4 records. Storage/network technical verification PASS;owner final acceptance pending. Next proposed stage: guarded Docker data-root on mounted data filesystem,exact-image/private-state restoration and isolated application/load tests. No new application stage authorized yet.

Owner final acceptance: `accepted`. chg/orion-apps-storage-network completed. All prior intermediate-state notes are historical. No authorization yet for Docker/application migration,source conversion or further cleanup.

## Owner priority update — direct migration, then Atlas

Owner requests quickest safe service migration so originalSKYSERVER can be reinstalled as Proxmox node **atlas**. Active preparation task chg/orion-direct-migration;scope authorized by exact request,Plan/Apply still pending. Preserve current topology insideVM100 initially;infra split deferred. Current source container sample about1.4GiB total is not peak usage. End-to-end path:.agent-work/chg/orion-direct-migration/MIGRATION-PATH.md. Finalsource erasure requires accepted cutover/recovery,off-source operator records and exact disk confirmation;temporary single-Orion hardware recovery gap must be explicit. No Proxmox installer or source rename authorized yet.

## Owner sequencing clarification

Owner approved the migration plan and requests this subsequent order: migrate services to Orion; install Proxmox on former SKYSERVER as Atlas; form Orion–Atlas cluster and validate Orange Pi quorum duties; then rebuild/refine architecture and distribute workloads. Cluster formation requires Atlas to exist first. These are accepted follow-on goals, not authorization to erase disks or run unreviewed cluster commands now. No HA/Ceph introduced.

## Latest owner steering — preservation before service repair

Owner accepts downtime and prioritizes no missing files/whole SKYSERVER preservation on Orion,with service repair later. Runtime Stage A has not been applied;previous pending Apply withdrawn to preparation. Active planning:.agent-work/chg/orion-direct-migration/PRESERVATION-FIRST.md. Current selective application archive does not cover every source file;separate offline whole-machine used-block image proposed,subject to console/liveUSB/transport/capacity and recovery validation. Source read-only root used192004182016bytes;physicaldisk500107862016bytes,UEFI/EFI+ext4+swap,Ente128000000000byte loop image onroot. No source erase or shutdown authorized. Ultimate sequence remains migrate/preserve→Atlas installation→cluster→architecture/load distribution.

Latest preservation method:owner has no liveUSB and requests LAN transfer. Active plan shifts to quiesced root/EFI file-level copy over SSH with full persistent coverage/content+metadata verification;not an atomic bootable image. No source stop/copy or runtime bootstrap executed. See updated PRESERVATION-FIRST.md.

### LAN preservation capture prepared

Owner full-root preflight PASS:1,300,215entries;1,099,386regular paths;190,541,753,574unique logical bytes;no read errors;EFI separately10files. Source archive budget fits32GiB reserve;Orion406GiB available. Fresh source capture/receiver suite staged,not run;12native preservation fixtures PASS. Active plan:.agent-work/chg/orion-direct-migration/PRESERVATION_PLAN.md. Source services will stay stopped per owner preference after capture;full private file reconstruction on Orion required. Later Atlas/cluster/rebuild remain pending.

### Preservation pause and reviewed tmp-scope fix

Run20261220T100116509626Z stopped during indexing after1.3Mentries because/tmp is separate tmpfs. No archives/whole-source completion marker produced. Diagnostic confirms source runtimes/Ente/mount/cron/time-sync inactive. New candidate includes root backing files via readonly nonrecursive view,EFI,and/tmp archive;reindexes into a NEW run using original stopped-service recovery context. No restart required. Old partial/code retained.25offline tests PASS;live fix/capture/Orion reconstruction pending. Exact annex:.agent-work/chg/orion-direct-migration/preservation/fixes/tmp-scope/RUNBOOK.md.

### Owner pause

Owner paused work until tomorrow. Source services remain stopped;preservation incomplete;fix not applied. Resume details:.agent-work/chg/orion-direct-migration/RESUME.md. No further live action or reminder scheduled.
