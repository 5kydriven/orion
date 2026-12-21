#!/usr/bin/env python3
"""
Deterministic Artifact Validator + Secret Scanner (Agent OS)

1. Checks a handoff artifact has every required section, each section is
   filled (not blank / TODO / TBD), and verdict artifacts carry exactly one
   `VERDICT: PASS` or `VERDICT: FAIL` line.
2. Always scans the artifact for secrets (keys, tokens, passwords, hashes).
3. --scan-secrets PATH... scans whole files/directories (memory, diffs, logs).

Usage:
  validate-artifact.py .agent-work/chg/add-uptime-kuma/RUNBOOK.md          # type inferred from file name
  validate-artifact.py --file=<path> --type=<type>
  validate-artifact.py --print-verdict .agent-work/chg/x/CHANGE_REVIEW.md  # prints PASS or FAIL
  validate-artifact.py --scan-secrets .agents .agent-work/chg/x

Exit: 0 = valid, 1 = invalid / secret found, 2 = usage error.
"""

import argparse
import os
import re
import sys

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass

VERDICT_RE = re.compile(r'^VERDICT:\s*(PASS|FAIL)\s*$', re.M)
TASK_ID_RE = re.compile(r'TASK_ID:\s*`?(chg|inc|audit)/[a-z0-9][a-z0-9-]{1,59}`?')

# type: (file name, required sections, needs verdict, extra (regex, description) checks)
SCHEMAS = {
    'change_request': ('CHANGE_REQUEST.md',
                       ['Change', 'Goal', 'Scope', 'Impact & Downtime', 'Constraints', 'Success Criteria'], False,
                       [(TASK_ID_RE, 'TASK_ID: chg|inc|audit/<slug>'),
                        (re.compile(r'Complexity:\s*`?(READ_ONLY|SMALL|MEDIUM|LARGE)'), 'Complexity: READ_ONLY|SMALL|MEDIUM|LARGE')]),
    'change_plan': ('CHANGE_PLAN.md',
                    ['Summary', 'Current State', 'Target State', 'Blast Radius', 'Backup & Snapshot',
                     'Rollback Strategy', 'Risk Matrix', 'Verification Criteria'], False,
                    [(TASK_ID_RE, 'TASK_ID: chg/<slug>')]),
    'runbook': ('RUNBOOK.md',
                ['Pre-Flight Checks', 'Backup', 'Dry-Run Results', 'Apply Steps', 'Rollback Steps', 'Verification'], False,
                [(re.compile(r'```'), 'at least one fenced command block')]),
    'change_review': ('CHANGE_REVIEW.md',
                      ['Findings', 'Blast Radius Check', 'Rollback Check', 'Security & Exposure'], True, []),
    'execution_log': ('EXECUTION_LOG.md', ['Steps Executed', 'Deviations'], True, []),
    'verification': ('VERIFICATION_REPORT.md',
                     ['Checks', 'Baseline Comparison', 'Regression Check', 'Manual Verification Guide'], True, []),
    'change_record': ('CHANGE_RECORD.md', ['User Approval', 'Changes Applied', 'Memory Updated', 'Commit'], False, []),
    'incident_triage': ('INCIDENT_TRIAGE.md', ['Symptoms', 'Evidence', 'Root Cause', 'Proposed Fix', 'Rollback'], False,
                        [(TASK_ID_RE, 'TASK_ID: inc/<slug>')]),
    'postmortem': ('POSTMORTEM.md', ['Timeline', 'Root Cause', 'Resolution', 'Prevention'], False, []),
    'findings': ('FINDINGS.md', ['Scope', 'Findings', 'Recommendations'], False, []),
}
BY_FILE = {v[0]: k for k, v in SCHEMAS.items()}

