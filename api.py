from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import contracts as model
from datetime import datetime,timezone
import hashlib
import json,sqlite3,uuid
from contextlib import closing
from typing import Literal,Optional,List
from fastapi import FastAPI,Request,Query,HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse,Response
from starlette.exceptions import HTTPException as HTTPError
from pathlib import Path

ROOT=Path(__file__).resolve().parent
Category=Literal['3-way match, invoice before GR','3-way match, invoice after GR','Consignment','2-way match']
Policy=Literal['raw','exact']
Scope=Literal['all','ses','non_ses']
prefix='/api/v1'

def connect(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    db.execute('pragma query_only=on')
    return db

def make_app(path):
    app=FastAPI(title='ProcureFlow',version='1.0',description='只读。items 重复 category 取并集，其他参数不可重复。不同条件取交集。')
    with closing(connect(path)) as db:
        version,summary,graphs=db.execute('select * from snapshot').fetchone()
    modified=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()
    summary=json.loads(summary);summary["snapshot_modified_utc"]=modified;graphs=json.loads(graphs)
    def current():
        try:
            with closing(connect(path)) as db:
                return db.execute('select version from snapshot').fetchone()[0]==version
        except (sqlite3.Error,TypeError):
            return False
    def error(req,status,msg):
        codes={422:'INVALID_ARGUMENT',404:'NOT_FOUND',405:'METHOD_NOT_ALLOWED',503:'SNAPSHOT_CHANGED'}
        return JSONResponse({'error':dict(code=codes.get(status,'INTERNAL_ERROR'),message=msg,details={},trace_id=req.state.id)},status_code=status,headers={'Allow':'GET, HEAD'} if status==405 else {})
    @app.exception_handler(HTTPError)
    async def http_error(req,exc):
        return error(req,exc.status_code,exc.detail if exc.status_code==422 else '资源不存在或请求不可用')
    @app.exception_handler(RequestValidationError)
    async def invalid(req,exc):
        problem=exc.errors()[0]
        return error(req,422,str(problem['loc'][-1])+' 参数格式或范围错误 '+problem['type'])
    @app.middleware('http')
    async def guard(req,call_next):
        req.state.id=uuid.uuid4().hex
        if req.method=='HEAD':
            req.scope['method']='GET'
            head=True
        else:head=False
        try:
            if req.url.path.startswith(prefix) and not current():
                response=error(req,503,'快照已更新或不可用，请重启服务')
            else:
                response=await call_next(req)
                if req.url.path.startswith(prefix) and not current():response=error(req,503,"快照已更新，请重启服务")
        except Exception:
            return error(req,500,'服务暂不可用')
        response.headers['X-Dataset-Version']=version
        response.headers['Cache-Control']='no-store'
        if req.url.path.startswith(prefix) and response.status_code==200 and req.method=='GET':
            token=hashlib.sha256(('v1.1|'+version+'|'+modified+'|'+req.url.path+'?'+req.url.query).encode()).hexdigest()
            tag='W/"'+token+'"'
            response.headers['ETag']=tag
            response.headers['Cache-Control']='private, no-cache'
            matches=[v.strip().removeprefix('W/') for v in req.headers.get('if-none-match','').split(',')]
            if '*' in matches or tag[2:] in matches:
                return Response(status_code=304,headers={k:response.headers[k] for k in ('ETag','Cache-Control','X-Dataset-Version')})
        if head:return Response(status_code=response.status_code,headers=dict(response.headers))
        return response

    def reply(req,data,available=True,**extra):
        return {'meta':dict(request_id=req.state.id,dataset_version=version,available=available,
                            filters=req.state.filters,**extra),'data':data}
    def check(req):
        fields=req.scope['route'].dependant.query_params
        names={f.name for f in fields}
        req.state.filters={f.name:f.default for f in fields if not f.required and f.default is not None}
        req.state.filters.update(req.query_params)
        for key in req.query_params:
            if key not in names or (len(req.query_params.getlist(key))>1 and not(key=='category' and req.url.path==prefix+'/items')):
                raise HTTPException(422, key[:64]+(' 未知参数' if key not in names else ' 参数不可重复'))
    def query(sql,args=()):
        with closing(connect(path)) as db:
            if db.execute('select version from snapshot').fetchone()[0]!=version:raise HTTPException(503)
            return [dict(r) for r in db.execute(sql,args)]
    def page_data(req,table,where,args,page,size,sort,order):
        key='case_id' if table=='items' else 'doc'
        total=query('select count(*) n from '+table+where,args)[0]['n'] if where else summary[table]
        rows=query(f'select * from {table}{where} order by {sort} {order},{key} limit ? offset ?',args+[size,(page-1)*size])
        return reply(req,rows,total=total,page=page,page_size=size,sort=sort+':'+order,has_next=page*size<total)
    @app.get(prefix+'/meta',response_model=model.Result[model.Summary],response_model_exclude_unset=True)
    def meta(request:Request):
        check(request);return reply(request,summary)
    @app.get(prefix+'/health',response_model=model.Result[model.Health],response_model_exclude_unset=True)
    def health(request:Request):
        check(request);query('select 1');return reply(request,{'status':'ok'})
    @app.get(prefix+'/items',response_model=model.Result[List[model.Item]],response_model_exclude_unset=True)
    def items(request:Request,page:int=Query(1,ge=1,le=10000000),page_size:int=Query(50,ge=1,le=100),
              sort:Literal['case_id','doc','item','category','vendor','company','event_count']='case_id',
              order:Literal['asc','desc']='asc',category:Optional[List[Category]]=Query(None),
              q:Optional[str]=Query(None,min_length=1,max_length=100),company:Optional[str]=None,
              vendor:Optional[str]=None,source:Optional[str]=None,doc_type:Optional[str]=None,
              is_service:Optional[bool]=None,has_ses:Optional[bool]=None,item_type:Optional[str]=None):
        check(request)
        args=[];pred=[]
        for key,value in dict(company=company,vendor=vendor,source=source,doc_type=doc_type,is_service=is_service,has_ses=has_ses,item_type=item_type).items():
            if value is not None:pred.append(key+'=?');args.append(value)
        if category:
            pred.append('category in ('+','.join('?'*len(category))+')');args.extend(category)
        if q:
            pred.append('(instr(case_id,?)=1 or instr(doc,?)=1 or instr(item,?)=1)');args.extend([q]*3)
        result=page_data(request,'items',' where '+' and '.join(pred) if pred else '',args,page,page_size,sort,order)
        if category:result['meta']['filters']['category']=category
        return result
    @app.get(prefix+'/items/{case_id}',response_model=model.Result[model.Item],response_model_exclude_unset=True)
    def detail(case_id:str,request:Request):
        check(request);r=query('select * from items where case_id=?',(case_id,))
        if not r:raise HTTPException(404)
        return reply(request,r[0])
    @app.get(prefix+'/items/{case_id}/events',response_model=model.Result[List[model.Event]],response_model_exclude_unset=True)
    def timeline(case_id:str,request:Request):
        check(request)
        r=query('select *,count(*) over(partition by ts)>1 tied from events where case_id=? order by seq',(case_id,))
        if not r:raise HTTPException(404)
        return reply(request,r,total=len(r),ordering='seq，同刻不推断先后')
    @app.get(prefix+'/documents',response_model=model.Result[List[model.Document]],response_model_exclude_unset=True)
    def docs(request:Request,page:int=Query(1,ge=1,le=10000000),page_size:int=Query(50,ge=1,le=100),
             sort:Literal['doc','lines','service','ses','simple','early']='doc',order:Literal['asc','desc']='asc'):
        check(request);return page_data(request,'documents','',[],page,page_size,sort,order)
    @app.get(prefix+'/documents/{doc}',response_model=model.Result[List[model.Item]],response_model_exclude_unset=True)
    def document(doc:str,request:Request):
        check(request);r=query('select * from items where doc=? order by item',(doc,))
        if not r:raise HTTPException(404)
        return reply(request,r,total=len(r))
    @app.get(prefix+'/dfg',response_model=model.Result[model.Graph],response_model_exclude_unset=True)
    def graph(request:Request,category:Category,policy:Policy='raw',time_mode:Literal['seq','strict']='seq',
              scope:Scope='all',min_support:int=Query(0,ge=0)):
        check(request);d=graphs[category]
        g=(d['graphs'] if scope=='all' else d['split'][scope])[policy+str(int(time_mode=='strict'))]
        n=d['quality']['ses']
        count={'all':d['cases'],'ses':n,'non_ses':d['cases']-n}[scope]
        nodes=[dict(activity=a,event_count=e,case_count=c,start_count=s,end_count=t) for a,(e,c,s,t) in g['nodes'].items()]
        edges=[dict(x,link_basis='possible_adjacency' if time_mode=='strict' else 'log_sequence') for x in g['edges'] if x['case_count']>=min_support]
        return reply(request,dict(nodes=nodes,edges=edges),bool(count),case_count=count,category_total=d['cases'])
    @app.get(prefix+'/variants',response_model=model.Result[model.Variants],response_model_exclude_unset=True)
    def variants(request:Request,category:Category,policy:Policy='raw',definition:Literal['raw','block','flat']='raw'):
        check(request);d=graphs[category];v=d['definitions'][policy][definition]
        return reply(request,dict(v,ranks=[dict(rank=a,tie_size=b,count=c) for a,b,c in v['ranks']]),case_count=d['cases'])
    @app.get(prefix+'/cycles',response_model=model.Result[model.Cycles],response_model_exclude_unset=True)
    def cycles(request:Request,category:Category,cohort:Scope='all'):
        check(request);d=graphs[category]
        out={k:{label:dict(zip(('n','mean','p50','p90','p95','negative_count','min'),r)) for label,r in zip(('gr_ir','ir_clear','gr_clear','ir_gr'),rows)}
             for k,rows in d['cohorts'].items() if cohort in ('all',k)}
        return reply(request,dict(quality=d['quality'],cohorts=out),bool(out),unit='hours',note='cycles.sql 已清账简单三方行，按 SES 分层；清账不代表银行付款，时长不归责财务')
    @app.get(prefix+'/early',response_model=model.Result[List[model.Early]],response_model_exclude_unset=True)
    def early(request:Request,category:Optional[Category]=None):
        check(request);r=[dict(zip(('case_id','gr','ir','clear','clear_before_ir','clear_before_gr'),x)) for k,d in graphs.items() if category in (None,k) for x in d.get('early',[])]
        return reply(request,r,category is None or category.startswith('3-way'),total=len(r),note='时序待核查')
    from quality_index import Report
    @app.get(prefix+'/quality',response_model=model.Result[Report],response_model_exclude_unset=True)
    def quality(request:Request,kind:Literal['year','exact','tie','midnight']='year',
                page:int=Query(1,ge=1,le=10000000),page_size:int=Query(12,ge=1,le=100)):
        check(request)
        index=path.with_name('quality.db')
        if not index.exists():raise HTTPException(503)
        with closing(connect(index)) as db:
            if db.execute('select id from version').fetchone()[0]!=version:raise HTTPException(503)
            totals={k:[n,m] for k,n,m in db.execute('select * from totals')}
            rows=[dict(r) for r in db.execute('select case_id,seq,activity,ts,related_seq from issues where kind=? order by case_id,seq limit ? offset ?',(kind,page_size,(page-1)*page_size))]
        total=totals.get(kind,[0])[0]
        return reply(request,dict(totals=totals,rows=rows),total=total,page=page,page_size=page_size,has_next=page*page_size<total)

    import risk
    findings=risk.engine(query)
    @app.get(prefix+'/risks',response_model=model.Result[risk.Report])
    def risks(request:Request,kind:Literal['early','price','quantity','cancel_gr','cancel_ir']='early',
              page:int=Query(1,ge=1,le=10000000),page_size:int=Query(12,ge=1,le=100)):
        check(request)
        found,lines,docs=findings()
        items=found[kind]
        data=dict(version='PF-REVIEW-1.0',distinct_cases=lines,distinct_docs=docs,
                  totals={k:len(v) for k,v in found.items()},rows=items[(page-1)*page_size:page*page_size])
        return reply(request,data,total=len(items),page=page,page_size=page_size,has_next=page*page_size<len(items))

    import suppliers
    summarize=suppliers.analytics(connect,path,version)
    @app.get(prefix+'/suppliers',response_model=model.Result[suppliers.Dashboard],response_model_exclude_unset=True)
    def suppliers_view(request:Request,category:Optional[Category]=None,company:Optional[str]=Query(None,max_length=64),
                       sort:Literal['lines','early','reversed_lines','p90_hours']='lines',
                       page:int=Query(1,ge=1,le=10000000),page_size:int=Query(12,ge=1,le=100)):
        check(request)
        totals,rows,companies=summarize(category,company)
        ordered=sorted(rows,key=lambda r:(r[sort] is None,-(r[sort] or 0),r['vendor']))
        return reply(request,dict(totals=totals,companies=companies,vendors=ordered[(page-1)*page_size:page*page_size]),
                     total=len(rows),page=page,page_size=page_size,has_next=page*page_size<len(rows),sort=sort+':desc')

    app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],
        allow_methods=['GET','HEAD'],allow_headers=['If-None-Match'],expose_headers=['X-Dataset-Version','ETag'])
    if (ROOT/'frontend/dist').is_dir():
        app.mount('/app',StaticFiles(directory=ROOT/'frontend/dist',html=True))
    return app




