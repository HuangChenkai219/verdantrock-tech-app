"""Opt-in trial path: HTTP entity budgets, no native remote filesystem access."""

class TrialError(ValueError):
    def __init__(self,code):
        allowed={'worker_execution_required','request_limit','duration_limit','byte_limit','decode_limit','scan_limit','place_limit','sample_limit',
            'campaign_exists','authority_mismatch','approval_required','approval_expired','scope_changed',
            'needs_reconciliation','execution_claimed','phase_conflict','url_denied','http_error','response_format',
            'range_invalid','asset_changed','source_version_changed','schema_incompatible','admission_required',
            'rights_denied','source_not_ready','network_prohibited','configuration_error','daily_quota',
            'io_error','row_group_too_large','output_exists','byte_metric_unapproved',
            'metadata_reception_unapproved','metadata_limit','unsafe_metadata'}
        self.code=code if code in allowed else 'configuration_error'
        super().__init__(self.code)
