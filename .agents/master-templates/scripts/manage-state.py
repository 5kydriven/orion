#!/usr/bin/env python3
"""
Deterministic Ops State Graph Engine (Agent OS)

Tracks task state in .agent-work/<type>/<slug>/STATE.json with zero LLM tokens.
Enforces the graph: illegal transitions are refused, live-change nodes require
their human gate to be APPROVED, loops reset downstream approvals, and failure
loops escalate to the user on the 3rd failure.

Task IDs: chg/<slug> (change), inc/<slug> (incident). slug = [a-z0-9-], 2-60 chars.

Usage:
  manage-state.py --action=init        --task=chg/add-uptime-kuma --complexity=MEDIUM
  manage-state.py --action=transition  --task=chg/add-uptime-kuma --to=node_1_plan
  manage-state.py --action=approve     --task=chg/add-uptime-kuma --gate=gate_2_apply --note="user: apply it"
  manage-state.py --action=reject      --task=chg/add-uptime-kuma --gate=gate_1_plan  --note="use port 3002"
  manage-state.py --action=set-verdict --task=chg/add-uptime-kuma --target=review --verdict=PASS
  manage-state.py --action=cancel      --task=chg/add-uptime-kuma --note="not needed"
  manage-state.py --action=status      --task=chg/add-uptime-kuma
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass

MAX_CYCLES = 3
TASK_RE = re.compile(r'^(chg|inc)/[a-z0-9][a-z0-9-]{1,59}$')
TIERS = ('SMALL', 'MEDIUM', 'LARGE')

WORKFLOWS = {
    'CHANGE': {
        'start': 'node_0_change_request',
        'gates': ['gate_0_scope', 'gate_1_plan', 'gate_2_apply', 'gate_3_final', 'gate_rollback'],
        # plain edges (nodes that exit via a verdict are left out: use set-verdict)
        'edges': {
            'node_0_change_request': ['gate_0_scope'],
            'node_1_plan': ['gate_1_plan'],
            'node_2_prepare': ['node_3_review', 'gate_2_apply'],
            'node_6_record': ['completed'],
            'user_escalation': ['node_1_plan', 'node_2_prepare', 'gate_rollback'],
        },
        # gate exits: 'approve' targets need APPROVED, 'reject' targets need REJECTED
        'gate_edges': {
            'gate_0_scope': {'approve': ['node_1_plan', 'node_2_prepare'], 'reject': ['node_0_change_request']},
            'gate_1_plan': {'approve': ['node_2_prepare'], 'reject': ['node_1_plan']},
            'gate_2_apply': {'approve': ['node_4_apply'], 'reject': ['node_2_prepare']},
            'gate_rollback': {'approve': ['node_rollback'], 'reject': ['node_2_prepare']},
            'gate_3_final': {'approve': ['node_6_record'], 'reject': ['node_2_prepare']},
        },
        'verdicts': {
            'review': ('node_3_review', 'gate_2_apply', 'node_2_prepare'),
            'apply': ('node_4_apply', 'node_5_verify', 'gate_rollback'),
            'verify': ('node_5_verify', 'gate_3_final', 'gate_rollback'),
            'rollback': ('node_rollback', 'node_2_prepare', 'user_escalation'),
        },
        # node -> gates that must be APPROVED to enter it
        'requires': {
            'node_2_prepare': ['gate_0_scope'],
            'node_4_apply': ['gate_2_apply'],
            'node_rollback': ['gate_rollback'],
            'node_6_record': ['gate_3_final'],
        },
        'requires_unless_small': {'node_2_prepare': ['gate_1_plan']},
        # entering node resets these gates to PENDING (fresh approval needed)
        'resets': {
            'node_0_change_request': ['gate_0_scope', 'gate_1_plan', 'gate_2_apply', 'gate_3_final', 'gate_rollback'],
            'node_1_plan': ['gate_1_plan', 'gate_2_apply', 'gate_3_final', 'gate_rollback'],
            'node_2_prepare': ['gate_2_apply', 'gate_3_final', 'gate_rollback'],
        },
        'small_skip': {'node_1_plan', 'node_3_review'},
    },
    'INCIDENT': {
        'start': 'node_i0_triage',
        'gates': ['gate_i_fix', 'gate_i_final', 'gate_rollback'],
        'edges': {
            'node_i0_triage': ['gate_i_fix', 'node_i3_record'],   # straight to record = resolved without a change
            'node_i3_record': ['completed'],
            'user_escalation': ['node_i0_triage', 'gate_rollback'],
        },
        'gate_edges': {
            'gate_i_fix': {'approve': ['node_i1_apply'], 'reject': ['node_i0_triage']},
            'gate_rollback': {'approve': ['node_rollback'], 'reject': ['node_i0_triage']},
            'gate_i_final': {'approve': ['node_i3_record'], 'reject': ['node_i0_triage']},
        },
        'verdicts': {
            'apply': ('node_i1_apply', 'node_i2_verify', 'gate_rollback'),
            'verify': ('node_i2_verify', 'gate_i_final', 'node_i0_triage'),
            'rollback': ('node_rollback', 'node_i0_triage', 'user_escalation'),
        },
        'requires': {
            'node_i1_apply': ['gate_i_fix'],
            'node_rollback': ['gate_rollback'],
        },
        'requires_unless_small': {},
        'resets': {
            'node_i0_triage': ['gate_i_fix', 'gate_i_final', 'gate_rollback'],
        },
        'small_skip': set(),
    },
}

WAITING = {'gate': 'WAITING_USER_APPROVAL', 'user_escalation': 'ESCALATED', 'completed': 'COMPLETED', 'cancelled': 'CANCELLED'}

ARTIFACTS = ['CHANGE_REQUEST.md', 'CHANGE_PLAN.md', 'RUNBOOK.md', 'CHANGES.diff', 'CHANGE_REVIEW.md', 'EXECUTION_LOG.md',
             'VERIFICATION_REPORT.md', 'CHANGE_RECORD.md', 'INCIDENT_TRIAGE.md', 'POSTMORTEM.md',
             'baseline.json', 'post.json']


def iso_now():
    return datetime.now(timezone.utc).astimezone().isoformat()


def fail(msg):
    sys.stderr.write('ERROR: %s\n' % msg)
    return 1


def task_dir(task):
    root = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.agent-work'))
    path = os.path.realpath(os.path.join(root, *task.split('/')))
    if not path.startswith(root + os.sep):
        raise ValueError('task path escapes .agent-work')
    return path


def load(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def save(path, state):
    state['updated_at'] = iso_now()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, path)


def status_for(node):
    if node.startswith('gate_'):
        return WAITING['gate']
    return WAITING.get(node, 'RUNNING')


def enter(state, wf, node, status=None, note=None):
    """Move to node, applying gate resets and history."""
    for g in wf['resets'].get(node, []):
        if state['gate_checkpoints'].get(g) != 'PENDING':
            state['gate_checkpoints'][g] = 'PENDING'
    prev = state.get('current_node')
    state['current_node'] = node
    state['status'] = status or status_for(node)
    state.setdefault('history', []).append({'at': iso_now(), 'from': prev, 'to': node, 'status': state['status'],
                                            **({'note': note} if note else {})})


def check_requirements(state, wf, node):
    missing = [g for g in wf['requires'].get(node, []) if state['gate_checkpoints'].get(g) != 'APPROVED']
    if state.get('complexity') != 'SMALL':
        missing += [g for g in wf['requires_unless_small'].get(node, []) if state['gate_checkpoints'].get(g) != 'APPROVED']
    return missing


def refresh_artifacts(state, tdir):
    state['artifacts'] = {a: os.path.relpath(os.path.join(tdir, a)).replace(os.sep, '/')
                          for a in ARTIFACTS if os.path.exists(os.path.join(tdir, a))}


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument('--action', required=True, choices=['init', 'transition', 'approve', 'reject', 'set-verdict', 'cancel', 'status'])
    ap.add_argument('--task', required=True)
    ap.add_argument('--to')
    ap.add_argument('--gate')
    ap.add_argument('--complexity', choices=TIERS)
    ap.add_argument('--target')
    ap.add_argument('--verdict', type=str.upper, choices=['PASS', 'FAIL'])
    ap.add_argument('--note')
    a = ap.parse_args()

    if not TASK_RE.match(a.task):
        return fail("invalid --task '%s'. Use chg/<slug> or inc/<slug> (lowercase a-z0-9-)." % a.task)
    try:
        tdir = task_dir(a.task)
    except ValueError as e:
        return fail(str(e))
    sfile = os.path.join(tdir, 'STATE.json')
    wtype = 'INCIDENT' if a.task.startswith('inc/') else 'CHANGE'
    wf = WORKFLOWS[wtype]
    state = load(sfile)

    if a.action == 'init':
        if state:
            return fail('task id already used (status %s). Use --action=status, or pick a new slug.' % state.get('status'))
        complexity = a.complexity or ('SMALL' if wtype == 'INCIDENT' else 'MEDIUM')
        state = {'task_id': a.task, 'workflow_type': wtype, 'complexity': complexity,
                 'current_node': None, 'status': 'INITIALIZED', 'cycles': {'review': 0, 'verify': 0, 'apply': 0},
                 'gate_checkpoints': {g: 'PENDING' for g in wf['gates']}, 'approvals': [], 'artifacts': {},
                 'created_at': iso_now(), 'history': []}
        enter(state, wf, wf['start'])
        os.makedirs(tdir, exist_ok=True)
        try:
            os.chmod(os.path.dirname(tdir), 0o700)
            os.chmod(tdir, 0o700)
        except OSError:
            pass
        save(sfile, state)
        print('OK: initialized %s [%s, %s] at %s' % (a.task, wtype, complexity, wf['start']))
        print('   State file: %s' % os.path.relpath(sfile))
        return 0

    if not state:
        return fail('no STATE.json for %s. Run --action=init first.' % a.task)
    if state.get('status') in ('COMPLETED', 'CANCELLED') and a.action != 'status':
        return fail('task is %s. Start a new task id.' % state['status'])

    if a.action == 'status':
        refresh_artifacts(state, tdir)
        print(json.dumps(state, indent=2))
        return 0

    if a.action == 'cancel':
        enter(state, wf, 'cancelled', note=a.note)
        save(sfile, state)
        print('OK: %s cancelled' % a.task)
        return 0

    if a.action in ('approve', 'reject'):
        gate = a.gate or state['current_node']
        if gate not in state['gate_checkpoints']:
            return fail("unknown gate '%s'. Gates: %s" % (gate, ', '.join(state['gate_checkpoints'])))
        if state['current_node'] != gate:
            return fail("cannot %s %s: task is at %s, not at that gate." % (a.action, gate, state['current_node']))
        if not a.note:
            return fail('--note is required: quote the user message that gave this decision.')
        decision = 'APPROVED' if a.action == 'approve' else 'REJECTED'
        state['gate_checkpoints'][gate] = decision
        state['approvals'].append({'at': iso_now(), 'gate': gate, 'decision': decision, 'note': a.note})
        save(sfile, state)
        nxt = wf['gate_edges'][gate]['approve' if decision == 'APPROVED' else 'reject']
        print('OK: %s %s. Next: --action=transition --to=<%s>' % (gate, decision, '|'.join(nxt)))
        return 0

    if a.action == 'transition':
        to = a.to
        cur = state['current_node']
        if not to:
            return fail('--to is required')
        small = state.get('complexity') == 'SMALL'
        if cur in wf['gate_edges']:
            ge = wf['gate_edges'][cur]
            decision = state['gate_checkpoints'].get(cur)
            if to in ge['approve'] and decision != 'APPROVED':
                return fail('%s is %s. Record the user approval first: --action=approve --gate=%s --note="<user quote>"' % (cur, decision, cur))
            if to in ge['reject'] and decision != 'REJECTED':
                return fail('%s is %s. Record the user decision first: --action=reject --gate=%s --note="<user quote>"' % (cur, decision, cur))
            if to not in ge['approve'] + ge['reject']:
                return fail('illegal transition %s -> %s. Approved: %s. Rejected: %s.' % (cur, to, '|'.join(ge['approve']), '|'.join(ge['reject'])))
        else:
            allowed = wf['edges'].get(cur, [])
            if to not in allowed:
                hint = ' This node exits via --action=set-verdict.' if cur in [v[0] for v in wf['verdicts'].values()] else ''
                return fail('illegal transition %s -> %s. Allowed: %s.%s' % (cur, to, '|'.join(allowed) or 'none', hint))
        if cur == 'user_escalation' and not a.note:
            return fail('--note is required when leaving user_escalation: quote the user decision.')
        if small and to in wf['small_skip']:
            return fail('%s is skipped for SMALL tier.' % to)
        if not small and cur == 'node_2_prepare' and to == 'gate_2_apply':
            return fail('MEDIUM/LARGE changes must pass node_3_review before gate_2_apply.')
        if not small and cur == 'gate_0_scope' and to == 'node_2_prepare':
            return fail('MEDIUM/LARGE changes must go through node_1_plan.')
        missing = check_requirements(state, wf, to)
        if missing:
            return fail('cannot enter %s: gates not APPROVED: %s' % (to, ', '.join(missing)))
        if cur == 'user_escalation':
            state['cycles'] = {k: 0 for k in state['cycles']}
        enter(state, wf, to, note=a.note)
        refresh_artifacts(state, tdir)
        save(sfile, state)
        print('OK: %s -> %s (%s)' % (cur, to, state['status']))
        return 0

    if a.action == 'set-verdict':
        target = a.target
        if target not in wf['verdicts']:
            return fail("unknown --target '%s' for %s. Targets: %s" % (target, wtype, ', '.join(wf['verdicts'])))
        if not a.verdict:
            return fail('--verdict=PASS|FAIL is required')
        node, on_pass, on_fail = wf['verdicts'][target]
        if state['current_node'] != node:
            return fail('%s verdict only valid at %s (task is at %s).' % (target, node, state['current_node']))
        state['last_verdicts'] = dict(state.get('last_verdicts', {}), **{target: a.verdict})
        if a.verdict == 'PASS':
            nxt = on_pass
            if wtype == 'CHANGE' and target == 'rollback':
                state['rolled_back'] = True
            msg = '%s PASS -> %s' % (target, nxt)
        else:
            state['cycles'][target] = state['cycles'].get(target, 0) + 1
            n = state['cycles'][target]
            if target in ('review', 'verify', 'apply') and n >= MAX_CYCLES:
                nxt = 'user_escalation'
                msg = 'CIRCUIT BREAKER: %d failed %s cycles. Escalating to the user.' % (n, target)
            else:
                nxt = on_fail
                msg = '%s FAIL (cycle %d/%d) -> %s' % (target, n, MAX_CYCLES, nxt)
        enter(state, wf, nxt, note=a.note)
        refresh_artifacts(state, tdir)
        save(sfile, state)
        print(('WARNING: ' if nxt == 'user_escalation' else 'OK: ') + msg)
        return 0
    return fail('unhandled action')


if __name__ == '__main__':
    sys.exit(main())
