"""Scenario fixture for the work-number renewal question.

World encoded from the renewal-brief scenario:

* work ``WP-2026-007`` (machine asset key ``asset-wp-007``);
* new master contract ``CT-NEW-MASTER`` carries complete, signed, in-scope
  duration and attribution clauses (attribution: photographer 林岚);
* old annex ``CT-ANNEX-OLD`` initially only has an out-of-territory duration
  clause, an unsigned credit draft and a purpose-excluded credit clause, so it
  never forms a complete package;
* the state-B amendment completes the old annex with a valid domestic print
  duration + credit pair whose attribution (摄影师 周启明, 2018) differs from
  the new master's (林岚, 2024) -> the system must ask for the contract number;
* the invalidation amendment rewrites the new master credit clause so a saved
  citation's row version / quote no longer verifies.

The same builder is used by ``tests/test_work_number_contract.py`` and by
``scenarios/run_work_number_case.py``.
"""

from tempfile import TemporaryDirectory
from pathlib import Path

from image_licensing.contracts import ImageLicenseTermReader, LicenseRenewalNeed
from image_licensing.portal import ImageLicenseTermDesk
from image_licensing.renewal_questions.service import parse_license_query

T0 = 1796100000
ASSET = 'asset-wp-007'
WORK_NUMBER = 'WP-2026-007'
NEW_AGREEMENT = 'CT-NEW-MASTER'
OLD_AGREEMENT = 'CT-ANNEX-OLD'

QUERY = 'asset-wp-007 期限 署名 续期'
FOLLOWUP_QUERY = '同一件影像 期限 署名'


def char_span(text: str, needle: str) -> dict:
    start = text.index(needle)
    return {'start': start, 'end': start + len(needle)}


def handoff_settings() -> dict:
    return {
        'collection_coverage': ['photographs', 'negatives'],
        'collection_default': 'photographs',
        'explain_handoff_directory': {
            'default': {
                'team': 'Rights Desk 授权组',
                'action': '请核对作品编号与已签合同后再办理续期答复。',
            },
            'ambiguous-agreement': {
                'team': '授权组合同管理岗',
                'action': '同一作品存在两份证据齐全但署名不一致的合同，请补填合同编号后再答复，系统不自行择新。',
            },
            'contract-evidence-incomplete': {
                'team': '授权组证据岗',
                'action': '期限与署名未能在同一份已签合同内集齐引文，请补全合同证据或合同编号。',
            },
            'expired-or-missing-context': {
                'team': '授权组会话岗',
                'action': '追问已超出时限或原引文失效，请按作品编号重新发起查询。',
            },
        },
        'followup_ttl': 900,
        'license_renewal_need_aliases': {
            'image renewal': 'archive reproduction',
            'picture reuse': 'archive reproduction',
            'print licence': 'archive reproduction',
        },
        'minimum_coverage': 0.5,
        'plan_renewal_sources': ['field-log', 'publisher-register'],
        'plan_renewal_stations': ['image_licensing-office', 'image_licensing-satellite'],
        'recall_limit': 100,
        'renewal_references': ['that license', 'the same asset', '同一件影像'],
    }


def clause_record(record_id: str, agreement: str, family: str, text: str, quote: str,
                  section_heading: str, answer_key: str, *,
                  area: str = 'photographs', territory: str = 'domestic',
                  purposes=('print',), signed: bool = True, public_excerpt: bool = True,
                  edition: int = 3, duration_months: float = 12.0,
                  allowed_copies: float = 5000.0, contract_use_pct: float = 65.0,
                  renewal_review_days: float = 10.0,
                  station: str = 'image_licensing-office', source_group: str = 'field-log',
                  counterparties=('wn-registry',), group: str | None = None,
                  recorded_stamp: int = 1796099400, updated_stamp: int = 1796099930) -> dict:
    return {
        'affiliated_archive': station,
        'agreement': agreement,
        'allowed_copies': allowed_copies,
        'answer_key': answer_key,
        'approved': signed,
        'area': area,
        'asset_reference': ASSET,
        'clause_family': family,
        'contract_use_pct': contract_use_pct,
        'counterparties': list(counterparties),
        'default_walk_m': 145,
        'deny_readers': [],
        'duration_months': duration_months,
        'edition': edition,
        'grants': ['public'],
        'id': record_id,
        'image_license_term_facets': ['work-number-renewal', ASSET, family],
        'image_license_term_group': group or f'wn-{family}',
        'image_license_term_live_from': 1796013600,
        'image_license_term_live_until': 1796121600,
        'image_license_term_publisher': 'operations',
        'image_license_term_terms': [WORK_NUMBER, 'work number renewal', family],
        'licence_state': 'open',
        'license_heading': f'{WORK_NUMBER} · {agreement} · {family}',
        'location': [125, 35],
        'permitted_use': family,
        'plan_renewal_batch': 'readings-1',
        'plan_renewal_updated_at': updated_stamp,
        'public_excerpt': public_excerpt,
        'publication': 'signed-handbook',
        'purposes': list(purposes),
        'readers': [],
        'recorded_at': recorded_stamp,
        'renewal_from': 1796096400,
        'renewal_review_days': renewal_review_days,
        'renewal_until': 1796110800,
        'scope_proof': 'signed-handbook',
        'sections': [{'heading': section_heading, **char_span(text, quote)}],
        'signed': signed,
        'supersedes': [],
        'territory': territory,
        'territory_group': source_group,
        'text': text,
    }


