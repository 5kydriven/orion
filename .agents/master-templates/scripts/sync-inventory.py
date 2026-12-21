#!/usr/bin/env python3
"""
Read-only Homelab Inventory Scanner (Agent OS)

Detects what this server runs (OS/platform, containers, VMs/LXC, Kubernetes,
systemd, storage, network, firewall, VPN, reverse proxies, backups) and writes
token-lean catalogs to .agents/memory/catalogs/.

Safety contract:
  * READ-ONLY. Never starts, stops, reloads or edits anything.
  * stdlib only. Missing tools are skipped, never fatal.
  * Uses `sudo -n` only (never prompts). Unavailable root checks are reported
    as "needs root" scan gaps.
  * Never reads container env vars, .env contents, keys or full proxy dumps.
    All output passes through a secret redactor.

Usage:
  python3 .agents/scripts/sync-inventory.py                      # scan -> catalogs/*.md + inventory.json
  python3 .agents/scripts/sync-inventory.py --print-capabilities # FLAG=0/1 lines
  python3 .agents/scripts/sync-inventory.py --snapshot PATH.json # scan -> JSON snapshot only
  python3 .agents/scripts/sync-inventory.py --compare A.json B.json   # baseline vs post-change diff (markdown)
"""

import argparse
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OPS_ROOT = os.path.realpath(os.path.join(SCRIPT_DIR, '..', '..'))
CATALOG_DIR = os.path.join(OPS_ROOT, '.agents', 'memory', 'catalogs')
LINUX = platform.system() == 'Linux'

# Non-root users often lack sbin dirs in PATH (zpool, qm, pct, nft, ss live there).
if LINUX:
    _extra = ['/usr/local/sbin', '/usr/sbin', '/sbin']
    _path = os.environ.get('PATH', '').split(os.pathsep)
    os.environ['PATH'] = os.pathsep.join(_path + [p for p in _extra if p not in _path])

SKIPS = []
_SUDO_OK = None

# --------------------------------------------------------------------------
# Secret redaction (same rules as validate-artifact.py)
# --------------------------------------------------------------------------
_CRED = re.compile(
    r'(?i)\b([A-Z0-9_]*?(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|auth[_-]?key|client[_-]?secret)(?:_[A-Z0-9]+)*)\b'
    r'(["\']?\s*[:=]\s*["\']?)(?!\s|<|\*{3}|\[REDACTED|REDACTED|\$\{|\$\(|%\()[^\s"\'<>]{6,}'
)
_TOKENS = [
    re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)'),
    re.compile(r'\bghp_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b'),
    re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    re.compile(r'\bxox[abprs]-[A-Za-z0-9-]{10,}\b'),
    re.compile(r'\btskey-[a-z]+-[A-Za-z0-9-]{10,}\b'),
    re.compile(r'\bsk-[A-Za-z0-9_-]{20,}\b'),
    re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b'),
    re.compile(r'\$(?:2[aby]|apr1|6|5)\$[^\s:"\']{20,}'),
]


def redact(text):
    if not isinstance(text, str):
        return text
    text = _CRED.sub(lambda m: m.group(1) + m.group(2) + '[REDACTED]', text)
    for pat in _TOKENS:
        text = pat.sub('[REDACTED]', text)
    return text


def redact_obj(obj):
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    return redact(obj)


# --------------------------------------------------------------------------
# Command helpers
# --------------------------------------------------------------------------
def is_root():
    return hasattr(os, 'geteuid') and os.geteuid() == 0


def have(cmd):
    return shutil.which(cmd) is not None


def sudo_ok():
    global _SUDO_OK
    if _SUDO_OK is None:
        _SUDO_OK = False
        if LINUX and not is_root() and have('sudo'):
            try:
                p = subprocess.run(['sudo', '-n', 'true'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
                _SUDO_OK = p.returncode == 0
            except (OSError, subprocess.SubprocessError):
                _SUDO_OK = False
    return _SUDO_OK


def _exec(cmd, timeout, ok):
    env = dict(os.environ, LC_ALL='C', LANG='C')
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None, 'error'
    if p.returncode not in ok:
        return None, (p.stderr or '').lower()
    return p.stdout, ''


def run(cmd, root=False, timeout=20, ok=(0,), name=None):
    """Run a read-only command. root=True: as root if possible (sudo -n), else record a gap."""
    name = name or ' '.join(cmd[:3])
    if not have(cmd[0]):
        return None
    if root and not is_root():
        if not LINUX or not sudo_ok():
            SKIPS.append((name, 'needs root'))
            return None
        cmd = ['sudo', '-n'] + list(cmd)
    out, err = _exec(cmd, timeout, ok)
    if out is None and ('permission denied' in err or 'not permitted' in err):
        SKIPS.append((name, 'permission denied'))
    return out


def run_any(cmd, timeout=20, ok=(0,), name=None):
    """Try as current user first, then root via sudo -n."""
    if not have(cmd[0]):
        return None
    out, err = _exec(cmd, timeout, ok)
    if out is not None:
        return out
    if LINUX and not is_root() and sudo_ok():
        out, _ = _exec(['sudo', '-n'] + list(cmd), timeout, ok)
        if out is not None:
            return out
    if 'permission denied' in err or 'not permitted' in err or 'connect' in err:
        SKIPS.append((name or ' '.join(cmd[:3]), 'needs root or group membership'))
    return None


def read(path, limit=200000):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read(limit)
    except OSError:
        return None


def unescape(text):
    return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), text or '')


