"""Regression tests for the work-number renewal decision brief.

Rules under test (the scenario narrative):

1. Search by work number; a new question carries no contract number.  Duration
   and attribution must be quoted from the SAME signed contract.  When exactly
   one agreement has a complete evidence package, answer directly.
2. Limited recall/selection slots must not let out-of-area / out-of-purpose
   clauses displace the applicable contract; scope violations carry reason
   codes and never reach the answer.
3. A follow-up inside followup_ttl with still-valid citations reuses the
   original contract; after TTL expiry or citation invalidation the desk
   refuses to continue.
4. When the same work has TWO complete valid contracts whose attribution
   differs, the result must explicitly require the contract number
   (``ask-rights-team`` + ``contract-number-required``) instead of silently
   preferring the new master; supplying ``options.agreement`` answers exactly
   that contract and keeps the conflict visible.
"""

import json
import unittest

from image_licensing.asset_clearance.conditions import check_license_eligibility

from tests.work_number_fixture import (
    T0, FOLLOWUP_QUERY, NEW_AGREEMENT, OLD_AGREEMENT, WorkNumberWorld,
    state_b_amendment, invalidate_master_credit_amendment,
)


class TestWorkNumberContractDecision(unittest.TestCase):
    def setUp(self):
        self.world = WorkNumberWorld()
        self.addCleanup(self.world.cleanup)

    # -- Rule 1 + 2: single complete package -> direct answer -----------------

    def test_single_complete_contract_answers_directly_with_same_contract_pair(self):
        result = self.world.ask(request_id='wn-test-direct')
        self.assertEqual(result['state'], 'license-cited')
        resolution = result['contract_resolution']
        self.assertEqual(resolution['status'], 'direct-answer')
        self.assertFalse(resolution['contract_number_required'])

        items = {item['permitted_use']: item for item in result['items']}
        self.assertIn('duration', items)
        self.assertIn('credit', items)
        # The term and the attribution come from one and the same signed contract.
        self.assertEqual(items['duration']['agreement'], NEW_AGREEMENT)
        self.assertEqual(items['credit']['agreement'], NEW_AGREEMENT)
        self.assertIn('十二个月', items['duration']['citation']['quote'])
        self.assertIn('林岚', items['credit']['citation']['quote'])
        self.assertEqual(result['agreement'], NEW_AGREEMENT)
        # The region-overreach annex clause was masked at evidence time.
        self.assertEqual(result['reasons'].get('territory-excluded'), 1)
        # The whole receipt must remain JSON-serializable for the CLI/HTTP layer.
        json.dumps(result, ensure_ascii=False, allow_nan=False)

    def test_out_of_purpose_and_unsigned_annex_clauses_are_masked(self):
        edition = self.world.snapshot()
        query = self.world.parsed_query(request_id='wn-test-parse')
        records = {row['id']: row for row in edition.image_license_term_records}
        rules = edition.license_rules

        draft = check_license_eligibility(records['wn-old-credit-draft'], query, rules)
        self.assertEqual(draft.code, 'unsigned-licence')
        exhibition = check_license_eligibility(
            records['wn-old-credit-exhibition'], query, rules)
        self.assertEqual(exhibition.code, 'licence-purpose-excluded')

        result = self.world.ask(request_id='wn-test-decoys')
        quoted_keys = {item['license_section'] for item in result['items']}
        self.assertNotIn('wn-old-credit-draft', quoted_keys)
        self.assertNotIn('wn-old-credit-exhibition', quoted_keys)
        self.assertNotIn('wn-old-duration-overseas', quoted_keys)

    def test_tight_slot_limit_keeps_duration_and_attribution_pair(self):
        result = self.world.ask(request_id='wn-test-limit', limit=2)
        self.assertEqual(result['state'], 'license-cited')
        self.assertEqual(
            [item['license_section'] for item in result['items']],
            ['wn-new-duration', 'wn-new-credit'],
        )
        self.assertEqual(
            [item['permitted_use'] for item in result['items']],
            ['duration', 'credit'],
        )
        self.assertEqual(result['license_processing_counts']['selected'], 2)

    # -- Rule 3: follow-up TTL and citation validity ---------------------------

    def test_followup_within_ttl_reuses_original_contract_and_quotes(self):
        first = self.world.ask(request_id='wn-fu-first', at=T0)
        follow = self.world.ask(
            request_id='wn-fu-ok', at=T0 + 600,
            query=FOLLOWUP_QUERY, previous='wn-fu-first',
        )
        self.assertEqual(follow['state'], 'license-cited')
        self.assertEqual(follow['contract_resolution']['status'], 'direct-answer')
        self.assertEqual({item['agreement'] for item in follow['items']}, {NEW_AGREEMENT})

        def citation_triples(receipt):
            return [(c['id'], c['row_version'], c['quote']) for c in receipt['citations']]

        self.assertEqual(citation_triples(follow), citation_triples(first))

    def test_followup_after_ttl_is_refused(self):
        self.world.ask(request_id='wn-fu-exp-first', at=T0)
        follow = self.world.ask(
            request_id='wn-fu-expired', at=T0 + 1200,
            query=FOLLOWUP_QUERY, previous='wn-fu-exp-first',
        )
        self.assertEqual(follow['state'], 'ask-rights-team')
        self.assertEqual(follow['citations'], [])
        self.assertIn('expired-or-missing-context', follow['notes'])
        self.assertEqual(follow['contract_resolution']['status'], 'conversation-not-continued')
        self.assertIn('时限', follow['handoff']['action'])

    def test_followup_after_citation_revision_is_refused(self):
        self.world.ask(request_id='wn-fu-inv-first', at=T0)
        self.world.publish(invalidate_master_credit_amendment())
        follow = self.world.ask(
            request_id='wn-fu-invalid', at=T0 + 300,
            query=FOLLOWUP_QUERY, previous='wn-fu-inv-first',
        )
        self.assertEqual(follow['state'], 'ask-rights-team')
        self.assertEqual(follow['citations'], [])
        self.assertIn('expired-or-missing-context', follow['notes'])
        self.assertIsNotNone(follow.get('handoff'))

    # -- Rule 4: two complete conflicting contracts -> ask for contract number -

    def test_two_complete_contracts_with_conflicting_attribution_require_number(self):
        self.world.publish(state_b_amendment())
        result = self.world.ask(request_id='wn-ambiguous')

        self.assertEqual(result['state'], 'ask-rights-team')
        resolution = result['contract_resolution']
        self.assertEqual(resolution['status'], 'contract-number-required')
        self.assertTrue(resolution['contract_number_required'])
        self.assertTrue(resolution['attribution_conflict'])
        self.assertEqual(result['items'], [])
        self.assertIn('ambiguous-agreement', result['reasons'])
        self.assertIn('ask-for-agreement-reference', result['notes'])

        candidate_agreements = {
            candidate['agreement']
            for block in resolution['conflicts']
            for candidate in block['candidates']
        }
        self.assertEqual(candidate_agreements, {NEW_AGREEMENT, OLD_AGREEMENT})
        encoded = json.dumps(resolution, ensure_ascii=False)
        self.assertIn('林岚', encoded)
        self.assertIn('周启明', encoded)
        # The handoff must tell the specialist exactly what to supplement.
        self.assertIn('合同编号', result['handoff']['action'])
        self.assertEqual(result['handoff']['team'], '授权组合同管理岗')

    def test_supplying_contract_number_answers_named_contract(self):
        self.world.publish(state_b_amendment())

        new_reply = self.world.ask(
            request_id='wn-pin-new', options={'agreement': NEW_AGREEMENT})
        self.assertEqual(new_reply['state'], 'license-cited')
        self.assertEqual(new_reply['contract_resolution']['status'], 'direct-answer')
        self.assertEqual(new_reply['contract_resolution']['resolved_agreement'], NEW_AGREEMENT)
        new_quotes = '\n'.join(item['citation']['quote'] for item in new_reply['items'])
        self.assertIn('林岚', new_quotes)
        self.assertNotIn('周启明', new_quotes)
        # The conflict is still surfaced as a warning when pinning one side.
        self.assertTrue(new_reply['contract_resolution']['attribution_conflict'])

        old_reply = self.world.ask(
            request_id='wn-pin-old', options={'agreement': OLD_AGREEMENT})
        self.assertEqual(old_reply['state'], 'license-cited')
        self.assertEqual(old_reply['contract_resolution']['resolved_agreement'], OLD_AGREEMENT)
        old_quotes = '\n'.join(item['citation']['quote'] for item in old_reply['items'])
        self.assertIn('周启明', old_quotes)
        self.assertNotIn('林岚', old_quotes)

    def test_unknown_contract_number_yields_auditable_empty_result(self):
        result = self.world.ask(
            request_id='wn-pin-unknown', options={'agreement': 'CT-DOES-NOT-EXIST'})
        self.assertEqual(result['state'], 'ask-rights-team')
        self.assertEqual(result['contract_resolution']['status'], 'agreement-not-found')
        self.assertEqual(result['items'], [])
        self.assertIn('agreement-reference-not-found', result['reasons'])


if __name__ == '__main__':
    unittest.main()