def new_master_rows() -> list[dict]:
    duration_text = (
        '  作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。\n'
        '  CT-NEW-MASTER 期限条款（已签署新主合同）。'
    )
    credit_text = (
        '  作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。\n'
        '  CT-NEW-MASTER 署名条款（已签署新主合同）。'
    )
    territory_text = (
        '  作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。\n'
        '  CT-NEW-MASTER 地区条款（已签署新主合同）。'
    )
    return [
        clause_record(
            'wn-new-duration', NEW_AGREEMENT, 'duration', duration_text,
            '作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。',
            f'{WORK_NUMBER} 续期 期限', '十二个月', edition=3, duration_months=12.0,
            group='wn-new-master',
        ),
        clause_record(
            'wn-new-credit', NEW_AGREEMENT, 'credit', credit_text,
            '作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。',
            f'{WORK_NUMBER} 署名', '林岚', edition=3, duration_months=12.0,
            station='image_licensing-satellite', source_group='publisher-register',
            group='wn-new-master',
        ),
        clause_record(
            'wn-new-territory', NEW_AGREEMENT, 'territory', territory_text,
            '作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。',
            f'{WORK_NUMBER} 地区', '境内', edition=3, duration_months=12.0,
            group='wn-new-master',
        ),
    ]


def old_annex_decoy_rows() -> list[dict]:
    overseas_text = (
        '  作品编号 WP-2026-007（asset-wp-007）旧附约期限：海外使用续期六个月。\n'
        '  CT-ANNEX-OLD 旧附约期限条款（地区越权样本）。'
    )
    draft_credit_text = (
        '  作品编号 WP-2026-007（asset-wp-007）旧附约署名（未签章草案）：摄影师 周启明。\n'
        '  CT-ANNEX-OLD 草案，尚未签署。'
    )
    exhibition_credit_text = (
        '  作品编号 WP-2026-007（asset-wp-007）旧附约署名：展览用途须标注摄影师 周启明。\n'
        '  CT-ANNEX-OLD 署名条款（用途越权样本）。'
    )
    return [
        clause_record(
            'wn-old-duration-overseas', OLD_AGREEMENT, 'duration', overseas_text,
            '作品编号 WP-2026-007（asset-wp-007）旧附约期限：海外使用续期六个月。',
            f'{WORK_NUMBER} 旧附约 期限', '六个月', territory='overseas', edition=1,
            duration_months=6.0, group='wn-old-annex-decoy',
        ),
        clause_record(
            'wn-old-credit-draft', OLD_AGREEMENT, 'credit', draft_credit_text,
            '作品编号 WP-2026-007（asset-wp-007）旧附约署名（未签章草案）：摄影师 周启明。',
            f'{WORK_NUMBER} 旧附约 署名', '周启明', signed=False, public_excerpt=False,
            edition=1, duration_months=6.0, group='wn-old-annex-decoy',
        ),
        clause_record(
            'wn-old-credit-exhibition', OLD_AGREEMENT, 'credit', exhibition_credit_text,
            '作品编号 WP-2026-007（asset-wp-007）旧附约署名：展览用途须标注摄影师 周启明。',
            f'{WORK_NUMBER} 旧附约 署名', '周启明', purposes=('exhibition',),
            edition=1, duration_months=6.0, group='wn-old-annex-decoy',
        ),
    ]