def jload(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def jlines(text):
    items = []
    for line in (text or '').splitlines():
        obj = jload(line.strip())
        if isinstance(obj, dict):
            items.append(obj)
    return items


def safe(fn, name):
    try:
        return fn()
    except Exception as e:  # never let one detector kill the scan
        SKIPS.append((name, 'detector error: ' + type(e).__name__))
        return {}


def human(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return str(n)
    for unit in ('B', 'K', 'M', 'G', 'T', 'P'):
        if abs(n) < 1024 or unit == 'P':
            return ('%.0f%s' % (n, unit)) if unit in ('B', 'K') else ('%.1f%s' % (n, unit))
        n /= 1024.0
    return str(n)


# --------------------------------------------------------------------------
# Detectors
# --------------------------------------------------------------------------
def scan_host():
    h = {'hostname': socket.gethostname(), 'kernel': platform.release(), 'arch': platform.machine(),
         'python': platform.python_version(), 'user': os.environ.get('SUDO_USER') or os.environ.get('USER') or os.environ.get('USERNAME', ''),
         'scanned_as_root': is_root(), 'sudo_nopasswd': is_root() or sudo_ok(), 'linux': LINUX}
    osr = {}
    for line in (read('/etc/os-release') or '').splitlines():
        if '=' in line:
            k, v = line.split('=', 1)
            osr[k.strip()] = v.strip().strip('"')
    h['os'] = osr.get('PRETTY_NAME') or platform.platform()
    h['os_id'] = osr.get('ID', platform.system().lower())
    h['os_like'] = osr.get('ID_LIKE', '')
    h['cpu_count'] = os.cpu_count()
    m = re.search(r'model name\s*:\s*(.+)', read('/proc/cpuinfo') or '')
    h['cpu_model'] = m.group(1).strip() if m else platform.processor()
    mem = read('/proc/meminfo') or ''
    for key, field in (('MemTotal', 'mem_total'), ('MemAvailable', 'mem_available')):
        mm = re.search(key + r':\s*(\d+)', mem)
        h[field] = int(mm.group(1)) * 1024 if mm else None
    up = (read('/proc/uptime') or '').split()
    h['uptime_days'] = round(float(up[0]) / 86400, 1) if up else None
    virt = run(['systemd-detect-virt'], ok=(0, 1))
    h['virtualization'] = (virt or '').strip() or None
    tz = run(['timedatectl', 'show', '-p', 'Timezone', '--value'])
    h['timezone'] = (tz or read('/etc/timezone') or '').strip() or None
    h['init'] = 'systemd' if os.path.isdir('/run/systemd/system') else ('unknown' if LINUX else platform.system())
    h['package_managers'] = [p for p in ('apt-get', 'dnf', 'yum', 'apk', 'pacman', 'zypper', 'nix-env', 'opkg') if have(p)]
    h['reboot_required'] = os.path.exists('/var/run/reboot-required')

    plat = []
    pve = run(['pveversion'])
    if pve:
        plat.append(pve.strip().splitlines()[0])
    ver = read('/etc/version') or ''
    if 'truenas' in ver.lower() or have('midclt'):
        plat.append('TrueNAS ' + ver.strip())
    unraid = read('/etc/unraid-version')
    if unraid:
        mm = re.search(r'version="?([^"\n]+)', unraid)
        plat.append('Unraid ' + (mm.group(1) if mm else ''))
    if have('omv-confdbadm') or os.path.isdir('/etc/openmediavault'):
        plat.append('OpenMediaVault')
    if os.path.exists('/etc/synoinfo.conf'):
        plat.append('Synology DSM')
    if os.path.exists('/etc/NIXOS'):
        plat.append('NixOS')
    model = read('/proc/device-tree/model') or ''
    if 'raspberry' in model.lower():
        plat.append(model.strip('\x00 \n'))
    h['platforms'] = plat

    # Security posture (read-only)
    sec = {}
    sshd = run(['sshd', '-T'], root=True, name='sshd -T')
    keys = ('port', 'permitrootlogin', 'passwordauthentication', 'pubkeyauthentication', 'kbdinteractiveauthentication')
    if sshd:
        for line in sshd.splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2 and parts[0] in keys:
                sec[parts[0]] = parts[1].strip()
        sec['source'] = 'sshd -T (effective)'
    else:
        files = ['/etc/ssh/sshd_config']
        d = '/etc/ssh/sshd_config.d'
        if os.path.isdir(d):
            files += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith('.conf')]
        for fp in files:
            for line in (read(fp) or '').splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2 and not parts[0].startswith('#') and parts[0].lower() in keys:
                    sec.setdefault(parts[0].lower(), parts[1].strip())
        if sec:
            sec['source'] = 'sshd_config (first match, not effective)'
        elif not have('sshd') and not os.path.exists('/etc/ssh/sshd_config'):
            sec['source'] = 'sshd not installed'
    groups = {}
    try:
        import grp
        for g in ('sudo', 'wheel', 'admin', 'docker', 'incus-admin', 'lxd', 'libvirt'):
            try:
                groups[g] = grp.getgrnam(g).gr_mem
            except KeyError:
                pass
    except ImportError:
        pass
    sec['groups'] = groups
    sec['fail2ban'] = have('fail2ban-client')
    sec['crowdsec'] = have('cscli')
    auto = read('/etc/apt/apt.conf.d/20auto-upgrades') or ''
    sec['auto_updates'] = ('unattended-upgrades' if re.search(r'Unattended-Upgrade\s+"1"', auto) else
                           'dnf-automatic' if os.path.exists('/etc/dnf/automatic.conf') else None)
    h['security'] = sec

    git = {}
    top = run(['git', '-C', OPS_ROOT, 'rev-parse', '--show-toplevel'])
    if top:
        git['root'] = top.strip()
        git['branch'] = (run(['git', '-C', OPS_ROOT, 'rev-parse', '--abbrev-ref', 'HEAD']) or '').strip()
        st = run(['git', '-C', OPS_ROOT, 'status', '--porcelain'])
        git['dirty_files'] = len([l for l in (st or '').splitlines() if l.strip()])
    h['git'] = git
    return h


def scan_storage():
    s = {'disks': [], 'filesystems': [], 'zpools': [], 'zfs_datasets': [], 'raid': [], 'lvm': [],
         'net_mounts': [], 'exports': [], 'smb_shares': []}
    lb = jload(run(['lsblk', '-J', '-b', '-o', 'NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,MODEL,ROTA']))
    for dev in (lb or {}).get('blockdevices', []) or []:
        if dev.get('type') in ('disk',) and not str(dev.get('name', '')).startswith(('loop', 'zram', 'ram')):
            s['disks'].append({'name': dev.get('name'), 'size': dev.get('size'), 'model': (dev.get('model') or '').strip(),
                               'rota': dev.get('rota'), 'parts': len(dev.get('children') or [])})
    skip_fs = {'tmpfs', 'devtmpfs', 'overlay', 'squashfs', 'proc', 'sysfs', 'efivarfs', 'nsfs', 'ramfs', 'autofs',
               'tracefs', 'fuse.lxcfs', 'zfs', 'shm', 'cgroup', 'cgroup2', 'devpts', 'fuse.gvfsd-fuse', 'rootfs'}
    ro_mounts = set()
    for line in (read('/proc/mounts') or '').splitlines():
        p = line.split()
        if len(p) >= 4 and 'ro' in p[3].split(','):
            ro_mounts.add(unescape(p[1]))
    df = run(['df', '-PTk']) or ''
    for line in df.splitlines()[1:]:
        p = line.split()
        if len(p) < 7 or p[1] in skip_fs:
            continue
        mnt = ' '.join(p[6:])
        if mnt.startswith(('/run', '/sys', '/proc', '/dev', '/snap', '/var/lib/docker', '/var/lib/containers', '/boot/efi')):
            continue
        try:
            s['filesystems'].append({'mount': mnt, 'type': p[1], 'size': int(p[2]) * 1024,
                                     'used_pct': int(p[5].rstrip('%')), 'source': p[0], 'ro': mnt in ro_mounts})
        except ValueError:
            continue
    zp = run(['zpool', 'list', '-H', '-p', '-o', 'name,size,alloc,free,health,cap'])
    for line in (zp or '').splitlines():
        p = line.split('\t')
        if len(p) >= 6:
            s['zpools'].append({'name': p[0], 'size': p[1], 'alloc': p[2], 'free': p[3], 'health': p[4], 'cap': p[5]})
    for pool in s['zpools']:
        ds = run(['zfs', 'list', '-H', '-p', '-d', '1', '-o', 'name,used,avail,mountpoint', pool['name']])
        for line in (ds or '').splitlines():
            p = line.split('\t')
            if len(p) >= 4:
                s['zfs_datasets'].append({'name': p[0], 'used': p[1], 'avail': p[2], 'mount': p[3]})
    if s['zpools']:
        snaps = run(['zfs', 'list', '-H', '-t', 'snapshot', '-o', 'name'], timeout=40)
        s['zfs_snapshot_count'] = len((snaps or '').splitlines()) if snaps is not None else None
        st = run(['zpool', 'status', '-x'])
        s['zpool_status'] = (st or '').strip().splitlines()[0] if st else None
    for line in (read('/proc/mdstat') or '').splitlines():
        if line.startswith('md'):
            s['raid'].append(line.strip())
    lv = run(['lvs', '--noheadings', '--units', 'b', '-o', 'lv_name,vg_name,lv_size'], root=True, name='lvs')
    for line in (lv or '').splitlines():
        p = line.split()
        if len(p) >= 3:
            s['lvm'].append({'lv': p[0], 'vg': p[1], 'size': p[2].rstrip('B')})
    btr = run(['findmnt', '-n', '-t', 'btrfs', '-o', 'TARGET'])
    s['btrfs_mounts'] = [l.strip() for l in (btr or '').splitlines() if l.strip()]
    for line in (read('/proc/mounts') or '').splitlines():
        p = line.split()
        if len(p) >= 3 and p[2] in ('nfs', 'nfs4', 'cifs', 'smb3', 'fuse.sshfs', 'fuse.rclone', '9p', 'virtiofs'):
            s['net_mounts'].append({'source': unescape(p[0]), 'mount': unescape(p[1]), 'type': p[2]})  # options omitted (may hold creds)
    for line in (read('/etc/exports') or '').splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            s['exports'].append(line.split()[0])
    smb = read('/etc/samba/smb.conf') or ''
    cur = None
    for line in smb.splitlines():
        line = line.strip()
        m = re.match(r'^\[([^\]]+)\]', line)
        if m:
            cur = m.group(1)
            if cur.lower() not in ('global', 'printers', 'print$', 'homes'):
                s['smb_shares'].append({'name': cur, 'path': ''})
            continue
        m = re.match(r'(?i)^path\s*=\s*(.+)', line)
        if m and s['smb_shares'] and s['smb_shares'][-1]['name'] == cur:
            s['smb_shares'][-1]['path'] = m.group(1).strip()
    tools = ['restic', 'borg', 'borgmatic', 'kopia', 'rclone', 'duplicati-cli', 'duplicity', 'rsnapshot', 'sanoid',
             'syncoid', 'zfs-auto-snapshot', 'snapper', 'proxmox-backup-client', 'vzdump', 'urbackupclientctl', 'timeshift']
    s['backup_tools'] = [t for t in tools if have(t)]
    return s


def _parse_ss(out):
    ports = {}
    for line in (out or '').splitlines():
        p = line.split()
        if len(p) < 5 or p[0] in ('Netid', 'State'):
            continue
        proto, local = p[0], p[4]
        if local.startswith('['):
            host, _, port = local[1:].partition(']:')
        else:
            host, _, port = local.rpartition(':')
        host = host.split('%')[0]
        if not port.isdigit():
            continue
        if host in ('0.0.0.0', '*', '::', ''):
            scope = 'all'
        elif host.startswith('127.') or host in ('::1',) or host.startswith('::ffff:127.'):
            scope = 'local'
        else:
            scope = host
        procs = sorted(set(re.findall(r'\("([^"]+)",pid=', line)))
        key = (proto, int(port), scope)
        ports.setdefault(key, set()).update(procs)
    return [{'proto': k[0], 'port': k[1], 'scope': k[2], 'process': ','.join(sorted(v))}
            for k, v in sorted(ports.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2]))]


