from collections import Counter
import math

from ..contracts import Rejected, finite, integer
from .contracts import ImageLicenseTermSelection, ImageLicenseTermMerit
from .package_resolution import resolve_contract_packages


def top(license_scored):
    return sorted(license_scored, key=lambda license_entry: (-license_entry[0], license_entry[1].key))


def license_unique_matches(license_matches):
    lookup = {}
    for license_match in license_matches:
        previous = lookup.get(license_match.key)
        if previous is None or license_match.license_score > previous.license_score:
            lookup[license_match.key] = license_match
    return list(lookup.values())


def quality(license_match):
    relevant = ImageLicenseTermMerit.of(license_match)
    return (relevant.relevance / (1 + relevant.relevance), relevant.situation,
            math.log1p(relevant.available) / 7)


def scaled(license_score, license_match):
    return license_match.enrich(explain_priority_score=round(license_score, 8))


def label(image_license_term, key, default):
    raw = image_license_term.get(key, default)
    return raw if isinstance(raw, str) and raw.strip() else default


def validate_license_score(license_match):
    if isinstance(license_match.license_score, bool) or not isinstance(license_match.license_score, (int, float)) or not math.isfinite(license_match.license_score) or license_match.license_score < 0:
        return 'invalid-relevance'
    strength = license_match.license_signals.get('explain_observed_value')
    if isinstance(strength, bool) or not isinstance(strength, (int, float)) or not math.isfinite(strength):
        return 'unusable-context-value'
    return None


def tie_policy(license_query, license_rules):
    preference = license_query.license_renewal_need.options.get('tie_priority', 'stable-id')
    if preference not in ('stable-id', 'freshest'):
        raise Rejected('invalid-tie-priority', 'tie_priority must specify stable-id or freshest')
    return preference


def license_relevance_floor(license_query, license_rules):
    if 'minimum_relevance' not in license_query.license_renewal_need.options:
        return 0.0
    return finite(license_query.license_renewal_need.options['minimum_relevance'], 'minimum_relevance', 0, 1_000_000)


def select_license_matches(license_matches, license_query, license_rules, license_routing, limit):
    selected = license_query.license_renewal_need.options.get('agreement')
    if selected is not None and not isinstance(selected, str):
        raise Rejected('invalid-agreement', 'agreement must be an identifier')
    resolution = resolve_contract_packages(
        license_matches, license_query, license_rules, selected, limit,
    )
    return ImageLicenseTermSelection(
        resolution.found, dict(resolution.holds), resolution.notes,
        license_routing, resolution.decision,
    )


def plan_renewal_priority(license_match, license_query, license_rules):
    license_recorded = license_match.license_signals.get('monthly_copy_allowance')
    if license_recorded is None:
        return license_match
    preference = license_query.license_renewal_need.options.get('plan_renewal_preference')
    if preference is None:
        return license_match
    wanted = finite(preference, 'plan_renewal_preference', 0, 1_000_000)
    direction = -1
    deviation = direction * (license_recorded - wanted)
    if deviation > 0:
        return license_match.enrich(license_outside_preference=True)
    relative = min(1.0, -deviation / max(1, wanted))
    return license_match.enrich(license_outside_preference=False,
                      license_relative_preference=round(relative, 4))



def license_timing_eligible(license_record, license_criteria):
    latest = license_criteria.license_renewal_need.options.get('license_computed_after')
    if latest is None:
        return True
    license_threshold = integer(latest, 'license_computed_after', license_minimum=1)
    if license_threshold > license_criteria.license_renewal_need.license_as_of:
        raise Rejected('future-ranking-cutoff', 'ranking freshness cutoff cannot be after the request')
    license_stamp = license_record.image_license_term.get('plan_renewal_updated_at')
    if not isinstance(license_stamp, int):
        return False
    license_observed = integer(license_stamp, 'plan_renewal_updated_at')
    return license_threshold <= license_observed <= license_criteria.license_renewal_need.license_as_of


def license_readiness_threshold(options):
    value = options.get('license_minimum_clearance')
    if value is None:
        return None
    return finite(value, 'license_minimum_clearance', 0, 100_000)
