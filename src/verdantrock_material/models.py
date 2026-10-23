"""Bounded material DTOs. Record IDs, revisions, snapshots and receipts are server owned."""
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Text=Annotated[str,Field(min_length=1,max_length=300)]
Notes=Annotated[str,Field(max_length=5000)]
Amount=Annotated[Decimal,Field(ge=0,le=Decimal('1000000000000'),max_digits=20,decimal_places=6,allow_inf_nan=False)]
Value=Annotated[Decimal,Field(ge=Decimal('-1000000000000'),le=Decimal('1000000000000'),max_digits=20,decimal_places=6,allow_inf_nan=False)]
Status=Literal['planned','active','completed','on_hold','cancelled']

class Dto(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)

class ProductWrite(Dto):
    name:Text
    category:Text
    owner_id:UUID
    description:Notes=''
    status:Literal['active','inactive','archived']='active'
    stage:Text='research'
    version_label:Text='v1'

class Schedule(Dto):
    start_date:date | None=None
    due_date:date | None=None
    progress:int=Field(default=0,ge=0,le=100)
    status:Status='planned'
    @model_validator(mode='after')
    def coherent_schedule(self):
        if self.start_date and self.due_date and self.due_date<self.start_date:raise ValueError('date_order_invalid')
        if self.status=='completed' and self.progress!=100:raise ValueError('completed_progress_required')
        if self.status=='planned' and self.progress!=0:raise ValueError('planned_progress_invalid')
        return self

class ProjectWrite(Schedule):
    name:Text
    product_id:UUID
    owner_id:UUID
    description:Notes=''
    stage:Text='research'
    version_label:Text='v1'

class Metric(Dto):
    code:str=Field(min_length=1,max_length=80,pattern=r'^[A-Za-z][A-Za-z0-9_-]*$')
    name:Text
    unit:Text
    method:Text
    standard_version:Text
    conditions:str=Field(min_length=1,max_length=2000)

class TemplateWrite(Dto):
    name:Text
    product_id:UUID
    metrics:list[Metric]=Field(min_length=1,max_length=100)
    description:Notes=''
    @model_validator(mode='after')
    def distinct_metrics(self):
        if len({m.code for m in self.metrics})!=len(self.metrics):raise ValueError('metric_code_duplicate')
        return self

class Component(Dto):
    name:Text
    amount:Amount
    unit:Text

class FormulaWrite(Dto):
    name:Text
    product_id:UUID
    version_label:Text
    components:list[Component]=Field(min_length=1,max_length=100)
    notes:Notes=''

class Measurement(Dto):
    code:str=Field(min_length=1,max_length=80,pattern=r'^[A-Za-z][A-Za-z0-9_-]*$')
    value:Value
    unit:Text
    method:Text
    standard_version:Text
    conditions:str=Field(min_length=1,max_length=2000)

class TrialWrite(Dto):
    name:Text
    batch_id:Text
    product_id:UUID
    project_id:UUID
    owner_id:UUID
    template_id:UUID
    formula_id:UUID
    tested_at:AwareDatetime
    measurements:list[Measurement]=Field(min_length=1,max_length=100)
    notes:Notes=''

class FolderWrite(Dto):
    name:Text
    product_id:UUID
    project_id:UUID | None=None
    parent_id:UUID | None=None

class PlanTask(Schedule):
    name:Text
    owner_id:UUID
    start_date:date
    due_date:date
    milestone:str=Field(default='',max_length=300)

class PlanWrite(Schedule):
    name:Text
    product_id:UUID
    project_id:UUID
    owner_id:UUID
    start_date:date
    due_date:date
    milestone:str=Field(default='',max_length=300)
    tasks:list[PlanTask]=Field(default_factory=list,max_length=100)

class ResultWrite(Dto):
    name:Text
    product_id:UUID
    project_id:UUID
    trial_ids:list[UUID]=Field(min_length=1,max_length=100)
    file_ids:list[UUID]=Field(default_factory=list,max_length=100)
    comparison_requested:bool=False
    notes:Notes=''

class FileMetadataWrite(Dto):
    name:Text
    product_id:UUID
    project_id:UUID | None=None
    folder_id:UUID | None=None
    trial_id:UUID | None=None
    result_id:UUID | None=None
    classification:Text='document'
    description:Notes=''

class FileUpload(FileMetadataWrite):
    content_base64:str=Field(min_length=1,max_length=6990508)
    size:int=Field(ge=1,le=5*1024*1024)
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')

MODELS={'product':ProductWrite,'project':ProjectWrite,'template':TemplateWrite,'formula':FormulaWrite,'trial':TrialWrite,'folder':FolderWrite,'plan':PlanWrite,'result':ResultWrite,'file':FileMetadataWrite}