def scan_network():
    n = {'interfaces': [], 'hidden_interfaces': 0, 'default_route': None, 'lan_cidr': None, 'dns': [], 'search': [],
         'listening': [], 'listening_partial': False, 'firewall': {}, 'vpn': {}, 'proxy_routes': [], 'certs': []}
    links = {}
    for l in jload(run(['ip', '-j', '-d', 'link'])) or []:
        links[l.get('ifname')] = ((l.get('linkinfo') or {}).get('info_kind') or ('loopback' if l.get('link_type') == 'loopback' else 'ether'))
    addrs = jload(run(['ip', '-j', 'addr']))
    noisy = ('veth', 'tap', 'fwbr', 'fwpr', 'fwln', 'cali', 'flannel', 'cni', 'vxlan.calico', 'lxc', 'kube-ipvs')
    if addrs:
        for a in addrs:
            name = a.get('ifname', '')
            if name == 'lo':
                continue
            if name.startswith(noisy):
                n['hidden_interfaces'] += 1
                continue
            ips = ['%s/%s' % (i.get('local'), i.get('prefixlen')) for i in a.get('addr_info', [])
                   if i.get('local') and not str(i.get('local')).startswith('fe80')]
            if name.startswith('br-') and not ips:
                n['hidden_interfaces'] += 1
                continue
            n['interfaces'].append({'name': name, 'kind': links.get(name, ''), 'state': a.get('operstate', ''), 'addresses': ips})
    else:
        for line in (run(['ip', '-br', 'addr']) or '').splitlines():
            p = line.split()
            if p and p[0] != 'lo' and not p[0].startswith(noisy):
                n['interfaces'].append({'name': p[0].split('@')[0], 'kind': '', 'state': p[1] if len(p) > 1 else '',
                                        'addresses': [x for x in p[2:] if not x.startswith('fe80')]})
    routes = jload(run(['ip', '-j', 'route']))
    if routes:
        for r in routes:
            if r.get('dst') == 'default':
                n['default_route'] = {'gateway': r.get('gateway'), 'dev': r.get('dev')}
                break
    else:
        m = re.search(r'default via (\S+) dev (\S+)', run(['ip', 'route']) or '')
        if m:
            n['default_route'] = {'gateway': m.group(1), 'dev': m.group(2)}
    if n['default_route']:
        for i in n['interfaces']:
            if i['name'] == n['default_route']['dev']:
                for a in i['addresses']:
                    if ':' not in a:
                        try:
                            n['lan_cidr'] = str(ipaddress.ip_interface(a).network)
                            n['primary_ip'] = a.split('/')[0]
                        except ValueError:
                            pass
                        break
    resolv = read('/etc/resolv.conf') or ''
    n['dns'] = re.findall(r'^nameserver\s+(\S+)', resolv, re.M)
    m = re.search(r'^search\s+(.+)$', resolv, re.M)
    n['search'] = m.group(1).split() if m else []
    if n['dns'] == ['127.0.0.53']:
        rd = run(['resolvectl', 'dns']) or ''
        upstream = sorted(set(re.findall(r'(\d+\.\d+\.\d+\.\d+|[0-9a-f]*:[0-9a-f:]+)', rd.split(':', 1)[-1] if rd else '')))
        n['dns_upstream'] = [u for u in upstream if u not in ('127.0.0.53',)]

    out = run(['ss', '-H', '-tulpn'], root=True, name='ss -tulpn (process names)')
    if out is None:
        out = run(['ss', '-H', '-tuln']) or run(['ss', '-tuln'])
        n['listening_partial'] = out is not None
    n['listening'] = _parse_ss(out)

    fw = n['firewall']
    if have('ufw'):
        u = run(['ufw', 'status', 'verbose'], root=True, name='ufw status')
        if u:
            fw['ufw'] = {'status': (re.search(r'Status:\s*(\S+)', u) or [None, '?'])[1],
                         'default': (re.search(r'Default:\s*(.+)', u) or [None, '?'])[1].strip(),
                         'rules': [l.strip() for l in u.split('--', 1)[-1].splitlines() if l.strip() and not l.strip().startswith('-')][:40]}
    if have('firewall-cmd'):
        st = run(['firewall-cmd', '--state'], ok=(0, 252))
        if st:
            zones = run(['firewall-cmd', '--get-active-zones']) or ''
            fw['firewalld'] = {'state': st.strip(), 'active_zones': [z for z in zones.splitlines() if z and not z.startswith(' ')]}
    nft = run(['nft', 'list', 'ruleset'], root=True, name='nft list ruleset')
    if nft is not None:
        tables = re.findall(r'^table (\S+ \S+)', nft, re.M)
        hooks = re.findall(r'type filter hook (\w+) priority [^;]+;\s*policy (\w+);', nft)
        rules = len(re.findall(r'\b(accept|drop|reject|jump|goto|dnat|snat|masquerade)\b', nft))
        fw['nftables'] = {'tables': tables, 'policies': ['%s:%s' % h for h in hooks], 'rule_count': rules}
    ipt = run(['iptables', '-S'], root=True, name='iptables -S')
    if ipt is not None:
        fw['iptables'] = {'policies': re.findall(r'^-P (\S+ \S+)', ipt, re.M),
                          'rule_count': len(re.findall(r'^-A ', ipt, re.M)),
                          'docker_chains': 'DOCKER' in ipt}
    if have('pve-firewall'):
        pf = run(['pve-firewall', 'status'], root=True, name='pve-firewall status')
        if pf:
            fw['pve-firewall'] = pf.strip().splitlines()[0]

    vpn = n['vpn']
    wg = [i['name'] for i in n['interfaces'] if i['kind'] == 'wireguard' or i['name'].startswith('wg')]
    if wg:
        vpn['wireguard_interfaces'] = wg
    ts = jload(run(['tailscale', 'status', '--json']))
    if isinstance(ts, dict):
        me = ts.get('Self') or {}
        vpn['tailscale'] = {'state': ts.get('BackendState'), 'hostname': me.get('HostName'),
                            'ips': me.get('TailscaleIPs'), 'peers': len(ts.get('Peer') or {})}
        funnel = run(['tailscale', 'funnel', 'status'])
        if funnel and 'no serve config' not in funnel.lower():
            vpn['tailscale']['funnel_or_serve'] = [l.strip() for l in funnel.splitlines() if l.strip()][:10]
    if have('zerotier-cli'):
        zt = run(['zerotier-cli', 'listnetworks'], root=True, name='zerotier-cli')
        if zt:
            vpn['zerotier_networks'] = len(zt.splitlines()) - 1
    if have('netbird'):
        nb = run(['netbird', 'status'])
        if nb:
            vpn['netbird'] = nb.strip().splitlines()[0]
    if have('cloudflared'):
        vpn['cloudflared_binary'] = True

    n['proxy_routes'] = scan_proxy_files()
    cb = run(['certbot', 'certificates'], root=True, name='certbot certificates', timeout=40)
    if cb:
        for block in cb.split('Certificate Name:')[1:]:
            name = block.split('\n', 1)[0].strip()
            dm = re.search(r'Domains:\s*(.+)', block)
            ex = re.search(r'Expiry Date:\s*(.+)', block)
            n['certs'].append({'name': name, 'domains': dm.group(1).strip() if dm else '',
                               'expiry': ex.group(1).strip() if ex else ''})
    return n


def scan_proxy_files():
    routes = []
    files = []
    for d in ('/etc/nginx/sites-enabled', '/etc/nginx/conf.d'):
        if os.path.isdir(d):
            files += [os.path.join(d, f) for f in sorted(os.listdir(d))]
    for fp in files:
        text = read(fp) or ''
        for names in re.findall(r'^\s*server_name\s+([^;]+);', text, re.M):
            for host in names.split():
                if host not in ('_', 'localhost'):
                    routes.append({'proxy': 'nginx', 'route': host, 'source': fp})
    caddyfiles = ['/etc/caddy/Caddyfile'] + find_files(OPS_ROOT, lambda f: f == 'Caddyfile', depth=4)
    for fp in caddyfiles:
        text = read(fp)
        if not text:
            continue
        depth = 0
        for line in text.splitlines():
            s = line.split('#', 1)[0].strip()
            if depth == 0 and s.endswith('{') and s != '{' and not s.startswith('('):
                for site in s[:-1].replace(',', ' ').split():
                    routes.append({'proxy': 'caddy', 'route': site, 'source': fp})
            depth += s.count('{') - s.count('}')
            depth = max(depth, 0)
    hp = read('/etc/haproxy/haproxy.cfg') or ''
    for kind, name in re.findall(r'^(frontend|backend|listen)\s+(\S+)', hp, re.M):
        routes.append({'proxy': 'haproxy', 'route': '%s %s' % (kind, name), 'source': '/etc/haproxy/haproxy.cfg'})
    return routes


SAFE_LABEL = re.compile(r'^(com\.docker\.compose\.(project|service|project\.working_dir|project\.config_files)'
                        r'|traefik\.enable|traefik\.http\.routers\.[^.]+\.(rule|entrypoints))$')


def _published(ports_str):
    out = []
    for host, hport, cport, proto in re.findall(r'(?:(\[?[0-9a-fA-F:.]*\]?):)?(\d+)->(\d+)/(tcp|udp)', ports_str or ''):
        host = host.strip('[]')
        scope = 'all' if host in ('', '0.0.0.0', '::') else ('local' if host.startswith('127.') or host == '::1' else host)
        item = '%s:%s->%s/%s' % (scope, hport, cport, proto)
        if item not in out:
            out.append(item)
    return out


def scan_containers():
    c = {'engine': None, 'containers': [], 'stacks': {}, 'networks': [], 'volume_count': None}
    cli = 'docker' if have('docker') else ('podman' if have('podman') else None)
    if not cli:
        return c
    info = jload(run_any([cli, 'info', '--format', '{{json .}}'], name=cli + ' info'))
    if isinstance(info, dict):
        c['engine'] = {'cli': cli, 'version': info.get('ServerVersion') or (info.get('version') or {}).get('Version'),
                       'storage_driver': info.get('Driver') or (info.get('store') or {}).get('graphDriverName'),
                       'root_dir': info.get('DockerRootDir') or (info.get('store') or {}).get('graphRoot'),
                       'rootless': 'rootless' in json.dumps(info.get('SecurityOptions', '')) or bool((info.get('host') or {}).get('security', {}).get('rootless'))}
    else:
        c['engine'] = {'cli': cli, 'version': None, 'note': 'daemon unreachable for this user'}
        SKIPS.append((cli + ' info', 'daemon unreachable (not running, or needs %s group / root)' % cli))
        return c
    rows = jlines(run_any([cli, 'ps', '-a', '--format', '{{json .}}'], name=cli + ' ps'))
    for r in rows:
        r['ID'] = r.get('ID') or r.get('Id') or ''
    ids = [r['ID'] for r in rows if r['ID']]
    details = {}
    if ids:
        # one JSON object per container: label values may contain any character (e.g. Traefik "||" rules)
        fmt = ('{"id":{{json .Id}},"restart":{{json .HostConfig.RestartPolicy.Name}},"net":{{json .HostConfig.NetworkMode}},'
               '"priv":{{json .HostConfig.Privileged}},"labels":{{json .Config.Labels}},"mounts":{{json .Mounts}}}')
        for obj in jlines(run_any([cli, 'inspect', '--format', fmt] + ids, timeout=40, name=cli + ' inspect')):
            labels = {k: v for k, v in (obj.get('labels') or {}).items() if SAFE_LABEL.match(k)}
            mounts = [{'type': m.get('Type'), 'source': m.get('Source') or m.get('Name'), 'dest': m.get('Destination'), 'rw': m.get('RW')}
                      for m in (obj.get('mounts') or []) if isinstance(m, dict)]
            details[str(obj.get('id', ''))[:12]] = {'restart': obj.get('restart'), 'network_mode': obj.get('net'),
                                                    'privileged': obj.get('priv') is True, 'labels': labels, 'mounts': mounts}
    for r in rows:
        name = r.get('Names')
        name = name[0] if isinstance(name, list) else name
        d = details.get(str(r.get('ID', ''))[:12], {})
        img = r.get('Image', '')
        base = img.split('@')[0]
        latest = '@sha256' not in img and (base.endswith(':latest') or ':' not in base.rsplit('/', 1)[-1])
        ports = r.get('Ports')
        if isinstance(ports, list):  # podman
            pub = ['%s:%s->%s/%s' % ('all' if p.get('host_ip') in ('', '0.0.0.0', None) else p.get('host_ip'),
                                       p.get('host_port'), p.get('container_port'), p.get('protocol', 'tcp')) for p in ports]
        else:
            pub = _published(ports)
        labels = d.get('labels', {})
        project = labels.get('com.docker.compose.project', '')
        flags = []
        if latest:
            flags.append('latest-tag')
        if d.get('privileged'):
            flags.append('privileged')
        if d.get('network_mode') == 'host':
            flags.append('host-net')
        if any('docker.sock' in str(m.get('source', '')) or 'podman.sock' in str(m.get('source', '')) for m in d.get('mounts', [])):
            flags.append('docker.sock')
        if d.get('restart') in ('', 'no', None) and d:
            flags.append('no-restart')
        c['containers'].append({'name': name, 'image': img, 'state': r.get('State', ''), 'status': r.get('Status', ''),
                                'restart': d.get('restart'), 'ports': pub, 'stack': project, 'flags': flags,
                                'routes': [v for k, v in labels.items() if k.endswith('.rule')],
                                'binds': sorted(set(str(m.get('source')) for m in d.get('mounts', []) if m.get('type') == 'bind'))})
        if project:
            st = c['stacks'].setdefault(project, {'working_dir': labels.get('com.docker.compose.project.working_dir', ''),
                                                  'running': 0, 'total': 0})
            st['total'] += 1
            st['running'] += 1 if r.get('State') == 'running' else 0
    for net in jlines(run_any([cli, 'network', 'ls', '--format', '{{json .}}'], name=cli + ' network ls')):
        if net.get('Name') not in ('bridge', 'host', 'none'):
            c['networks'].append({'name': net.get('Name'), 'driver': net.get('Driver')})
    vols = run_any([cli, 'volume', 'ls', '-q'], name=cli + ' volume ls')
    c['volume_count'] = len(vols.splitlines()) if vols is not None else None
    if os.path.isdir('/etc/containers/systemd'):
        c['quadlets'] = sorted(os.listdir('/etc/containers/systemd'))
    return c


