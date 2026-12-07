import type {BcaDirectoryHistory, FormalFollowupPage, FormalLeadAdmission, FormalLeadDto, FusionPage, FusionRow, FusionScore} from './contracts.ts';
import {point, type Coordinates} from './place-map.ts';

export const fusionStatusLabels = {
  single_source: '单来源候选',
  pending_match: '待匹配',
  consistent: '多来源一致',
  conflict: '存在冲突',
  unconfirmed: '无法确认',
} as const;

export const precisionLabels: Record<string, string> = {
  verified_location: '已核实经营场所',
  source_coordinates: '来源地图坐标',
  estimated: '地址估计坐标',
  registered_address: '登记地址',
  unknown: '尚未定位',
};

const record = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value);
const string = (value: unknown): value is string => typeof value === 'string';
const nullableString = (value: unknown): value is string|null => value === null || string(value);
const strings = (value: unknown): value is string[] => Array.isArray(value) && value.every(string);
const boundedNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100;
const offset = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
const pagination = (value: Record<string, unknown>) => (value.next_offset === null || offset(value.next_offset))
  && (value.total === null || offset(value.total)) && typeof value.partial === 'boolean';

export function locationCoordinates(location: {longitude: number|null; latitude: number|null}): Coordinates|null {
  return point({geometry: {type: 'Point', coordinates: [location.longitude, location.latitude]}});
}

function validScore(value: unknown): value is FusionScore {
  return record(value) && boundedNumber(value.score) && boundedNumber(value.maximum) && value.score <= value.maximum
    && string(value.ruleset) && Array.isArray(value.dimensions)
    && value.dimensions.every(dim => record(dim) && string(dim.key) && string(dim.state) && boundedNumber(dim.maximum)
      && (dim.points === null || boundedNumber(dim.points) && dim.points <= dim.maximum));
}

function validBcaHistory(value: unknown): value is BcaDirectoryHistory {
  return record(value) && value.kind === 'historical_registration' && value.version_binding === 'catalogue_date_unpinned'
    && value.current_eligibility_attested === false && value.business_activity_attested === false
    && string(value.catalogue_through) && string(value.source_url) && string(value.licence_url)
    && typeof value.partial === 'boolean' && Array.isArray(value.observations) && value.observations.length <= 20
    && value.observations.every(item => record(item) && string(item.id) && string(item.accessed_at)
      && typeof item.descriptor_projection_verified === 'boolean' && typeof item.possibly_truncated === 'boolean'
      && Array.isArray(item.entries) && item.entries.length <= 10 && item.entries.every(entry =>
        record(entry) && string(entry.workhead) && string(entry.grade) && string(entry.expiry_date)));
}

export function isFusionRow(value: unknown): value is FusionRow {
  return record(value) && string(value.id) && string(value.name) && string(value.country_code)
    && nullableString(value.region) && nullableString(value.enterprise_id) && nullableString(value.candidate_id)
    && strings(value.industries) && strings(value.products) && string(value.status)
    && Object.hasOwnProperty.call(fusionStatusLabels, value.status)
    && string(value.review_status) && typeof value.can_admit === 'boolean' && nullableString(value.website)
    && (value.bca_history === undefined || validBcaHistory(value.bca_history))
    && (value.registry_suggestions === undefined || Array.isArray(value.registry_suggestions)
      && value.registry_suggestions.length <= 20 && value.registry_suggestions.every(suggestion => record(suggestion)
        && string(suggestion.candidate_id) && string(suggestion.name) && typeof suggestion.can_review === 'boolean'
        && ['conflict','high_confidence_candidate','needs_review'].some(level => level === suggestion.level)))
    && validScore(value.value) && validScore(value.confidence)
    && Array.isArray(value.locations) && value.locations.every(location =>
      record(location) && string(location.id) && string(location.name) && nullableString(location.region)
      && string(location.precision) && string(location.provider) && string(location.attribution) && nullableString(location.source_url)
      && (location.latitude === null && location.longitude === null ||
        typeof location.latitude === 'number' && typeof location.longitude === 'number'
        && locationCoordinates({latitude: location.latitude, longitude: location.longitude}) !== null))
    && Array.isArray(value.source_observations) && value.source_observations.every(row =>
      record(row) && string(row.provider) && string(row.id) && nullableString(row.version) && string(row.attribution)
      && (row.coincident_unreviewed === undefined || row.coincident_unreviewed === true));
}

export function isFusionPage(value: unknown): value is FusionPage {
  return record(value) && pagination(value) && Array.isArray(value.items) && value.items.every(isFusionRow)
    && record(value.providers) && string(value.providers.registry) && string(value.providers.map)
    && string(value.providers.website) && string(value.ruleset);
}

export function isFormalLead(value: unknown): value is FormalLeadDto {
  return record(value) && string(value.id) && string(value.enterprise_id) && string(value.country_code)
    && nullableString(value.name) && string(value.state) && typeof value.crm_eligible === 'boolean'
    && (string(value.revision) || offset(value.revision)) && string(value.admitted_at)
    && (value.follow_up_stage==null || followupStage(value.follow_up_stage))
    && (value.follow_up_priority==null || followupPriority(value.follow_up_priority));
}

function followupStage(value:unknown) {
  return typeof value==='string' && ['new','contacted','qualifying','waiting','closed'].includes(value);
}

function followupPriority(value:unknown) {
  return typeof value==='string' && ['low','normal','high'].includes(value);
}

function followupDate(value:unknown) {
  return value===null || typeof value==='string' && /^\d{4}-\d{2}-\d{2}$/.test(value);
}

export function isFormalFollowupPage(value:unknown):value is FormalFollowupPage {
  return record(value) && string(value.lead_id) && typeof value.revision==='string' && /^[a-f0-9]{64}$/.test(value.revision)
    && typeof value.writable==='boolean' && followupStage(value.stage) && followupPriority(value.priority)
    && followupDate(value.next_followup_on) && (value.next_offset===null || offset(value.next_offset))
    && Array.isArray(value.items) && value.items.every(item=>record(item) && string(item.id) && string(item.recorded_at)
       && followupStage(item.stage) && followupPriority(item.priority) && followupDate(item.next_followup_on)
       && typeof item.outcome==='string' && ['internal_review','contact_made','no_reply','meeting','qualified','closed'].includes(item.outcome));
}

export function isFormalLeadPage(value: unknown) {
  return record(value) && pagination(value) && Array.isArray(value.items) && value.items.every(isFormalLead);
}

export function isFormalAdmission(value: unknown): value is FormalLeadAdmission {
  return record(value) && typeof value.eligible === 'boolean' && nullableString(value.lead_id)
    && nullableString(value.blocked_reason) && (string(value.revision) || offset(value.revision));
}
