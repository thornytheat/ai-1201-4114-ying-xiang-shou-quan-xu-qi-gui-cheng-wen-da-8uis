#!/usr/bin/env python3
"""Run the work-number renewal scenario end to end against the local engine.

Phases (each gets a fresh temporary catalog so receipts/versions stay clean):

A.  State A - only CT-NEW-MASTER has a complete signed duration+credit package;
    old-annex clauses are region/purpose/unsigned decoys.  The work-number query
    carries no contract number -> the answer must be direct, quoting both
    clauses from CT-NEW-MASTER.
B.  Follow-up within followup_ttl (900s) with verified citations -> continue on
    the original contract.
C.  Follow-up after the TTL -> refuse to continue.
D.  A credit clause is republished with a new row version (old citation
    invalid) -> follow-up refuses.
E.  State B - the old annex becomes a second complete contract whose attribution
    differs from the new master -> the result must say "contract number
    required" (ask-rights-team), never silently pick the new contract.
F.  The same State B question with options.agreement set to each contract ->
    answer exactly the named contract and surface the attribution conflict.

Outputs: scenarios/work_number_case_report.md and
scenarios/work_number_case_result.json next to this script.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT))

from tests.work_number_fixture import (  # noqa: E402
    T0, FOLLOWUP_QUERY, NEW_AGREEMENT, OLD_AGREEMENT, WorkNumberWorld,
    state_a_initial, state_b_amendment, invalidate_master_credit_amendment,
    request_body,
)

REPORT_MD = ROOT / 'scenarios' / 'work_number_case_report.md'
REPORT_JSON = ROOT / 'scenarios' / 'work_number_case_result.json'
CLI_DIR = ROOT / 'scenarios' / 'cli'


def export_cli_artifacts() -> None:
    """Write a bundle/request set that the documented CLI can replay."""
    CLI_DIR.mkdir(parents=True, exist_ok=True)
    (CLI_DIR / 'work_number_bundle.json').write_text(
        json.dumps({'initial': state_a_initial()}, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8')
    (CLI_DIR / 'state_b_amendment.json').write_text(
        json.dumps(state_b_amendment(), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (CLI_DIR / 'invalidate_credit.json').write_text(
        json.dumps(invalidate_master_credit_amendment(), ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8')
    requests = {
        '00_first_turn.json': request_body(request_id='cli-first', at=T0),
        '01_direct_no_contract.json': request_body(request_id='cli-direct'),
        '02_followup_inside_ttl.json': request_body(
            request_id='cli-follow', at=T0 + 600, query=FOLLOWUP_QUERY, previous='cli-first'),
        '03_ambiguous_two_contracts.json': request_body(request_id='cli-ambiguous'),
        '04_pin_new_master.json': request_body(
            request_id='cli-pin-new', options={'agreement': NEW_AGREEMENT}),
        '05_pin_old_annex.json': request_body(
            request_id='cli-pin-old', options={'agreement': OLD_AGREEMENT}),
        '06_followup_expired.json': request_body(
            request_id='cli-follow-expired', at=T0 + 1200, query=FOLLOWUP_QUERY,
            previous='cli-first'),
    }
    for name, body in requests.items():
        (CLI_DIR / name).write_text(
            json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def brief_reply(result: dict) -> dict:
    resolution = result.get('contract_resolution') or {}
    return {
        'state': result.get('state'),
        'release': result.get('release'),
        'at': result.get('at'),
        'notes': result.get('notes'),
        'reasons': result.get('reasons'),
        'contract_resolution': resolution,
        'answer': result.get('answer'),
        'agreement': result.get('agreement'),
        'citations': [
            {'id': c['id'], 'agreement': c['agreement'], 'usage': c['usage'],
             'row_version': c['row_version'], 'quote': c['quote']}
            for c in result.get('citations', [])
        ],
        'items': [
            {'license_section': i['license_section'], 'agreement': i['agreement'],
             'permitted_use': i['permitted_use'], 'row_version': i['row_version'],
             'quote': i['citation']['quote']}
            for i in result.get('items', [])
        ],
        'handoff': result.get('handoff'),
        'counts': result.get('license_processing_counts'),
    }


def phase_a_direct() -> dict:
    with WorkNumberWorld() as world:
        first = world.ask(request_id='wn-a-direct')
        return {'title': 'A 单一证据齐全合同 → 直接答', 'result': brief_reply(first)}


def phase_b_followup_inside_ttl() -> dict:
    with WorkNumberWorld() as world:
        first = world.ask(request_id='wn-b-first', at=T0)
        follow = world.ask(request_id='wn-b-follow', at=T0 + 600,
                           query=FOLLOWUP_QUERY, previous='wn-b-first')
        same_citations = [
            (c['id'], c['row_version'], c['quote']) for c in first['citations']
        ] == [(c['id'], c['row_version'], c['quote']) for c in follow['citations']]
        return {'title': 'B 时限内追问且引文有效 → 沿用原合同',
                'first_agreement': first.get('agreement'),
                'citations_reused_verbatim': same_citations,
                'result': brief_reply(follow)}


def phase_c_followup_expired() -> dict:
    with WorkNumberWorld() as world:
        world.ask(request_id='wn-c-first', at=T0)
        follow = world.ask(request_id='wn-c-follow', at=T0 + 1200,
                          query=FOLLOWUP_QUERY, previous='wn-c-first')
        return {'title': 'C 超过 followup_ttl(900s) → 拒绝承接',
                'result': brief_reply(follow)}


def phase_d_citation_invalidated() -> dict:
    with WorkNumberWorld() as world:
        world.ask(request_id='wn-d-first', at=T0)
        world.publish(invalidate_master_credit_amendment())
        follow = world.ask(request_id='wn-d-follow', at=T0 + 300,
                          query=FOLLOWUP_QUERY, previous='wn-d-first')
        return {'title': 'D 原引文换版失效 → 拒绝承接',
                'published_revision': world.snapshot().license_edition_id,
                'result': brief_reply(follow)}


def phase_e_two_complete_conflicting() -> dict:
    with WorkNumberWorld() as world:
        world.publish(state_b_amendment())
        ambiguous = world.ask(request_id='wn-e-ambiguous')
        return {'title': 'E 两份完整合同署名冲突 → 要求补合同号',
                'release': world.snapshot().license_edition_id,
                'result': brief_reply(ambiguous)}


def phase_f_pinned_contracts() -> dict:
    with WorkNumberWorld() as world:
        world.publish(state_b_amendment())
        new_pinned = world.ask(request_id='wn-f-pin-new', options={'agreement': NEW_AGREEMENT})
        old_pinned = world.ask(request_id='wn-f-pin-old', options={'agreement': OLD_AGREEMENT})
        return {
            'title': 'F 补填合同号后按指定合同作答（并保留署名冲突提示）',
            'new_master': brief_reply(new_pinned),
            'old_annex': brief_reply(old_pinned),
        }


def render_markdown(report: dict) -> str:
    lines = [
        '# 作品编号续期问答 · 场景演练结果',
        '',
        f'判定时钟 T0={T0}（followup_ttl=900 秒）。场景数据与执行脚本见 '
        '`tests/work_number_fixture.py` 与 `scenarios/run_work_number_case.py`。',
        '',
        '## 结论速览',
        '',
        '| 阶段 | 系统状态 | 合同裁决 | 结论 |',
        '| --- | --- | --- | --- |',
    ]
    summary = report['summary']
    for row in summary:
        lines.append(f"| {row['phase']} | `{row['state']}` | `{row['verdict']}` | {row['conclusion']} |")
    lines.append('')

    for phase in report['phases']:
        lines += ['---', '', f"## {phase['title']}", '']
        if 'result' in phase:
            r = phase['result']
            res = r['contract_resolution']
            lines += [
                f"- state: `{r['state']}`；release: {r['release']}；at: {r['at']}",
                f"- contract_resolution.status: `{res.get('status')}`；"
                f"contract_number_required: `{res.get('contract_number_required')}`",
                f"- reasons: `{json.dumps(r['reasons'], ensure_ascii=False, sort_keys=True)}`",
                f"- notes: `{', '.join(r['notes'])}`",
            ]
            if res.get('attribution_conflict') is not None:
                lines.append(f"- attribution_conflict: `{res.get('attribution_conflict')}`")
            if r.get('handoff'):
                lines.append(f"- handoff: **{r['handoff']['team']}** — {r['handoff']['action']}")
            if r.get('answer'):
                lines += ['', '**答复引文（同一份合同）：**', '', '```']
                lines.append(r['answer'])
                lines.append('```')
            if r['items']:
                lines += ['', '**条目：**', '']
                for item in r['items']:
                    lines.append(
                        f"- `{item['license_section']}` {item['permitted_use']} "
                        f"@ {item['agreement']} rv{item['row_version']}：{item['quote']}"
                    )
            if res.get('conflicts'):
                lines += ['', '**候选合同与署名冲突：**', '']
                for block in res['conflicts']:
                    for candidate in block['candidates']:
                        lines.append(
                            f"- {candidate['agreement']} complete={candidate['complete']} "
                            f"署名 rv{candidate.get('attribution_row_version')}：{candidate.get('attribution_quote')}"
                        )
            if phase.get('citations_reused_verbatim') is not None:
                lines.append(f"- 追问引文与首轮逐字一致：`{phase['citations_reused_verbatim']}`")
            if phase.get('published_revision'):
                lines.append(f"- 失效修订发布版本：{phase['published_revision']}")
        else:
            for key in ('new_master', 'old_annex'):
                r = phase[key]
                res = r['contract_resolution']
                lines += [
                    f"### {key}",
                    '',
                    f"- state: `{r['state']}`；status: `{res.get('status')}`；"
                    f"resolved: `{res.get('resolved_agreement') or (res.get('resolved') or [{}])[0].get('agreement')}`",
                    f"- attribution_conflict: `{res.get('attribution_conflict')}`",
                ]
                if r.get('answer'):
                    lines += ['', '```', r['answer'], '```']
                for item in r['items']:
                    lines.append(
                        f"- `{item['license_section']}` {item['permitted_use']} "
                        f"@ {item['agreement']}：{item['quote']}"
                    )
                if r.get('handoff'):
                    lines.append(f"- handoff: {r['handoff']['action']}")
        lines.append('')
    return '\n'.join(lines) + '\n'


def main() -> int:
    phases = [
        phase_a_direct(),
        phase_b_followup_inside_ttl(),
        phase_c_followup_expired(),
        phase_d_citation_invalidated(),
        phase_e_two_complete_conflicting(),
        phase_f_pinned_contracts(),
    ]

    a = phases[0]['result']['contract_resolution']
    b = phases[1]['result']['contract_resolution']
    c = phases[2]['result']
    d = phases[3]['result']
    e = phases[4]['result']
    f_new = phases[5]['new_master']['contract_resolution']
    f_old = phases[5]['old_annex']['contract_resolution']

    summary = [
        {'phase': 'A 单一完整合同', 'state': phases[0]['result']['state'],
         'verdict': a.get('status'), 'conclusion': '期限与署名均引自 CT-NEW-MASTER，直接答'},
        {'phase': 'B 时限内追问', 'state': phases[1]['result']['state'],
         'verdict': b.get('status'), 'conclusion': '原引文有效，沿用 CT-NEW-MASTER'},
        {'phase': 'C 超期追问', 'state': c['state'], 'verdict': (c['contract_resolution'] or {}).get('status'),
         'conclusion': '超过 900s TTL，拒绝承接并引导重新查询'},
        {'phase': 'D 引文失效追问', 'state': d['state'], 'verdict': (d['contract_resolution'] or {}).get('status'),
         'conclusion': '原行版本/引文已换版，拒绝承接'},
        {'phase': 'E 两份完整合同', 'state': e['state'], 'verdict': e['contract_resolution'].get('status'),
         'conclusion': '旧附约署名与新主合同冲突，必须补合同号'},
        {'phase': 'F 补号-新主合同', 'state': phases[5]['new_master']['state'],
         'verdict': f_new.get('status'), 'conclusion': '按 CT-NEW-MASTER 署名（林岚）作答并提示冲突'},
        {'phase': 'F 补号-旧附约', 'state': phases[5]['old_annex']['state'],
         'verdict': f_old.get('status'), 'conclusion': '按 CT-ANNEX-OLD 署名（周启明）作答'},
    ]

    report = {'t0': T0, 'followup_ttl_seconds': 900, 'summary': summary, 'phases': phases}
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n',
                           encoding='utf-8')
    REPORT_MD.write_text(render_markdown(report), encoding='utf-8')
    export_cli_artifacts()

    for row in summary:
        print(f"[{row['phase']}] state={row['state']} verdict={row['verdict']} -> {row['conclusion']}")
    print(f'\n报告已写入 {REPORT_MD}')
    print(f'机器结果已写入 {REPORT_JSON}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