def scan_virtualization():
    v = {'guests': [], 'storage': [], 'backup_jobs': [], 'nodes': []}
    if have('pvesh'):
        res = jload(run(['pvesh', 'get', '/cluster/resources', '--output-format', 'json'], root=True, name='pvesh resources', timeout=30))
        for r in res or []:
            t = r.get('type')
            if t in ('qemu', 'lxc'):
                v['guests'].append({'id': r.get('vmid'), 'name': r.get('name'), 'type': 'vm' if t == 'qemu' else 'lxc',
                                    'status': r.get('status'), 'node': r.get('node'), 'mem': r.get('maxmem'),
                                    'template': bool(r.get('template')), 'tags': r.get('tags', '')})
            elif t == 'storage':
                v['storage'].append({'name': r.get('storage'), 'kind': r.get('plugintype'), 'status': r.get('status'),
                                     'used': r.get('disk'), 'size': r.get('maxdisk'), 'node': r.get('node')})
            elif t == 'node':
                v['nodes'].append({'name': r.get('node'), 'status': r.get('status')})
        jobs = jload(run(['pvesh', 'get', '/cluster/backup', '--output-format', 'json'], root=True, name='pvesh backup jobs'))
        for j in jobs or []:
            v['backup_jobs'].append({'id': j.get('id'), 'schedule': j.get('schedule') or j.get('starttime'),
                                     'storage': j.get('storage'), 'targets': 'all' if j.get('all') else j.get('vmid'),
                                     'mode': j.get('mode'), 'enabled': j.get('enabled', 1)})
        if res is None:
            for cmd, typ in ((['qm', 'list'], 'vm'), (['pct', 'list'], 'lxc')):
                for line in (run(cmd, root=True, name=' '.join(cmd)) or '').splitlines()[1:]:
                    p = line.split()
                    if len(p) >= 3:
                        v['guests'].append({'id': p[0], 'name': p[1] if typ == 'vm' else p[-1], 'type': typ,
                                            'status': p[2] if typ == 'vm' else p[1]})
    if have('virsh'):
        for line in (run(['virsh', 'list', '--all'], root=True, name='virsh list') or '').splitlines()[2:]:
            p = line.split(None, 2)
            if len(p) >= 3:
                v['guests'].append({'id': p[0], 'name': p[1], 'type': 'libvirt', 'status': p[2].strip()})
    for cli in ('incus', 'lxc'):
        if have(cli) and not (cli == 'lxc' and have('pct')):
            for line in (run_any([cli, 'list', '-f', 'csv', '-c', 'nst'], name=cli + ' list') or '').splitlines():
                p = line.split(',')
                if len(p) >= 3:
                    v['guests'].append({'id': p[0], 'name': p[0], 'type': cli + '-' + p[2].lower(), 'status': p[1]})
            break
    return v


def scan_k8s():
    k = {'cli': None, 'nodes': [], 'workloads': [], 'ingress': [], 'exposed_svcs': [], 'helm': [], 'gitops': []}
    if have('kubectl'):
        base, root = ['kubectl'], False
    elif have('k3s'):
        base, root = ['k3s', 'kubectl'], True
    elif have('microk8s'):
        base, root = ['microk8s', 'kubectl'], False
    else:
        return k

    def kc(args, name):
        cmd = base + args
        return run(cmd, root=True, name=name, timeout=30) if root else run_any(cmd, timeout=30, name=name)

    nodes = kc(['get', 'nodes', '--no-headers', '-o', 'wide'], 'kubectl get nodes')
    if nodes is None:
        return k
    k['cli'] = ' '.join(base)
    for line in nodes.splitlines():
        p = line.split()
        if len(p) >= 6:
            k['nodes'].append({'name': p[0], 'status': p[1], 'roles': p[2], 'version': p[4], 'ip': p[5]})
    for line in (kc(['get', 'deploy,sts,ds', '-A', '--no-headers'], 'kubectl workloads') or '').splitlines():
        p = line.split()
        if len(p) >= 3:
            k['workloads'].append({'ns': p[0], 'name': p[1], 'ready': p[2]})
    for line in (kc(['get', 'ingress', '-A', '--no-headers'], 'kubectl ingress') or '').splitlines():
        p = line.split()
        if len(p) >= 4:
            k['ingress'].append({'ns': p[0], 'name': p[1], 'hosts': p[3]})
    for line in (kc(['get', 'svc', '-A', '--no-headers'], 'kubectl svc') or '').splitlines():
        p = line.split()
        if len(p) >= 6 and p[2] in ('LoadBalancer', 'NodePort'):
            k['exposed_svcs'].append({'ns': p[0], 'name': p[1], 'type': p[2], 'ports': p[5]})
    if have('helm'):
        for r in jload(run_any(['helm', 'list', '-A', '-o', 'json'], name='helm list')) or []:
            k['helm'].append({'name': r.get('name'), 'ns': r.get('namespace'), 'chart': r.get('chart'), 'status': r.get('status')})
    nss = kc(['get', 'ns', '--no-headers', '-o', 'custom-columns=N:.metadata.name'], 'kubectl ns') or ''
    for ns, tool in (('flux-system', 'flux'), ('argocd', 'argocd')):
        if re.search(r'^' + ns + r'$', nss, re.M):
            k['gitops'].append(tool)
    return k


BASE_UNITS = ('systemd-', 'dbus', 'getty@', 'serial-getty@', 'user@', 'polkit', 'rsyslog', 'cron', 'atd', 'irqbalance',
              'multipathd', 'udisks2', 'upower', 'accounts-daemon', 'networkd-dispatcher', 'packagekit', 'snapd',
              'unattended-upgrades', 'chrony', 'ntp', 'rtkit', 'wpa_supplicant', 'ModemManager', 'NetworkManager',
              'avahi', 'thermald', 'smartmontools', 'lvm2', 'blk-availability', 'kmod', 'qemu-guest-agent', 'open-vm-tools',
              'getty', 'console-', 'keyboard-', 'setvtrgb', 'apparmor', 'ufw', 'cloud-', 'finalrd', 'plymouth', 'rpcbind',
              'pve-cluster', 'pvedaemon', 'pveproxy', 'pvestatd', 'pve-', 'spiceproxy', 'lxc', 'lxcfs', 'corosync',
              'watchdog-mux', 'ksmtuned', 'qmeventd', 'postfix', 'zfs-zed', 'iscsid', 'open-iscsi', 'containerd')
BASE_TIMERS = ('apt-daily', 'fstrim', 'logrotate', 'man-db', 'systemd-tmpfiles', 'e2scrub', 'motd-news', 'dpkg-db-backup',
               'phpsessionclean', 'snapd', 'update-notifier', 'ua-timer', 'fwupd', 'plocate', 'mlocate', 'sysstat',
               'pve-daily-update', 'shadow', 'man-db')


def scan_systemd():
    s = {'running': [], 'base_count': 0, 'failed': [], 'timers': [], 'cron_d': [], 'user_crontab_entries': None}
    if have('systemctl'):
        out = run(['systemctl', 'list-units', '--type=service', '--state=running', '--no-legend', '--plain', '--no-pager'])
        for line in (out or '').splitlines():
            p = line.split()
            if not p:
                continue
            u = p[0].replace('.service', '')
            if u.startswith(BASE_UNITS):
                s['base_count'] += 1
            else:
                s['running'].append(u)
        failed = run(['systemctl', '--failed', '--no-legend', '--plain', '--no-pager'])
        s['failed'] = [l.split()[0] for l in (failed or '').splitlines() if l.split() and l.split()[0] not in ('●', '*')]
        s['failed'] += [l.split()[1] for l in (failed or '').splitlines() if l.split()[:1] in (['●'], ['*']) and len(l.split()) > 1]
        timers = run(['systemctl', 'list-timers', '--all', '--no-legend', '--no-pager'])
        for t in sorted(set(re.findall(r'(\S+)\.timer', timers or ''))):
            if not t.startswith(BASE_TIMERS):
                s['timers'].append(t)
    if os.path.isdir('/etc/cron.d'):
        s['cron_d'] = sorted(f for f in os.listdir('/etc/cron.d') if not f.startswith('.'))
    ct = run(['crontab', '-l'], ok=(0, 1))
    if ct is not None:
        s['user_crontab_entries'] = len([l for l in ct.splitlines() if l.strip() and not l.strip().startswith('#')])
    return s


