"""Single Owner administrative lifecycle in the original management transaction."""
from datetime import datetime

from pydantic import ValidationError

from ..api.auth import ApiError
from ..lead_collection.contracts import fingerprint
from .standing_contracts import (
    DigestRef, EvidenceWrite, GrantApproval, GrantDraft, GrantHistory, GrantRevision, GrantTerms, ReasonedTransition,
    RightsEvidence, SyntheticManifest,
)

SCHEMA = 'standing_source_authorization.v1'
DECISION = 'standing_collection'
KINDS = {'grant': 'standing_grant', 'evidence': 'standing_rights'}
TRANSITIONS = {
    'submit': ({'Draft'}, 'Review', DigestRef),
    'supplement': ({'Draft', 'Review'}, 'Draft', GrantRevision),
    'approve': ({'Review'}, 'Approved', GrantApproval),
    'activate': ({'Approved'}, 'Active', DigestRef),
    'pause': ({'Active'}, 'Paused', ReasonedTransition),
    'resume': ({'Paused'}, 'Active', DigestRef),
    'revoke': ({'Draft', 'Review', 'Approved', 'Active', 'Paused', 'Expired'}, 'Revoked', ReasonedTransition),
    'renew': ({'Active', 'Paused', 'Expired'}, 'Draft', GrantRevision),
}


def _parse(model, payload):
    try:
        return model.model_validate(payload)
    except ValidationError:
        raise ApiError('standing_invalid_input', 422) from None


def _within_scope(request, ceiling):
    return all(key in ceiling and set(values) <= set(ceiling[key]) for key, values in request.items())


def _retention_permitted(request, ceiling):
    return (request.days <= ceiling.days
            and (not ceiling.deletion_required or request.deletion_required)
            and (not ceiling.attribution_required or request.attribution_required))


def _profile_permitted(request, ceiling):
    requested, allowed = request.model_dump(), ceiling.model_dump()
    return requested.keys() == allowed.keys() and all(
        set(value) <= set(allowed[key]) if isinstance(value, list) else value == allowed[key]
        for key, value in requested.items())


