from typing import Generic, TypeVar, Optional, Union, List, Dict, Literal
from pydantic import BaseModel

T=TypeVar('T')
class Meta(BaseModel):
    request_id:str
    dataset_version:str
    available:bool
    filters:dict
    total:Optional[int]=None
    page:Optional[int]=None
    page_size:Optional[int]=None
    sort:Optional[str]=None
    has_next:Optional[bool]=None
    case_count:Optional[int]=None
    category_total:Optional[int]=None
    note:Optional[str]=None
    unit:Optional[str]=None
    ordering:Optional[str]=None

class Result(BaseModel,Generic[T]):
    meta:Meta
    data:T

class Summary(BaseModel):
    snapshot_modified_utc:str
    items:int
    documents:int
    events:int
    categories:Dict[str,int]

class Health(BaseModel):
    status:str

class Item(BaseModel):
    case_id:str
    doc:str
    item:str
    company:Optional[str]
    vendor:Optional[str]
    vendor_name:Optional[str]
    doc_type:Optional[str]
    doc_category:Optional[str]
    item_type:str
    category:str
    gr_required:Optional[bool]
    gr_based:Optional[bool]
    area:Optional[str]
    subarea:Optional[str]
    classification:Optional[str]
    source:Optional[str]
    event_count:int
    has_ses:bool
    is_service:bool
    simple:bool
    early:bool
    gr:Optional[str]
    ir:Optional[str]
    cl:Optional[str]

class Event(BaseModel):
    case_id:str
    seq:int
    ts:str
    activity:str
    amount_raw:Optional[str]
    resource:Optional[str]
    user_id:Optional[str]
    tied:bool

class Document(BaseModel):
    doc:str
    lines:int
    service:int
    ses:int
    simple:int
    early:int

class Node(BaseModel):
    activity:str
    event_count:int
    case_count:int
    start_count:int
    end_count:int

class Edge(BaseModel):
    a:str
    b:str
    case_count:int
    tie_count:int
    self_loop_count:int

class StrictEdge(Edge):
    link_basis:Literal['possible_adjacency']
    possible_pair_count:int

class LogEdge(Edge):
    link_basis:Literal['log_sequence']
    transition_count:int

class Graph(BaseModel):
    nodes:List[Node]
    edges:List[Union[StrictEdge,LogEdge]]

class Rank(BaseModel):
    rank:int
    tie_size:int
    count:int

class Variants(BaseModel):
    count:int
    fixed5:int
    including_ties:int
    effective:int
    ranks:List[Rank]

class Stats(BaseModel):
    n:int
    mean:float
    p50:float
    p90:float
    p95:float
    negative_count:int
    min:float

class Quality(BaseModel):
    simple:int
    excluded:int
    no_clear:int
    service:int
    ses:int
    service_with_ses:int
    simple_service_with_ses:int

class Cycles(BaseModel):
    quality:Quality
    cohorts:Dict[str,Dict[str,Stats]]

class Early(BaseModel):
    case_id:str
    gr:str
    ir:str
    clear:str
    clear_before_ir:bool
    clear_before_gr:bool