def find_files(root, pred, depth=4):
    found = []
    skip = {'.git', 'node_modules', '.agent-work', '.agents', '.cache', 'venv', '.venv', '__pycache__'}
    root = os.path.abspath(root)
    base_depth = root.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        if dirpath.count(os.sep) - base_depth >= depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if d not in skip]
        for f in filenames:
            if pred(f):
                found.append(os.path.join(dirpath, f))
        if len(found) > 300:
            break
    return found


def scan_config_as_code(containers):
    c = {}
    compose_re = re.compile(r'^(docker-)?compose(\.[\w-]+)?\.ya?ml$')
    c['compose_files'] = [os.path.relpath(p, OPS_ROOT).replace(os.sep, '/') for p in find_files(OPS_ROOT, compose_re.match)]
    c['ansible'] = bool(find_files(OPS_ROOT, lambda f: f in ('ansible.cfg',) or f.startswith('playbook'), depth=3)) or have('ansible-playbook')
    c['terraform'] = bool(find_files(OPS_ROOT, lambda f: f.endswith('.tf'), depth=3))
    c['terraform_cli'] = [t for t in ('terraform', 'tofu') if have(t)]
    c['k8s_manifests'] = bool(find_files(OPS_ROOT, lambda f: f in ('kustomization.yaml', 'Chart.yaml', 'helmfile.yaml'), depth=4))
    c['nix'] = os.path.exists('/etc/NIXOS') or os.path.exists('/etc/nixos/flake.nix')
    c['etckeeper'] = os.path.isdir('/etc/.git') or have('etckeeper')
    envs = find_files(OPS_ROOT, lambda f: f == '.env' or f.endswith('.env'), depth=4)
    for st in (containers.get('stacks') or {}).values():
        wd = st.get('working_dir')
        if wd and os.path.isfile(os.path.join(wd, '.env')) and os.path.join(wd, '.env') not in envs:
            envs.append(os.path.join(wd, '.env'))
    loose = []
    for e in envs:
        try:
            if os.stat(e).st_mode & 0o077:
                loose.append(e)
        except OSError:
            pass
    c['env_files'] = len(envs)
    c['env_files_loose_perms'] = loose[:20] if LINUX else []
    root = os.path.realpath(OPS_ROOT)
    c['stacks_outside_root'] = sorted(set(st['working_dir'] for st in (containers.get('stacks') or {}).values()
                                          if st.get('working_dir') and not os.path.realpath(st['working_dir']).startswith(root)))
    return c


ROLE_KEYWORDS = {
    'reverse_proxy': ['nginx-proxy-manager', 'traefik', 'caddy', 'nginx', 'haproxy', 'swag', 'zoraxy'],
    'tunnel_wan': ['cloudflared', 'frpc', 'frps', 'ngrok', 'pangolin', 'newt'],
    'dns': ['pihole', 'pi-hole', 'adguard', 'unbound', 'bind9', 'named', 'dnsmasq', 'technitium', 'coredns', 'blocky'],
    'vpn': ['wireguard', 'wg-easy', 'wg-quick', 'tailscale', 'headscale', 'openvpn', 'zerotier', 'netbird', 'gluetun'],
    'monitoring': ['prometheus', 'grafana', 'node-exporter', 'node_exporter', 'uptime-kuma', 'netdata', 'loki', 'promtail',
                   'alertmanager', 'zabbix', 'beszel', 'glances', 'influxdb', 'telegraf', 'cadvisor', 'gatus', 'scrutiny'],
    'backup': ['restic', 'borg', 'borgmatic', 'duplicati', 'kopia', 'proxmox-backup', 'rsnapshot', 'urbackup', 'sanoid',
               'syncoid', 'backrest', 'resticprofile'],
    'media': ['plex', 'jellyfin', 'emby', 'sonarr', 'radarr', 'lidarr', 'readarr', 'prowlarr', 'bazarr', 'qbittorrent',
              'transmission', 'sabnzbd', 'nzbget', 'overseerr', 'jellyseerr', 'tautulli', 'immich', 'photoprism', 'navidrome',
              'audiobookshelf', 'kavita'],
    'home_automation': ['home-assistant', 'homeassistant', 'mosquitto', 'zigbee2mqtt', 'node-red', 'esphome', 'frigate', 'scrypted'],
    'identity_sso': ['authelia', 'authentik', 'keycloak', 'lldap', 'zitadel', 'kanidm', 'pocket-id'],
    'secrets': ['vaultwarden', 'bitwarden', 'vault', 'infisical'],
    'files_sync': ['nextcloud', 'syncthing', 'seafile', 'minio', 'filebrowser', 'samba', 'smbd', 'nfs-server', 'paperless'],
    'database': ['postgres', 'postgresql', 'mariadb', 'mysql', 'redis', 'valkey', 'mongo', 'mongod', 'timescale'],
    'ci_dev': ['gitea', 'forgejo', 'gitlab', 'jenkins', 'woodpecker', 'drone', 'harbor', 'registry', 'act_runner'],
    'dashboard': ['homepage', 'homarr', 'heimdall', 'dashy', 'organizr', 'glance', 'flame'],
    'management': ['portainer', 'watchtower', 'dockge', 'komodo', 'cockpit', 'webmin', 'diun', 'yacht', 'wud'],
}


def detect_roles(data):
    names = set()
    for c in data['containers'].get('containers', []):
        img = c['image'].split('@')[0].rsplit(':', 1)[0] if ':' in c['image'].rsplit('/', 1)[-1] else c['image'].split('@')[0]
        names.add(img.lower().rsplit('/', 1)[-1])
        names.add(str(c['name']).lower())
    names.update(u.lower() for u in data['systemd'].get('running', []))
    names.update(w['name'].lower() for w in data['k8s'].get('workloads', []))
    for p in data['network'].get('listening', []):
        names.update(x.lower() for x in p['process'].split(',') if x)
    roles = {}
    for role, kws in ROLE_KEYWORDS.items():
        hits = sorted(n for n in names if any(n == k or n.startswith(k + '-') or n.startswith(k + '_') or n.startswith(k + '@')
                                             or n.endswith('-' + k) or n == k + 'd' or k in n.split('-') for k in kws))
        if hits:
            roles[role] = hits[:15]
    return roles


def capabilities(d):
    h, s, n, c, v, k, sd, cac = (d['host'], d['storage'], d['network'], d['containers'], d['virtualization'],
                                 d['k8s'], d['systemd'], d['config_as_code'])
    roles = d['roles']
    fw = n.get('firewall', {})
    plats = ' '.join(h.get('platforms', [])).lower()
    caps = {
        'HAS_SYSTEMD': h.get('init') == 'systemd',
        'HAS_DOCKER': bool(c.get('engine')) and c['engine'].get('cli') == 'docker',
        'HAS_COMPOSE': bool(c.get('stacks')) or bool(cac.get('compose_files')),
        'HAS_PODMAN': have('podman'),
        'HAS_PROXMOX': have('pveversion'),
        'HAS_LIBVIRT': have('virsh'),
        'HAS_LXD': have('incus') or (have('lxc') and not have('pct')),
        'HAS_K8S': bool(k.get('cli')),
        'HAS_HELM': have('helm'),
        'HAS_ZFS': bool(s.get('zpools')),
        'HAS_BTRFS': bool(s.get('btrfs_mounts')),
        'HAS_MDADM': bool(s.get('raid')),
        'HAS_LVM': bool(s.get('lvm')),
        'HAS_NFS_SMB': bool(s.get('exports') or s.get('smb_shares') or s.get('net_mounts')),
        'HAS_UFW': 'ufw' in fw,
        'HAS_FIREWALLD': 'firewalld' in fw,
        'HAS_NFTABLES': bool(fw.get('nftables', {}).get('rule_count')),
        'HAS_IPTABLES': bool(fw.get('iptables', {}).get('rule_count')),
        'HAS_NETPLAN': os.path.isdir('/etc/netplan') and bool(os.listdir('/etc/netplan')),
        'HAS_IFUPDOWN': os.path.isfile('/etc/network/interfaces'),
        'HAS_NETWORKMANAGER': have('nmcli'),
        'HAS_NGINX': have('nginx') or any(r['proxy'] == 'nginx' for r in n.get('proxy_routes', [])),
        'HAS_CADDY': have('caddy') or any(r['proxy'] == 'caddy' for r in n.get('proxy_routes', [])),
        'HAS_TRAEFIK': any('traefik' in x for x in roles.get('reverse_proxy', [])),
        'HAS_HAPROXY': have('haproxy'),
        'HAS_REVERSE_PROXY': bool(roles.get('reverse_proxy')) or bool(n.get('proxy_routes')),
        'HAS_DNS_SERVER': bool(roles.get('dns')),
        'HAS_VPN': bool(n.get('vpn')) or bool(roles.get('vpn')),
        'HAS_TAILSCALE': 'tailscale' in n.get('vpn', {}),
        'HAS_WIREGUARD': bool(n.get('vpn', {}).get('wireguard_interfaces')),
        'HAS_MONITORING': bool(roles.get('monitoring')),
        'HAS_BACKUP_TOOL': bool(s.get('backup_tools') or roles.get('backup') or v.get('backup_jobs')),
        'HAS_ANSIBLE': bool(cac.get('ansible')),
        'HAS_TERRAFORM': bool(cac.get('terraform')),
        'HAS_NIXOS': bool(cac.get('nix')),
        'IS_UNRAID': 'unraid' in plats,
        'IS_TRUENAS': 'truenas' in plats,
        'IS_NAS_OS': any(x in plats for x in ('unraid', 'truenas', 'openmediavault', 'synology')),
        'HAS_APT': have('apt-get'),
        'HAS_DNF': have('dnf'),
        'HAS_APK': have('apk'),
        'HAS_PACMAN': have('pacman'),
        'HAS_GIT_REPO': bool(h.get('git')),
        'HAS_SUDO_NOPASSWD': bool(h.get('sudo_nopasswd')),
    }
    return caps