class StandingManagement:
    def __init__(self, runtime, manifests):
        self.runtime = runtime
        self.service = runtime.service
        self.manifests = {}
        for value in manifests:
            manifest = SyntheticManifest.model_validate(value)
            key = (manifest.provider, manifest.product, manifest.dataset)
            if key in self.manifests:
                raise ValueError('duplicate_standing_manifest')
            self.manifests[key] = manifest
        self.service.install_standing_revision_guards()

    @staticmethod
    def _owner_scope(actor, regions):
        # D22 v1 is SG-scoped. An expanded M3 employee role cannot expand it.
        if not set(regions) <= {'SG'} & set(actor.countries):
            raise ApiError('standing_owner_scope', 403)

    def _head(self, con, actor, kind, identity):
        head = self.service.get(str(identity), con=con)
        if head['kind'] != KINDS[kind] or head['owner'] != actor.employee_id:
            raise ApiError('not_found', 404)
        return head

    def _verify_snapshot(self, row):
        value = dict(row['value'])
        stored = value.pop('sha256', None)
        if value.get('synthetic') is not True or fingerprint(value) != stored:
            raise ApiError('standing_snapshot_integrity', 409)
        return row['value']

    def _snapshot(self, con, head, revision=None):
        natural = f"{head['id']}:{head['revision'] if revision is None else revision}"
        row = con.execute('SELECT * FROM objects WHERE kind=? AND natural_key=?',
                          (head['kind']+'_revision', natural)).fetchone()
        return self._verify_snapshot(self.service._row(row))

    def _expect(self, con, head, reference):
        if reference.revision != head['revision']:
            raise ApiError('revision_conflict', 409)
        snapshot = self._snapshot(con, head)
        if snapshot['sha256'] != reference.sha256:
            raise ApiError('standing_subject_changed', 409)
        return snapshot

    def _append(self, con, actor, kind, content, head=None):
        if head is None:
            natural = fingerprint({'source':content['source']}) if kind=='evidence' else None
            head = self.service._insert(con, KINDS[kind], actor.employee_id, {'schema':SCHEMA}, natural)
        else:
            head = self.service._update(con, head, head['value'])
        value = dict(content, id=head['id'], revision=head['revision'], schema=SCHEMA,
                     transition_at=self.runtime.clock().isoformat(), synthetic=True,
                     executable=False, real_network_enabled=False, worker_execution_ref=None)
        value['sha256'] = fingerprint(value)
        self.service._insert(con, head['kind']+'_revision', actor.employee_id,
                             value, f"{head['id']}:{head['revision']}")
        return value

    @staticmethod
    def _status(snapshot, now):
        if snapshot['status'] != 'Revoked' and now >= _parse_time(snapshot['terms']['valid_until']):
            return 'Expired'
        return snapshot['status']

    def history(self, con, actor, payload):
        query = _parse(GrantHistory, payload)
        self._owner_scope(actor, {'SG': []})
        head = self._head(con, actor, query.kind, query.id)
        current = self._snapshot(con, head)
        limit = int(query.before_revision) if query.before_revision is not None else int(head['revision'])+1
        lower = max(0, limit-50)
        revisions = range(min(limit-1, int(head['revision'])), lower-1, -1)
        items = [self._snapshot(con, head, revision) for revision in revisions]
        status = self._status(current, self.runtime.clock()) if query.kind == 'grant' else None
        blocker = None
        if status in {'Approved', 'Active', 'Paused'}:
            try:
                self._activation_check(con, actor, current, _parse(GrantTerms, current['terms']))
            except ApiError as exc:
                blocker = exc.code
        return dict(items=items, current_revision=head['revision'], current_status=status,
                    activation_ready=status in {'Approved', 'Paused'} and blocker is None,
                    blocked_reason=blocker, executable=False,
                    before_revision=str(lower) if items and lower else None)

    def _manifest(self, evidence):
        rights = evidence.rights
        manifest = self.manifests.get((rights.provider_id, rights.product_id, rights.dataset_id))
        if manifest is None:
            raise ApiError('standing_provider_unreviewed', 403)
        if (evidence.manifest_version, evidence.price_version, evidence.credential_ref,
                evidence.document_sha256, rights.license_url) != (
                manifest.version, manifest.price_version, manifest.credential_ref,
                manifest.evidence_sha256, manifest.license_url):
            raise ApiError('standing_evidence_mismatch', 403)
        if (not _within_scope(evidence.regions, manifest.regions)
                or not _within_scope(evidence.uses, manifest.uses)
                or not set(rights.fields) <= set(manifest.fields)
                or not set(rights.countries) <= manifest.regions.keys()
                or not set(evidence.operations) <= set(manifest.operations)
                or not set(evidence.purposes) <= set(manifest.purposes)
                or not _retention_permitted(evidence.retention, manifest.retention)):
            raise ApiError('standing_rights_scope', 403)
        return manifest

    def _evidence(self, con, actor, payload):
        request = _parse(EvidenceWrite, payload)
        evidence = request.evidence
        self._owner_scope(actor, dict.fromkeys(evidence.rights.countries))
        manifest = self._manifest(evidence)
        head = None
        if request.previous:
            head = self._head(con, actor, 'evidence', request.previous.id)
            previous = self._expect(con, head, request.previous)
            if previous['source'] != [manifest.provider, manifest.product, manifest.dataset]:
                raise ApiError('standing_source_changed', 409)
            if previous['evidence']['evidence_version'] == evidence.evidence_version:
                raise ApiError('standing_evidence_version_required', 409)
        return self._append(con, actor, 'evidence',
            dict(source=[manifest.provider, manifest.product, manifest.dataset],
                 manifest_sha256=fingerprint(manifest.model_dump(mode='json')),
                 evidence=evidence.model_dump(mode='json')), head)

    def _scope(self, con, actor, terms, *, validate):
        self._owner_scope(actor, terms.regions)
        head = self._head(con, actor, 'evidence', terms.evidence.id)
        record = self._expect(con, head, terms.evidence)
        evidence = _parse(RightsEvidence, record['evidence'])
        manifest = self._manifest(evidence)
        manifest_sha = fingerprint(manifest.model_dump(mode='json'))
        if record['manifest_sha256'] != manifest_sha:
            raise ApiError('standing_manifest_changed', 409)
        if (not _within_scope(terms.regions, evidence.regions)
                or not _within_scope(terms.uses, evidence.uses)
                or not set(terms.fields) <= set(evidence.rights.fields)
                or not set(terms.operations) <= set(evidence.operations)
                or terms.purpose not in evidence.purposes
                or not _profile_permitted(terms.provider_scope, manifest.profile)
                or not _retention_permitted(terms.retention, evidence.retention)
                or not evidence.valid_from <= terms.valid_from < terms.valid_until <= evidence.valid_until):
            raise ApiError('standing_rights_scope', 403)
        if validate:
            now = self.runtime.clock()
            if not evidence.valid_from <= now < evidence.valid_until or evidence.rights.reviewed_at > now:
                raise ApiError('standing_evidence_inactive', 403)
            if evidence.external_review != 'verified_no_dual' or manifest.external_review != 'verified_no_dual':
                raise ApiError('standing_external_review_required', 403)
            self._publications(con, terms, manifest)
            for employee_id in terms.subjects.employees:
                employee = self.service.get(str(employee_id), con=con)
                value = employee['value']
                if (employee['kind'] != 'employee' or not value['enabled']
                        or value['role'] not in {'admin', 'researcher'}
                        or not terms.regions.keys() <= set(value['countries'])):
                    raise ApiError('standing_employee_scope', 403)
        return record['source'], manifest.version, manifest_sha

    def _publications(self, con, terms, manifest):
        covered = set()
        for ref in terms.publications:
            row = self.service.get(str(ref.id), con=con)
            snapshot = row['value'].get('snapshot') or {}
            spec = snapshot.get('worker_spec') or {}
            scope = spec.get('scope') or {}
            country, region = scope.get('country_code'), scope.get('region')
            if (row['kind'] != 'publication' or row['revision'] != ref.revision
                    or row['value'].get('status') != 'published'
                    or snapshot.get('real_network_enabled') is not False
                    or spec.get('provider') != manifest.provider or spec.get('handler') != 'offline_fixture'
                    or region not in terms.regions.get(country, []) or terms.purpose not in scope.get('purposes', [])):
                raise ApiError('standing_publication_changed', 409)
            tasks = (snapshot.get('compilation') or {}).get('snapshot', {}).get('tasks', [])
            matching = [task for task in tasks if task.get('provider') == manifest.provider]
            if (len(matching) != 1 or matching[0].get('source_policy_hash') != manifest.source_policy_sha256
                    or fingerprint(matching[0].get('source_policy')) != manifest.source_policy_sha256):
                raise ApiError('standing_source_policy_changed', 409)
            covered.add((country, region))
        if covered != {(country, region) for country, regions in terms.regions.items() for region in regions}:
            raise ApiError('standing_publication_scope', 403)

    def apply(self, con, actor, action, payload, operation_id):
        self._owner_scope(actor, {'SG': []})
        if action == 'standing_evidence':
            self.runtime.require_policy(actor, con=con)
            return self._evidence(con, actor, payload)
        if action == 'standing_draft':
            self.runtime.require_policy(actor, con=con)
            return self._draft(con, actor, _parse(GrantDraft, payload).terms)
        action = action.removeprefix('standing_')
        sources, target, model = TRANSITIONS[action]
        request = _parse(model, payload)
        head = self._head(con, actor, 'grant', request.id)
        previous = self._expect(con, head, request)
        terms = _parse(GrantTerms, previous['terms'])
        self._owner_scope(actor, terms.regions)
        now = self.runtime.clock()
        if self._status(previous, now) not in sources:
            raise ApiError('standing_invalid_transition', 409)
        if action in {'supplement', 'renew'}:
            self.runtime.require_policy(actor, con=con)
            if action == 'renew' and (request.terms.valid_until <= terms.valid_until or request.terms.valid_until <= now):
                raise ApiError('standing_renewal_required', 422)
            return self._draft(con, actor, request.terms, head=head, previous=previous, action=action)

        value = dict(previous, status=target, previous_sha256=previous['sha256'], transition=action)
        value.pop('sha256')
        value.pop('reason', None)
        if isinstance(request, ReasonedTransition):
            value['reason'] = request.reason
        if action in {'submit', 'approve'}:
            policy = self.runtime.require_policy(actor, con=con)
            if terms.valid_until > _parse_time(policy['value']['valid_until']):
                raise ApiError('standing_policy_window', 403)
            self._scope(con, actor, terms, validate=action != 'submit')
        if action == 'approve':
            if (str(request.policy_id), request.policy_revision) != (policy['id'], policy['revision']):
                raise ApiError('revision_conflict', 409)
            decision = self.service._insert(con, 'owner_decision', actor.employee_id,
                dict(action=DECISION, policy_id=policy['id'], policy_revision=policy['revision'],
                     owner_employee_id=actor.employee_id, subject_sha256=previous['sha256'],
                     subject_revision=previous['revision'], valid_until=terms.valid_until.isoformat(),
                     rights_evidence=terms.evidence.model_dump(mode='json'), reason=request.reason,
                     revoked=False, synthetic=True, executable=False), operation_id)
            value.update(owner_decision_id=decision['id'], owner_policy_revision=policy['revision'],
                         approved_subject_sha256=previous['sha256'], approved_subject_revision=previous['revision'])
        if action in {'activate', 'resume'}:
            self._activation_check(con, actor, previous, terms)
        return self._append(con, actor, 'grant', value, head)

    def _activation_check(self, con, actor, snapshot, terms):
        now = self.runtime.clock()
        if not terms.valid_from <= now < terms.valid_until:
            raise ApiError('standing_grant_inactive', 403)
        decision = self.runtime.require_decision(actor, snapshot['owner_decision_id'], DECISION,
            snapshot['approved_subject_sha256'], snapshot['approved_subject_revision'], con=con)
        if decision['value']['synthetic'] is not True:
            raise ApiError('standing_synthetic_required', 403)
        self._scope(con, actor, terms, validate=True)

    def _draft(self, con, actor, terms, *, head=None, previous=None, action='draft'):
        source, manifest_version, manifest_sha = self._scope(con, actor, terms, validate=False)
        if previous is not None and source != previous['source']:
            raise ApiError('standing_source_changed', 409)
        data = terms.model_dump(mode='json')
        # Lists in GrantTerms represent membership, never priority or execution order.
        scope_hash = fingerprint(dict(source=source, terms=_unordered(data), manifest=manifest_sha))
        other = con.execute("""SELECT 1 FROM objects WHERE kind='standing_grant_revision'
            AND json_extract(value,'$.scope_hash')=? AND json_extract(value,'$.id')!=? LIMIT 1""",
            (scope_hash, head['id'] if head else '')).fetchone()
        if other is not None:
            raise ApiError('standing_scope_already_recorded', 409)
        return self._append(con, actor, 'grant', dict(
            status='Draft', source=source, terms=data, provider_manifest_version=manifest_version,
            manifest_sha256=manifest_sha, scope_hash=scope_hash,
            previous_sha256=previous['sha256'] if previous else None, transition=action), head)


def _unordered(value):
    if isinstance(value, dict):
        return {key:_unordered(item) for key,item in value.items()}
    if isinstance(value, list):
        distinct = {fingerprint({'value':item}):item for item in map(_unordered, value)}
        return [distinct[key] for key in sorted(distinct)]
    return value


def _parse_time(value):
    # Persisted values originate in validated, timezone-aware D26.2 models.
    return datetime.fromisoformat(value)
