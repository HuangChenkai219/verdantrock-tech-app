"""Explicit collection profiles. A profile alone grants no execution or data access."""
from pathlib import Path
from typing import Literal

from pydantic import Field
import yaml

from ..models import SafeModel
from .collection_plan import load_catalog

CONFIG=Path(__file__).resolve().parents[4]/'config'
REGISTRATION_DATE_TYPES = ('Date (YYYY-MM-DD)', 'Text')


class SchemaProfile(SafeModel):
    registration_date_type: Literal['Date (YYYY-MM-DD)','Text','discover_documented']

    @property
    def registration_date_types(self):
        if self.registration_date_type == 'discover_documented':
            return REGISTRATION_DATE_TYPES
        return (self.registration_date_type,)


class AdmissionProfiles(SafeModel):
    schema_version: Literal[1]
    datasets: dict[str,SchemaProfile] = Field(min_length=1,max_length=27)


def profiles(directory=CONFIG):
    value=AdmissionProfiles.model_validate(yaml.safe_load((directory/'acra_automation_admission.yaml').read_text(encoding='utf-8')))
    catalogue=load_catalog(directory).datasets
    if set(value.datasets)-{row.dataset_id for row in catalogue}:
        raise ValueError('unknown_acra_admission_dataset')
    return {row.dataset_id:(row,value.datasets[row.dataset_id]) for row in catalogue if row.dataset_id in value.datasets}