SECRET_RULES = [
    (re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----'), 'private key block'),
    (re.compile(r'(?i)\b([A-Z0-9_]*?(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|auth[_-]?key|client[_-]?secret)(?:_[A-Z0-9]+)*)\b'
                r'["\']?\s*[:=]\s*["\']?(?!\s|<|\*{3}|\[REDACTED|REDACTED|\$\{|\$\(|%\()[^\s"\'<>]{6,}'), 'credential assignment'),
    (re.compile(r'\bghp_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b'), 'GitHub token'),
    (re.compile(r'\bAKIA[0-9A-Z]{16}\b'), 'AWS access key'),
    (re.compile(r'\bxox[abprs]-[A-Za-z0-9-]{10,}\b'), 'Slack token'),
    (re.compile(r'\btskey-[a-z]+-[A-Za-z0-9-]{10,}\b'), 'Tailscale auth key'),
    (re.compile(r'\bsk-[A-Za-z0-9_-]{20,}\b'), 'API secret key'),
    (re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b'), 'JWT'),
    (re.compile(r'\$(?:2[aby]|apr1|6|5)\$[^\s:"\']{20,}'), 'password hash'),
]
SCAN_EXT = ('.md', '.diff', '.patch', '.json', '.txt', '.log', '.yml', '.yaml', '.conf', '.cfg', '.toml', '.ini')
EMPTY_RE = re.compile(r'^\s*(-\s*)?(TODO|TBD|N/?A\?|\.\.\.|<[^>]*>)?\s*$', re.I)


def read(path):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except OSError:
        return None


def secret_hits(text):
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for rx, label in SECRET_RULES:
            if rx.search(line):
                hits.append((i, label))
    return hits


def sections(text):
    """Map lowercase level-2 heading text (numbering stripped) -> body text (### sub-headings stay in the body)."""
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r'^##\s+(?:\d+[.)]\s+)?(.+?)\s*:?\s*$', line)
        if m:
            if cur is not None:
                out.setdefault(cur, '\n'.join(buf))
            cur, buf = m.group(1).strip().lower(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out.setdefault(cur, '\n'.join(buf))
    return out


def find_section(secs, name):
    name = name.lower()
    for k, v in secs.items():
        if k == name or k.startswith(name):
            return v
    return None


def filled(body):
    in_code = False
    for line in body.splitlines():
        if line.strip().startswith('```'):
            in_code = not in_code
            continue
        if in_code and line.strip():
            return True
        if not in_code and not EMPTY_RE.match(line) and not line.strip().startswith('<!--'):
            return True
    return False


def validate(path, type_):
    errors = []
    text = read(path)
    if text is None:
        return ['file not found: %s' % path]
    if not text.strip():
        return ['file is empty']
    fname, required, needs_verdict, extra = SCHEMAS[type_]
    secs = sections(text)
    for name in required:
        body = find_section(secs, name)
        if body is None:
            errors.append("missing section '## %s'" % name)
        elif not filled(body):
            errors.append("section '## %s' is empty or placeholder-only" % name)
    for rx, desc in extra:
        if not rx.search(text):
            errors.append('missing required pattern: %s' % desc)
    if needs_verdict:
        verdicts = VERDICT_RE.findall(text)
        if len(verdicts) != 1:
            errors.append('need exactly one line `VERDICT: PASS` or `VERDICT: FAIL` (found %d)' % len(verdicts))
    for line_no, label in secret_hits(text):
        errors.append('possible secret (%s) at line %d: redact it' % (label, line_no))
    return errors


def scan_paths(paths):
    found = 0
    for root in paths:
        files = []
        if os.path.isfile(root):
            files = [root]
        elif os.path.isdir(root):
            for dp, dn, fn in os.walk(root):
                dn[:] = [d for d in dn if d not in ('.git', 'node_modules', 'backups', 'master-templates')]
                files += [os.path.join(dp, f) for f in fn if f.endswith(SCAN_EXT)]
        else:
            sys.stderr.write('WARN: path not found: %s\n' % root)
        for f in files:
            for line_no, label in secret_hits(read(f) or ''):
                found += 1
                print('SECRET? %s:%d (%s)' % (f, line_no, label))
    if found:
        print('FAIL: %d possible secret(s). Redact before continuing.' % found)
        return 1
    print('OK: no secrets found in %s' % ', '.join(paths))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path', nargs='?')
    ap.add_argument('--file')
    ap.add_argument('--type', choices=sorted(SCHEMAS))
    ap.add_argument('--print-verdict', action='store_true')
    ap.add_argument('--scan-secrets', nargs='+', metavar='PATH')
    a = ap.parse_args()

    if a.scan_secrets:
        return scan_paths(a.scan_secrets)
    path = a.file or a.path
    if not path:
        ap.print_usage(sys.stderr)
        return 2
    type_ = a.type or BY_FILE.get(os.path.basename(path))
    if not type_:
        sys.stderr.write('ERROR: cannot infer type from %s. Pass --type=<%s>\n' % (os.path.basename(path), '|'.join(sorted(SCHEMAS))))
        return 2
    if a.print_verdict:
        v = VERDICT_RE.findall(read(path) or '')
        if len(v) != 1:
            sys.stderr.write('ERROR: expected exactly one VERDICT line, found %d\n' % len(v))
            return 1
        print(v[0])
        return 0
    errors = validate(path, type_)
    if errors:
        sys.stderr.write('FAIL [%s] %s\n' % (type_, path))
        for e in errors:
            sys.stderr.write('  - %s\n' % e)
        return 1
    print('OK [%s] %s' % (type_, path))
    return 0


if __name__ == '__main__':
    sys.exit(main())
