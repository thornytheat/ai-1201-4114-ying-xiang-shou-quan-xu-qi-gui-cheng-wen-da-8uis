"""Same-contract evidence packages for work-number renewal questions.

A renewal answer that reports a term (``duration``) and an attribution line
(``credit``) must quote both clauses from the *same signed agreement*.  The
recall, clearance and observation stages have already removed clauses that are
out of collection area, territory, purpose, signature or party scope; this
module groups the surviving citable matches into per-asset / per-agreement
packages and decides whether the question can be answered directly or the
contract (agreement) number must be supplied.

The decision is deliberately fail-closed:

* exactly one complete package for the requested families -> direct answer
  drawn only from that agreement;
* two or more complete packages for the same work -> ``contract-number-required``
  (the legacy ``ambiguous-agreement`` hold / ``ask-for-agreement-reference``
  note are preserved);
* no complete package -> ``contract-evidence-incomplete``;
* an explicit ``options.agreement`` pins the resolution to one contract.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass

from ..contracts import Rejected, identifier

# Canonical clause families and the query tokens that request them.  The token
# sets are matched against NFKC/case-folded query terms (see
# ``renewal_questions.formulation``), so Chinese business words work directly.
DEFAULT_FAMILY_TERMS: dict[str, tuple[str, ...]] = {
    'duration': (
        'duration', 'durations', 'term', 'terms', 'months', 'month',
        'renewal-period', 'period', '期限', '续期期限', '时长', '月',
    ),
    'credit': (
        'credit', 'credits', 'attribution', 'byline', 'credit-line',
        '署名', '落款', '署名权', '作者', '摄影',
    ),
    'territory': (
        'territory', 'region', 'regions', 'domestic', 'overseas',
        '境内', '境外', '地区', '地域', '区域',
    ),
    'purpose': (
        'purpose', 'purposes', 'use', 'usage', 'uses', '用途', '使用', '复制',
    ),
}
FAMILY_ORDER = ('duration', 'credit', 'territory', 'purpose')
DEFAULT_REQUIRED_FAMILIES = ('duration', 'credit')


@dataclass(frozen=True)
class ContractResolution:
    found: tuple
    holds: dict[str, int]
    notes: tuple[str, ...]
    decision: dict


def family_term_map(rules: dict) -> dict[str, tuple[str, ...]]:
    raw = rules.get('clause_family_terms')
    mapping: dict[str, tuple[str, ...]] = {}
    if isinstance(raw, dict):
        for family, terms in raw.items():
            if isinstance(family, str) and isinstance(terms, list):
                cleaned = tuple(str(term).casefold() for term in terms if isinstance(term, str) and term.strip())
                if cleaned:
                    mapping[family.casefold()] = cleaned
    for family, terms in DEFAULT_FAMILY_TERMS.items():
        mapping.setdefault(family, terms)
    return mapping


def required_families(query, rules: dict, options: dict) -> tuple[str, ...]:
    """The clause families the question asks to be answered from one contract."""
    explicit = options.get('required_clause_families')
    if explicit is not None:
        if not isinstance(explicit, list) or not 1 <= len(explicit) <= 8 or any(not isinstance(family, str) for family in explicit):
            raise Rejected('invalid-required-families',
                           'required_clause_families must be a list of one to eight family codes')
        return tuple(dict.fromkeys(identifier(family, 'required_clause_family').casefold()
                                   for family in explicit))
    terms = set(query.license_terms)
    term_map = family_term_map(rules)
    inferred = tuple(family for family in FAMILY_ORDER
                     if family in term_map and any(term in terms for term in term_map[family]))
    if inferred:
        return inferred
    configured = rules.get('renewal_required_families', DEFAULT_REQUIRED_FAMILIES)
    if (isinstance(configured, list) and 1 <= len(configured) <= 8
            and all(isinstance(family, str) and family.strip() for family in configured)):
        return tuple(dict.fromkeys(family.casefold() for family in configured))
    return DEFAULT_REQUIRED_FAMILIES


def _top_winner(matches):
    return sorted(matches, key=lambda match: (-match.license_score, match.key))[0]


def _scaled(match):
    return match.enrich(explain_priority_score=round(match.license_score, 8))


def build_packages(matches) -> tuple[dict[tuple[str, str], dict[str, object]], Counter]:
    """Group surviving matches by ``(asset, agreement)`` and pick one winner per family.

    The edition-latest and conflicting-qualification rules mirror the historical
    per-agreement topic selection, but the grouping key also carries the work
    (asset) so two works can never be merged into one package.
    """
    grouped: dict[tuple[str, str], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for match in matches:
        citation = match.license_signals['citation']
        asset = citation.get('asset') or 'unknown-asset'
        grouped[(asset, citation['agreement'])][citation['usage']].append(match)

    packages: dict[tuple[str, str], dict[str, object]] = {}
    ignored: Counter = Counter()
    for key, by_family in grouped.items():
        covered = {
            supersede
            for family_matches in by_family.values()
            for match in family_matches
            for supersede in (match.image_license_term.get('supersedes') or [])
            if isinstance(supersede, str)
        }
        winners: dict[str, object] = {}
        for family, provisions in by_family.items():
            live = [match for match in provisions if match.key not in covered]
            ignored['superseded-license-clause'] += len(provisions) - len(live)
            if not live:
                continue
            latest_edition = max(match.license_signals['citation']['edition'] for match in live)
            current = [match for match in live
                       if match.license_signals['citation']['edition'] == latest_edition]
            qualifications = {match.license_signals.get('qualification', '').casefold()
                               for match in current}
            if len(qualifications) > 1:
                ignored['conflicting-renewal-terms'] += 1
                continue
            winners[family] = _top_winner(current)
        packages[key] = winners
    return packages, ignored


def _family_brief(family: str, match) -> dict:
    citation = match.license_signals['citation']
    return {
        'key': match.key,
        'row_version': citation['row_version'],
        'edition': citation['edition'],
        'quote': citation['quote'],
        'span': [citation['span'][0], citation['span'][1]],
    }


def package_brief(agreement: str, winners: dict, required: tuple[str, ...]) -> dict:
    families = {family: _family_brief(family, match) for family, match in winners.items()}
    missing = [family for family in required if family not in winners]
    credit = families.get('credit')
    return {
        'agreement': agreement,
        'complete': not missing,
        'missing_families': missing,
        'families': families,
        'attribution_quote': credit['quote'] if credit else None,
        'attribution_row_version': credit['row_version'] if credit else None,
    }


def _conflict_detail(complete_briefs: list[dict]) -> dict:
    """Compare the required clauses across complete candidate packages."""
    conflicting: dict[str, dict[str, str]] = {}
    for family in ('duration', 'credit'):
        quotes = {brief['agreement']: (brief['families'].get(family) or {}).get('quote')
                  for brief in complete_briefs}
        distinct = {quote for quote in quotes.values() if quote}
        if len(distinct) > 1:
            conflicting[family] = quotes
    return {
        'conflicting_families': sorted(conflicting),
        'conflict_quotes': conflicting,
        'attribution_conflict': 'credit' in conflicting,
    }


def _ordered_winners(winners: dict, required: tuple[str, ...]) -> list:
    """Required pair (term then attribution) gets slot priority; rest by score."""
    ordered = [winners[family] for family in required if family in winners]
    extra = [match for family, match in winners.items() if family not in required]
    ordered.extend(sorted(extra, key=lambda match: (-match.license_score, match.key)))
    return ordered


def resolve_contract_packages(matches, query, rules: dict,
                              requested_agreement: str | None, limit: int) -> ContractResolution:
    options = query.license_renewal_need.options
    required = required_families(query, rules, options)
    packages, ignored = build_packages(matches)
    holds: Counter = Counter({code: count for code, count in ignored.items() if count > 0})

    assets: dict[str, dict[str, dict]] = defaultdict(dict)
    for (asset, agreement), winners in packages.items():
        assets[asset][agreement] = winners

    asset_reports = [
        {'asset': asset,
         'packages': [package_brief(agreement, winners, required)
                      for agreement, winners in sorted(agreements.items())]}
        for asset, agreements in sorted(assets.items())
    ]

    # --- Explicit contract number supplied: answer exactly that contract. ---
    if requested_agreement is not None:
        chosen = [(asset, agreement, winners)
                  for (asset, agreement), winners in packages.items()
                  if agreement == requested_agreement]
        if not chosen:
            decision = {
                'status': 'agreement-not-found',
                'requested_agreement': requested_agreement,
                'required_families': list(required),
                'assets': asset_reports,
            }
            holds['agreement-reference-not-found'] += 1
            return ContractResolution((), dict(holds), ('ask-for-agreement-reference',), decision)

        found: list = []
        resolved = []
        for asset, agreement, winners in sorted(chosen, key=lambda item: (item[0], item[1])):
            brief = package_brief(agreement, winners, required)
            resolved.append({'asset': asset, **brief})
            found.extend(_ordered_winners(winners, required))

        chosen_assets = {asset for asset, _, _ in chosen}
        complete_candidates = [
            brief
            for report in asset_reports
            if report['asset'] in chosen_assets
            for brief in report['packages']
            if brief['complete']
        ]
        conflict = _conflict_detail(complete_candidates) if len(complete_candidates) > 1 else {
            'conflicting_families': [], 'conflict_quotes': {}, 'attribution_conflict': False,
        }
        found = tuple(_scaled(match) for match in found[:limit])
        decision = {
            'status': 'direct-answer',
            'requested_agreement': requested_agreement,
            'resolved_agreement': requested_agreement,
            'required_families': list(required),
            'resolved': resolved,
            'assets': asset_reports,
            **conflict,
            'contract_number_required': False,
        }
        return ContractResolution(found, dict(holds), ('single-licence-scope',), decision)

    # --- No contract number: resolve per work, fail closed on ambiguity. ---
    blocked: list[tuple[str, list[dict]]] = []
    direct: list[tuple[str, str, dict]] = []
    incomplete_assets: list[str] = []
    for report in asset_reports:
        asset = report['asset']
        complete = [brief for brief in report['packages'] if brief['complete']]
        if len(complete) >= 2:
            blocked.append((asset, complete))
        elif len(complete) == 1:
            agreement = complete[0]['agreement']
            direct.append((asset, agreement, assets[asset][agreement]))
        else:
            incomplete_assets.append(asset)

    if blocked:
        conflicts = []
        attribution_conflict = False
        for asset, complete in blocked:
            detail = _conflict_detail(complete)
            attribution_conflict = attribution_conflict or detail['attribution_conflict']
            conflicts.append({'asset': asset, 'candidates': complete, **detail})
        candidate_count = sum(len(complete) for _, complete in blocked)
        holds['ambiguous-agreement'] += candidate_count
        decision = {
            'status': 'contract-number-required',
            'reason': 'multiple-complete-contracts',
            'required_families': list(required),
            'blocked_assets': [asset for asset, _ in blocked],
            'conflicts': conflicts,
            'attribution_conflict': attribution_conflict,
            'assets': asset_reports,
            'contract_number_required': True,
        }
        return ContractResolution((), dict(holds), ('ask-for-agreement-reference',), decision)

    if incomplete_assets or not direct:
        holds['contract-evidence-incomplete'] += max(1, len(incomplete_assets))
        decision = {
            'status': 'contract-evidence-incomplete',
            'reason': 'no-single-complete-signed-contract',
            'required_families': list(required),
            'incomplete_assets': incomplete_assets,
            'assets': asset_reports,
            'contract_number_required': False,
        }
        return ContractResolution((), dict(holds), ('contract-evidence-incomplete',), decision)

    found = []
    resolved = []
    for asset, agreement, winners in direct:
        resolved.append({'asset': asset, **package_brief(agreement, winners, required)})
        found.extend(_ordered_winners(winners, required))
    found = tuple(_scaled(match) for match in found[:limit])
    decision = {
        'status': 'direct-answer',
        'required_families': list(required),
        'resolved': resolved,
        'assets': asset_reports,
        'attribution_conflict': False,
        'conflicting_families': [],
        'conflict_quotes': {},
        'contract_number_required': False,
    }
    return ContractResolution(found, dict(holds), ('single-licence-scope',), decision)