def old_annex_complete_rows() -> list[dict]:
    duration_text = (
        '  作品编号 WP-2026-007（asset-wp-007）旧附约期限：续期六个月，自书面批准之日起算。\n'
        '  CT-ANNEX-OLD 已签旧附约期限条款。'
    )
    credit_text = (
        '  作品编号 WP-2026-007（asset-wp-007）旧附约署名：每版须标注「© 2018 市档案馆 · 摄影师 周启明」。\n'
        '  CT-ANNEX-OLD 已签旧附约署名条款，署名与新主合同不同。'
    )
    return [
        clause_record(
            'wn-old-duration', OLD_AGREEMENT, 'duration', duration_text,
            '作品编号 WP-2026-007（asset-wp-007）旧附约期限：续期六个月，自书面批准之日起算。',
            f'{WORK_NUMBER} 旧附约 期限', '六个月', edition=1, duration_months=6.0,
            group='wn-old-annex',
        ),
        clause_record(
            'wn-old-credit', OLD_AGREEMENT, 'credit', credit_text,
            '作品编号 WP-2026-007（asset-wp-007）旧附约署名：每版须标注「© 2018 市档案馆 · 摄影师 周启明」。',
            f'{WORK_NUMBER} 旧附约 署名', '周启明', edition=1, duration_months=6.0,
            station='image_licensing-satellite', source_group='publisher-register',
            group='wn-old-annex',
        ),
    ]


def state_a_initial() -> dict:
    return {
        'base': 0,
        'operation_id': 'wn-initial-state-a',
        'settings': handoff_settings(),
        'upsert': new_master_rows() + old_annex_decoy_rows(),
    }


def state_b_amendment() -> dict:
    return {
        'base': 1,
        'operation_id': 'wn-state-b-complete-old-annex',
        'upsert': old_annex_complete_rows(),
    }


def invalidate_master_credit_amendment() -> dict:
    original = new_master_rows()[1]
    changed_text = (
        '  作品编号 WP-2026-007（asset-wp-007）署名要求（2026 修订）：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚（修订署名）」。\n'
        '  CT-NEW-MASTER 署名条款已换版，旧引文失效。'
    )
    changed = dict(original)
    changed['text'] = changed_text
    changed['sections'] = [{'heading': f'{WORK_NUMBER} 署名',
                            **char_span(changed_text,
                                        '作品编号 WP-2026-007（asset-wp-007）署名要求（2026 修订）：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚（修订署名）」。')}]
    return {'base': 1, 'operation_id': 'wn-invalidate-master-credit', 'upsert': [changed]}


def request_body(*, query: str = QUERY, at: int = T0, request_id: str = 'wn-q',
                 options: dict | None = None, previous: str | None = None,
                 limit: int = 6) -> dict:
    body = {
        'query': query,
        'at': at,
        'limit': limit,
        'request_id': request_id,
        'options': {'collection': 'photographs', 'territory': 'domestic'} | (options or {}),
    }
    if previous is not None:
        body['previous'] = previous
    return body


class WorkNumberWorld:
    """A temporary catalog seeded with the work-number scenario."""

    def __init__(self, seed_body: dict | None = None, subject: str = 'wn-archivist'):
        self._directory = TemporaryDirectory()
        self.path = Path(self._directory.name) / 'catalog.state'
        self.desk = ImageLicenseTermDesk(self.path)
        self.actor = ImageLicenseTermReader(subject, ('public',))
        self.seed_receipt = self.desk.license_registry.publish(seed_body or state_a_initial())

    def ask(self, **kwargs) -> dict:
        body = request_body(**kwargs)
        return self.desk.search(body, self.actor)

    def parsed_query(self, **kwargs):
        body = request_body(**kwargs)
        need = LicenseRenewalNeed.from_body(body, self.actor)
        return parse_license_query(need, self.snapshot().license_rules)

    def publish(self, amendment: dict) -> dict:
        return self.desk.license_registry.publish(amendment)

    def snapshot(self, revision: int | None = None):
        return self.desk.license_registry.license_snapshot(revision)

    def cleanup(self) -> None:
        self._directory.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cleanup()