def risks(d):
    if not LINUX:
        return ['Not a Linux host: server risks not evaluated']
    r = []
    h, n, c, s, sd, cac = d['host'], d['network'], d['containers'], d['storage'], d['systemd'], d['config_as_code']
    sec = h.get('security', {})
    if sec.get('permitrootlogin') == 'yes':
        r.append('SSH PermitRootLogin yes')
    if sec.get('passwordauthentication') == 'yes':
        r.append('SSH PasswordAuthentication yes')
    allp = [p for p in n.get('listening', []) if p['scope'] == 'all']
    if allp:
        r.append('%d listening sockets bound to all interfaces (review exposure in network.md)' % len(allp))
    ufw = n.get('firewall', {}).get('ufw', {})
    pub_all = [x for x in c.get('containers', []) for p in x['ports'] if p.startswith('all:')]
    if ufw.get('status') == 'active' and pub_all:
        r.append('Docker publishes ports on all interfaces while ufw is active: Docker bypasses ufw rules')
    if not n.get('firewall'):
        r.append('No host firewall detected (or not readable without root)')
    flags = {}
    for x in c.get('containers', []):
        for f in x['flags']:
            flags.setdefault(f, []).append(x['name'])
    for f, label in (('latest-tag', 'containers on :latest/untagged images'), ('docker.sock', 'containers mounting the container socket (root-equivalent)'),
                     ('privileged', 'privileged containers'), ('no-restart', 'containers without restart policy')):
        if flags.get(f):
            r.append('%d %s: %s' % (len(flags[f]), label, ', '.join(map(str, flags[f][:8]))))
    if not (s.get('backup_tools') or d['roles'].get('backup') or d['virtualization'].get('backup_jobs')):
        r.append('No backup tool, backup container or backup job detected')
    if sd.get('failed'):
        r.append('Failed systemd units: ' + ', '.join(sd['failed'][:10]))
    if h.get('reboot_required'):
        r.append('Reboot required (pending kernel/library update)')
    for fs in s.get('filesystems', []):
        if fs['used_pct'] >= 85 and not fs.get('ro'):
            r.append('Filesystem %s at %d%%' % (fs['mount'], fs['used_pct']))
    for p in s.get('zpools', []):
        if p['health'] != 'ONLINE':
            r.append('ZFS pool %s health %s' % (p['name'], p['health']))
    if n.get('vpn', {}).get('tailscale', {}).get('funnel_or_serve'):
        r.append('Tailscale serve/funnel configured (possible internet exposure)')
    if d['roles'].get('tunnel_wan') or n.get('vpn', {}).get('cloudflared_binary'):
        r.append('Tunnel software present (cloudflared/frp/etc.): services may be internet-exposed')
    if cac.get('stacks_outside_root'):
        r.append('%d compose stacks live outside the config source of truth: %s' % (
            len(cac['stacks_outside_root']), ', '.join(cac['stacks_outside_root'][:6])))
    if cac.get('env_files_loose_perms'):
        r.append('%d .env files readable by group/others' % len(cac['env_files_loose_perms']))
    if (h.get('security', {}).get('groups', {}).get('docker')):
        r.append('docker group members are root-equivalent: ' + ', '.join(h['security']['groups']['docker']))
    return r


def scan():
    data = {'scanned_at': datetime.now(timezone.utc).astimezone().isoformat(), 'ops_root': OPS_ROOT}
    data['host'] = safe(scan_host, 'host')
    if LINUX:
        data['storage'] = safe(scan_storage, 'storage')
        data['network'] = safe(scan_network, 'network')
        data['virtualization'] = safe(scan_virtualization, 'virtualization')
        data['k8s'] = safe(scan_k8s, 'kubernetes')
        data['systemd'] = safe(scan_systemd, 'systemd')
    else:
        SKIPS.append(('platform', 'not Linux (%s): run this scanner on the server' % platform.system()))
        for key in ('storage', 'network', 'virtualization', 'k8s', 'systemd'):
            data[key] = {}
    data['containers'] = safe(scan_containers, 'containers')
    for key, default in (('storage', {}), ('network', {}), ('virtualization', {}), ('k8s', {}), ('systemd', {}), ('containers', {})):
        data[key] = data.get(key) or default
    data['config_as_code'] = safe(lambda: scan_config_as_code(data['containers']), 'config-as-code')
    data['roles'] = safe(lambda: detect_roles(data), 'roles')
    data['capabilities'] = safe(lambda: capabilities(data), 'capabilities')
    data['risks'] = safe(lambda: risks(data), 'risks') or []
    seen = set()
    data['scan_gaps'] = [{'check': a, 'reason': b} for a, b in SKIPS if not ((a, b) in seen or seen.add((a, b)))]
    return redact_obj(data)


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
HEADER = '<!-- AUTO-GENERATED by .agents/scripts/sync-inventory.py. Do not edit by hand: re-run the script. -->\n'


def md_table(headers, rows, limit=200):
    if not rows:
        return '- none detected\n'
    out = '| ' + ' | '.join(headers) + ' |\n| ' + ' | '.join([':---'] * len(headers)) + ' |\n'
    for r in rows[:limit]:
        out += '| ' + ' | '.join(str(x).replace('|', '\\|').replace('\n', ' ') if x not in (None, '') else '-' for x in r) + ' |\n'
    if len(rows) > limit:
        out += '\n_+%d more rows truncated_\n' % (len(rows) - limit)
    return out


def front(id_, tag, title, d):
    return (HEADER + '---\nid: %s\ntag: [TAG:%s]\ntitle: %s\nupdated: %s\n---\n\n# %s `[TAG:%s]`\n\n'
            % (id_, tag, title, d['scanned_at'], title, tag))


def render_hosts(d):
    h, cac, sec = d['host'], d['config_as_code'], d['host'].get('security', {})
    git = h.get('git') or {}
    o = front('catalog.hosts', 'CAT-HOSTS', 'Host Catalog', d)
    o += 'Scanner: user `%s`, root: %s, sudo -n: %s\n\n## 1. Host Profile\n\n' % (
        h.get('user'), 'yes' if h.get('scanned_as_root') else 'no', 'yes' if h.get('sudo_nopasswd') else 'no')
    o += md_table(['Field', 'Value'], [
        ['Hostname', h.get('hostname')], ['OS', h.get('os')], ['Platform', ', '.join(h.get('platforms') or []) or 'generic'],
        ['Kernel / Arch', '%s / %s' % (h.get('kernel'), h.get('arch'))], ['Runs as guest', h.get('virtualization') or 'none'],
        ['CPU', '%s x %s' % (h.get('cpu_count'), h.get('cpu_model'))],
        ['Memory', '%s total, %s available' % (human(h.get('mem_total')), human(h.get('mem_available')))],
        ['Uptime (days)', h.get('uptime_days')], ['Timezone', h.get('timezone')], ['Init', h.get('init')],
        ['Package managers', ', '.join(h.get('package_managers') or [])], ['Reboot required', 'yes' if h.get('reboot_required') else 'no'],
        ['Git source of truth', ('%s @ %s (%s uncommitted)' % (git.get('root'), git.get('branch'), git.get('dirty_files'))) if git else 'none']])
    o += '\n## 2. Security Posture (observed, read-only)\n\n'
    o += md_table(['SSH port', 'PermitRootLogin', 'PasswordAuthentication', 'PubkeyAuthentication', 'Source'],
                  [[sec.get('port', '22?'), sec.get('permitrootlogin'), sec.get('passwordauthentication'),
                    sec.get('pubkeyauthentication'), sec.get('source', 'not readable')]])
    for g, members in (sec.get('groups') or {}).items():
        o += '- group `%s`: %s\n' % (g, ', '.join(members) or '(no extra members)')
    o += '- fail2ban: %s · crowdsec: %s · auto updates: %s\n' % (
        'yes' if sec.get('fail2ban') else 'no', 'yes' if sec.get('crowdsec') else 'no', sec.get('auto_updates') or 'none detected')
    o += '\n## 3. Detected Roles\n\n' + md_table(['Role', 'Components'], [[k, ', '.join(v)] for k, v in sorted(d['roles'].items())])
    o += '\n## 4. Config-as-Code\n\n'
    o += '- Compose files under ops root: %d%s\n' % (len(cac.get('compose_files', [])),
                                                     (' (' + ', '.join(cac['compose_files'][:25]) + ')') if cac.get('compose_files') else '')
    o += '- Stacks outside ops root (not version-controlled here): %s\n' % (', '.join(cac.get('stacks_outside_root') or []) or 'none')
    o += '- Ansible: %s · Terraform/OpenTofu: %s · K8s manifests: %s · NixOS: %s · etckeeper: %s\n' % tuple(
        'yes' if cac.get(k) else 'no' for k in ('ansible', 'terraform', 'k8s_manifests', 'nix', 'etckeeper'))
    o += '- .env files: %s (%d readable by group/others; contents never read)\n' % (cac.get('env_files', 0), len(cac.get('env_files_loose_perms') or []))
    o += '\n## 5. Capabilities\n\n`' + ' '.join('%s=%d' % (k, 1 if v else 0) for k, v in sorted(d['capabilities'].items())) + '`\n'
    o += '\n## 6. Risks Noticed (observations, not fixed)\n\n' + (''.join('- %s\n' % x for x in d['risks']) or '- none\n')
    o += '\n## 7. Scan Gaps\n\n' + (''.join('- `%s`: %s\n' % (g['check'], g['reason']) for g in d['scan_gaps']) or '- none\n')
    return o


def render_services(d):
    c, v, k, sd = d['containers'], d['virtualization'], d['k8s'], d['systemd']
    o = front('catalog.services', 'CAT-SERVICES', 'Service Catalog', d)
    eng = c.get('engine') or {}
    o += '## 1. Container Engine\n\n- %s\n' % (('%s %s, storage `%s`, root `%s`%s, %s volumes' % (
        eng.get('cli'), eng.get('version'), eng.get('storage_driver'), eng.get('root_dir'),
        ', rootless' if eng.get('rootless') else '', c.get('volume_count'))) if eng.get('version') else
        (eng.get('note') or 'none detected'))
    if c.get('networks'):
        o += '- Custom networks: ' + ', '.join('%s (%s)' % (x['name'], x['driver']) for x in c['networks']) + '\n'
    if c.get('quadlets'):
        o += '- Podman quadlets: ' + ', '.join(c['quadlets']) + '\n'
    o += '\n## 2. Compose Stacks\n\n' + md_table(['Stack', 'Working dir', 'Running/Total'],
                                                [[s, x['working_dir'], '%d/%d' % (x['running'], x['total'])] for s, x in sorted(c.get('stacks', {}).items())])
    o += '\n## 3. Containers\n\n' + md_table(['Name', 'Image', 'State', 'Restart', 'Published', 'Stack', 'Flags'],
                                            [[x['name'], x['image'], x['state'], x['restart'], ', '.join(x['ports']), x['stack'], ', '.join(x['flags'])]
                                             for x in sorted(c.get('containers', []), key=lambda y: (y['stack'], str(y['name'])))])
    o += '\n## 4. VMs & System Containers\n\n' + md_table(['ID', 'Name', 'Type', 'Status', 'Node', 'Mem', 'Tags'],
                                                          [[g.get('id'), g.get('name'), g.get('type'), g.get('status'), g.get('node'),
                                                            human(g['mem']) if g.get('mem') else '', g.get('tags')] for g in v.get('guests', [])])
    if v.get('storage'):
        o += '\nHypervisor storage: ' + ', '.join('%s (%s, %s)' % (x['name'], x['kind'], x['status']) for x in v['storage']) + '\n'
    o += '\n## 5. Kubernetes\n\n'
    if k.get('cli'):
        o += '- CLI: `%s` · GitOps: %s\n' % (k['cli'], ', '.join(k['gitops']) or 'none')
        o += '- Nodes: ' + ', '.join('%s (%s, %s)' % (x['name'], x['status'], x['version']) for x in k['nodes']) + '\n\n'
        o += md_table(['Namespace', 'Workload', 'Ready'], [[w['ns'], w['name'], w['ready']] for w in k['workloads']], limit=120)
        if k.get('helm'):
            o += '\nHelm: ' + ', '.join('%s/%s (%s)' % (r['ns'], r['name'], r['chart']) for r in k['helm']) + '\n'
    else:
        o += '- none detected\n'
    o += '\n## 6. systemd & Schedules\n\n'
    o += '- Notable running services: %s\n' % (', '.join(sd.get('running', [])) or 'none')
    o += '- Base system services hidden: %s\n' % sd.get('base_count', 0)
    o += '- Failed units: %s\n' % (', '.join(sd.get('failed', [])) or 'none')
    o += '- Timers (non-base): %s\n' % (', '.join(sd.get('timers', [])) or 'none')
    o += '- /etc/cron.d: %s · user crontab entries: %s\n' % (', '.join(sd.get('cron_d', [])) or 'none', sd.get('user_crontab_entries'))
    return o


def render_network(d):
    n, c, k = d['network'], d['containers'], d['k8s']
    o = front('catalog.network', 'CAT-NETWORK', 'Network Catalog', d)
    o += '## 1. Interfaces\n\n' + md_table(['Interface', 'Kind', 'State', 'Addresses'],
                                          [[i['name'], i['kind'], i['state'], ', '.join(i['addresses'])] for i in n.get('interfaces', [])])
    o += '\n_%d container/VM veth/tap interfaces hidden_\n' % n.get('hidden_interfaces', 0)
    dr = n.get('default_route') or {}
    o += '\n## 2. Routing & DNS\n\n- Default route: via `%s` dev `%s`\n- Primary LAN: `%s` (host IP `%s`)\n' % (
        dr.get('gateway'), dr.get('dev'), n.get('lan_cidr'), n.get('primary_ip'))
    o += '- Resolvers: %s%s · search: %s\n' % (', '.join(n.get('dns', [])) or 'none',
                                              (' (upstream: ' + ', '.join(n['dns_upstream']) + ')') if n.get('dns_upstream') else '',
                                              ', '.join(n.get('search', [])) or 'none')
    o += '\n## 3. Listening Ports\n\n'
    if n.get('listening_partial'):
        o += '_Process names unavailable without root._\n\n'
    o += '`all` = reachable on every interface (LAN, VPN, and WAN if forwarded). `local` = loopback only.\n\n'
    o += md_table(['Proto', 'Port', 'Bind', 'Process'], [[p['proto'], p['port'], p['scope'], p['process']] for p in n.get('listening', [])], limit=150)
    pubs = [[x['name'], ', '.join(x['ports'])] for x in c.get('containers', []) if x['ports']]
    if pubs:
        o += '\nContainer published ports:\n\n' + md_table(['Container', 'Published'], pubs)
    if k.get('exposed_svcs'):
        o += '\nK8s exposed services:\n\n' + md_table(['NS', 'Service', 'Type', 'Ports'], [[s['ns'], s['name'], s['type'], s['ports']] for s in k['exposed_svcs']])
    fw = n.get('firewall', {})
    o += '\n## 4. Firewall\n\n'
    if not fw:
        o += '- none detected (or not readable without root)\n'
    if 'ufw' in fw:
        o += '- ufw: %s, default: %s\n' % (fw['ufw']['status'], fw['ufw']['default'])
        o += ''.join('  - %s\n' % r for r in fw['ufw']['rules'])
    if 'firewalld' in fw:
        o += '- firewalld: %s, zones: %s\n' % (fw['firewalld']['state'], ', '.join(fw['firewalld']['active_zones']))
    if 'nftables' in fw:
        o += '- nftables: tables %s, hook policies %s, ~%d rules\n' % (', '.join(fw['nftables']['tables']) or 'none',
                                                                     ', '.join(fw['nftables']['policies']) or 'none', fw['nftables']['rule_count'])
    if 'iptables' in fw:
        o += '- iptables: policies %s, %d rules%s\n' % (', '.join(fw['iptables']['policies']), fw['iptables']['rule_count'],
                                                       ', Docker-managed chains present' if fw['iptables']['docker_chains'] else '')
    if 'pve-firewall' in fw:
        o += '- Proxmox firewall: %s\n' % fw['pve-firewall']
    vpn = n.get('vpn', {})
    o += '\n## 5. VPN, Tunnels & Remote Access\n\n'
    if not vpn and not d['roles'].get('tunnel_wan'):
        o += '- none detected\n'
    if vpn.get('wireguard_interfaces'):
        o += '- WireGuard interfaces: %s\n' % ', '.join(vpn['wireguard_interfaces'])
    if vpn.get('tailscale'):
        t = vpn['tailscale']
        o += '- Tailscale: %s, node `%s`, IPs %s, %s peers\n' % (t.get('state'), t.get('hostname'), ', '.join(t.get('ips') or []), t.get('peers'))
        if t.get('funnel_or_serve'):
            o += '  - serve/funnel: %s\n' % '; '.join(t['funnel_or_serve'])
    for key in ('zerotier_networks', 'netbird'):
        if key in vpn:
            o += '- %s: %s\n' % (key, vpn[key])
    if d['roles'].get('tunnel_wan'):
        o += '- Tunnel components (internet exposure path): %s\n' % ', '.join(d['roles']['tunnel_wan'])
    o += '\n## 6. Reverse Proxy Routes\n\n'
    routes = [[r['proxy'], r['route'], os.path.basename(r['source'])] for r in n.get('proxy_routes', [])]
    routes += [['traefik(label)', rule, x['name']] for x in c.get('containers', []) for rule in x.get('routes', [])]
    routes += [['k8s-ingress', i['hosts'], '%s/%s' % (i['ns'], i['name'])] for i in k.get('ingress', [])]
    if any('nginx-proxy-manager' in x for x in d['roles'].get('reverse_proxy', [])):
        routes.append(['nginx-proxy-manager', '(managed in NPM web UI, not scanned)', '-'])
    o += md_table(['Proxy', 'Route / Host', 'Source'], routes)
    o += '\n## 7. TLS Certificates\n\n' + md_table(['Name', 'Domains', 'Expiry'], [[x['name'], x['domains'], x['expiry']] for x in n.get('certs', [])])
    return o


def render_storage(d):
    s, v, c = d['storage'], d['virtualization'], d['containers']
    o = front('catalog.storage', 'CAT-STORAGE', 'Storage Catalog', d)
    o += '## 1. Disks\n\n' + md_table(['Device', 'Size', 'Model', 'Rotational', 'Partitions'],
                                     [[x['name'], human(x['size']), x['model'], 'HDD' if x['rota'] in (True, '1', 1) else 'SSD/NVMe', x['parts']] for x in s.get('disks', [])])
    o += '\n## 2. Filesystems\n\n' + md_table(['Mount', 'Type', 'Size', 'Used%', 'Source'],
                                             [[x['mount'], x['type'], human(x['size']), '%d%%' % x['used_pct'], x['source']] for x in s.get('filesystems', [])])
    o += '\n## 3. ZFS / RAID / LVM / Btrfs\n\n'
    if s.get('zpools'):
        o += md_table(['Pool', 'Size', 'Alloc', 'Free', 'Health', 'Cap%'],
                      [[p['name'], human(p['size']), human(p['alloc']), human(p['free']), p['health'], p['cap']] for p in s['zpools']])
        o += '\n- Status: %s · snapshots: %s\n' % (s.get('zpool_status'), s.get('zfs_snapshot_count'))
        o += '- Top-level datasets: ' + ', '.join('%s → %s' % (x['name'], x['mount']) for x in s.get('zfs_datasets', [])[:40]) + '\n'
    for key, label in (('raid', 'mdadm'), ('btrfs_mounts', 'btrfs mounts')):
        if s.get(key):
            o += '- %s: %s\n' % (label, '; '.join(s[key]))
    if s.get('lvm'):
        o += '- LVM: ' + ', '.join('%s/%s %s' % (x['vg'], x['lv'], human(x['size'])) for x in s['lvm']) + '\n'
    if not any(s.get(k) for k in ('zpools', 'raid', 'btrfs_mounts', 'lvm')):
        o += '- none detected\n'
    o += '\n## 4. Network Mounts & Shares\n\n'
    o += '- Mounted: %s\n' % (', '.join('%s (%s from %s)' % (m['mount'], m['type'], m['source']) for m in s.get('net_mounts', [])) or 'none')
    o += '- NFS exports: %s\n' % (', '.join(s.get('exports', [])) or 'none')
    o += '- SMB shares: %s\n' % (', '.join('%s → %s' % (x['name'], x['path']) for x in s.get('smb_shares', [])) or 'none')
    o += '\n## 5. Backup Tooling & Schedules\n\n'
    o += '- Tools on host: %s\n' % (', '.join(s.get('backup_tools', [])) or 'none')
    o += '- Backup-role containers/services: %s\n' % (', '.join(d['roles'].get('backup', [])) or 'none')
    bt = [t for t in d['systemd'].get('timers', []) if re.search(r'backup|restic|borg|kopia|sanoid|snap|vzdump|rsync|rclone', t)]
    o += '- Backup-like timers: %s\n' % (', '.join(bt) or 'none')
    if v.get('backup_jobs'):
        o += '- Proxmox backup jobs:\n' + ''.join('  - %s: %s → %s (%s, enabled=%s)\n' % (j['id'], j['schedule'], j['storage'], j['targets'], j['enabled']) for j in v['backup_jobs'])
    if not (s.get('backup_tools') or d['roles'].get('backup') or bt or v.get('backup_jobs')):
        o += '- **WARNING: no backup mechanism detected.** Restore coverage unknown.\n'
    binds = {}
    for x in c.get('containers', []):
        for b in x.get('binds', []):
            parts = [p for p in b.split('/') if p]
            top = '/' + '/'.join(parts[:3]) if parts else b
            if 'docker.sock' in b or b.startswith(('/etc', '/proc', '/sys', '/dev', '/run', '/var/run')):
                continue
            binds.setdefault(top, set()).add(str(x['name']))
    o += '\n## 6. Container Data Paths (bind mount roots)\n\n' + md_table(['Path root', 'Containers'],
                                                                         [[p, ', '.join(sorted(n))] for p, n in sorted(binds.items())], limit=60)
    return o


# --------------------------------------------------------------------------
# Compare (baseline vs post-change)
# --------------------------------------------------------------------------
def compare(a, b):
    lines = ['## Baseline Comparison', '', 'Baseline: `%s` → Post: `%s`' % (a.get('scanned_at'), b.get('scanned_at')), '']

    def section(title, items):
        lines.append('### ' + title)
        lines.extend(['- ' + i for i in items] if items else ['- no change'])
        lines.append('')

    ca = {x['name']: x for x in a.get('containers', {}).get('containers', [])}
    cb = {x['name']: x for x in b.get('containers', {}).get('containers', [])}
    items = ['ADDED %s (%s, %s)' % (n, cb[n]['image'], cb[n]['state']) for n in sorted(set(cb) - set(ca), key=str)]
    items += ['REMOVED %s' % n for n in sorted(set(ca) - set(cb), key=str)]
    for n in sorted(set(ca) & set(cb), key=str):
        for f in ('state', 'image', 'ports', 'restart'):
            if ca[n].get(f) != cb[n].get(f):
                items.append('%s %s: %s → %s' % (n, f, ca[n].get(f), cb[n].get(f)))
    section('Containers', items)

    pa = {(p['proto'], p['port'], p['scope']): p['process'] for p in a.get('network', {}).get('listening', [])}
    pb = {(p['proto'], p['port'], p['scope']): p['process'] for p in b.get('network', {}).get('listening', [])}
    items = ['OPENED %s/%s on %s (%s)' % (k[0], k[1], k[2], pb[k]) for k in sorted(set(pb) - set(pa), key=str)]
    items += ['CLOSED %s/%s on %s (%s)' % (k[0], k[1], k[2], pa[k]) for k in sorted(set(pa) - set(pb), key=str)]
    section('Listening Ports', items)

    sa, sb = a.get('systemd', {}), b.get('systemd', {})
    items = ['NEW FAILURE %s' % u for u in sorted(set(sb.get('failed', [])) - set(sa.get('failed', [])))]
    items += ['recovered %s' % u for u in sorted(set(sa.get('failed', [])) - set(sb.get('failed', [])))]
    items += ['started %s' % u for u in sorted(set(sb.get('running', [])) - set(sa.get('running', [])))]
    items += ['STOPPED %s' % u for u in sorted(set(sa.get('running', [])) - set(sb.get('running', [])))]
    section('systemd', items)

    fa, fb = a.get('network', {}).get('firewall', {}), b.get('network', {}).get('firewall', {})
    items = []
    for key in sorted(set(fa) | set(fb)):
        if fa.get(key) != fb.get(key):
            items.append('%s: %s → %s' % (key, json.dumps(fa.get(key))[:200], json.dumps(fb.get(key))[:200]))
    section('Firewall', items)

    ia = {i['name']: i['addresses'] for i in a.get('network', {}).get('interfaces', [])}
    ib = {i['name']: i['addresses'] for i in b.get('network', {}).get('interfaces', [])}
    items = ['%s: %s → %s' % (n, ia.get(n), ib.get(n)) for n in sorted(set(ia) | set(ib)) if ia.get(n) != ib.get(n)]
    if a.get('network', {}).get('default_route') != b.get('network', {}).get('default_route'):
        items.append('DEFAULT ROUTE %s → %s' % (a['network'].get('default_route'), b['network'].get('default_route')))
    section('Interfaces & Routing', items)

    ga = {str(g.get('id')): g for g in a.get('virtualization', {}).get('guests', [])}
    gb = {str(g.get('id')): g for g in b.get('virtualization', {}).get('guests', [])}
    items = ['%s (%s): %s → %s' % (i, (gb.get(i) or ga.get(i)).get('name'), (ga.get(i) or {}).get('status', 'absent'), (gb.get(i) or {}).get('status', 'absent'))
             for i in sorted(set(ga) | set(gb)) if (ga.get(i) or {}).get('status') != (gb.get(i) or {}).get('status')]
    section('VMs & LXC', items)

    wa = {(w['ns'], w['name']): w['ready'] for w in a.get('k8s', {}).get('workloads', [])}
    wb = {(w['ns'], w['name']): w['ready'] for w in b.get('k8s', {}).get('workloads', [])}
    items = ['%s/%s ready %s → %s' % (k[0], k[1], wa.get(k, 'absent'), wb.get(k, 'absent')) for k in sorted(set(wa) | set(wb)) if wa.get(k) != wb.get(k)]
    section('Kubernetes Workloads', items)

    fsa = {f['mount']: f for f in a.get('storage', {}).get('filesystems', [])}
    fsb = {f['mount']: f for f in b.get('storage', {}).get('filesystems', [])}
    items = ['MOUNT ADDED %s' % m for m in sorted(set(fsb) - set(fsa))] + ['MOUNT GONE %s' % m for m in sorted(set(fsa) - set(fsb))]
    items += ['%s used %d%% → %d%%' % (m, fsa[m]['used_pct'], fsb[m]['used_pct']) for m in sorted(set(fsa) & set(fsb))
              if abs(fsa[m]['used_pct'] - fsb[m]['used_pct']) >= 5]
    za = {p['name']: p['health'] for p in a.get('storage', {}).get('zpools', [])}
    zb = {p['name']: p['health'] for p in b.get('storage', {}).get('zpools', [])}
    items += ['ZPOOL %s health %s → %s' % (n, za.get(n), zb.get(n)) for n in sorted(set(za) | set(zb)) if za.get(n) != zb.get(n)]
    section('Storage', items)
    return '\n'.join(lines)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def write(path, text):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    if is_root() and os.environ.get('SUDO_UID'):
        try:
            uid, gid = int(os.environ['SUDO_UID']), int(os.environ.get('SUDO_GID', os.environ['SUDO_UID']))
            os.chown(path, uid, gid)
            os.chown(d, uid, gid)
        except (OSError, ValueError):
            pass


def main():
    ap = argparse.ArgumentParser(description='Read-only homelab inventory scanner')
    ap.add_argument('--snapshot', metavar='PATH', help='write JSON snapshot only')
    ap.add_argument('--compare', nargs=2, metavar=('BASELINE', 'POST'), help='diff two snapshots (markdown to stdout)')
    ap.add_argument('--print-capabilities', action='store_true', help='print FLAG=0/1 lines')
    args = ap.parse_args()

    if args.compare:
        snaps = []
        for p in args.compare:
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    snaps.append(json.load(f))
            except (OSError, ValueError) as e:
                sys.stderr.write('ERROR: cannot read snapshot %s: %s\n' % (p, e))
                return 1
        print(compare(snaps[0], snaps[1]))
        return 0

    data = scan()
    if args.print_capabilities:
        for k, v in sorted(data['capabilities'].items()):
            print('%s=%d' % (k, 1 if v else 0))
        return 0
    if args.snapshot:
        write(os.path.abspath(args.snapshot), json.dumps(data, indent=1, default=str))
        print('Snapshot written: %s' % os.path.abspath(args.snapshot))
        return 0

    write(os.path.join(CATALOG_DIR, 'inventory.json'), json.dumps(data, indent=1, default=str))
    for name, fn in (('hosts.md', render_hosts), ('services.md', render_services), ('network.md', render_network), ('storage.md', render_storage)):
        write(os.path.join(CATALOG_DIR, name), redact(fn(data)))
    print('Catalogs written to %s' % CATALOG_DIR)
    print('Containers: %d · Stacks: %d · Guests: %d · Listening sockets: %d (%d on all interfaces)' % (
        len(data['containers'].get('containers', [])), len(data['containers'].get('stacks', {})),
        len(data['virtualization'].get('guests', [])), len(data['network'].get('listening', [])),
        len([p for p in data['network'].get('listening', []) if p['scope'] == 'all'])))
    print('Risks noticed: %d · Scan gaps: %d' % (len(data['risks']), len(data['scan_gaps'])))
    if any(g['reason'] == 'needs root' for g in data['scan_gaps']):
        print('Tip: for a complete scan run once: sudo python3 .agents/scripts/sync-inventory.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
