"""Local demo launcher. Never installs packages or changes a database."""
import argparse
from contextlib import closing, contextmanager
from pathlib import Path
import re
import socket
import sqlite3
import sys
import threading
import time
import webbrowser
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
HOST = '127.0.0.1'
PORT = 8766
DASH = '/app/?tab=' + quote('管理驾驶舱')


def check_files(root):
    for name in ('api.db','quality.db','frontend/dist/index.html','server.py','api.py'):
        if not (root/name).is_file():
            raise RuntimeError(f'缺少 {name}，请参阅 docs/DEPLOY.md')
    index = (root/'frontend/dist/index.html').read_text(encoding='utf-8-sig')
    assets = re.findall(r'"/app/(assets/[\w.-]+)"',index)
    if not assets or any(not (root/'frontend/dist'/a).is_file() for a in assets):
        raise RuntimeError('前端资源不完整，请在 frontend 目录执行 npm run build')
    def read(name, sql):
        with closing(sqlite3.connect((root/name).as_uri()+'?mode=ro',uri=True)) as db:
            row = db.execute(sql).fetchone()
            if not row: raise RuntimeError(name+' 缺少版本信息')
            return row[0]
    version = read('api.db','select version from snapshot')
    if not version or read('quality.db','select id from version') != version:
        raise RuntimeError('快照版本不一致，请停止服务并执行 quality_index.py')
    return version, assets


def verify(base, version, assets):
    import httpx
    with httpx.Client(base_url=base,trust_env=False,timeout=12) as client:
        def get(url):
            r=client.get(url)
            r.raise_for_status()
            return r
        if get('/openapi.json').json()['info']['title']!='ProcureFlow':
            raise RuntimeError('端口已被其他程序占用')
        for endpoint in ('health','quality?page_size=1','risks?page_size=1','suppliers?page_size=1'):
            body=get('/api/v1/'+endpoint).json()
            if body['meta']['dataset_version']!=version:
                raise RuntimeError('运行中的版本不同，请关闭旧服务再试')
            if endpoint=='health' and body['data']['status']!='ok':
                raise RuntimeError('健康检查未通过')
        html=get('/app/').text
        for asset in assets:
            if '/app/'+asset not in html:raise RuntimeError('运行中的前端版本不同')
            get('/app/'+asset)


@contextmanager
def ready(port=PORT):
    import uvicorn
    version,assets=check_files(ROOT)
    base=f'http://{HOST}:{port}'
    with socket.socket() as probe:
        probe.settimeout(1)
        occupied=probe.connect_ex((HOST,port))==0
    if occupied:
        try:
            verify(base,version,assets)
        except Exception as exc:
            raise RuntimeError(f'端口 {port} 已占用，服务校验失败，未停止任何进程。{exc}') from exc
        yield base,None
        return
    from api import make_app
    with socket.socket() as listener:
        listener.bind((HOST,port))
        base=f'http://{HOST}:{listener.getsockname()[1]}'
        server=uvicorn.Server(uvicorn.Config(make_app(ROOT/'api.db'),host=HOST,port=port,log_level='warning'))
        worker=threading.Thread(target=server.run,kwargs={'sockets':[listener]},daemon=True)
        worker.start()
        try:
            deadline=time.monotonic()+15
            while not server.started:
                if not worker.is_alive() or time.monotonic()>deadline:raise RuntimeError('服务启动失败')
                time.sleep(.05)
            verify(base,version,assets)
            yield base,worker
        finally:
            server.should_exit=True
            worker.join(8)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='检查依赖、文件和快照，不启动服务')
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    import fastapi,httpx,uvicorn
    from api import make_app
    version,assets=check_files(ROOT)
    if args.check:
        make_app(ROOT/'api.db').openapi()
        print('环境检查通过',version,len(assets),'个前端资源')
        return
    print('正在检查服务并预热统计，请稍候…',flush=True)
    with ready() as (base,worker):
        print('服务已就绪' if worker else '已复用现有服务',base+DASH,flush=True)
        if not args.no_browser:webbrowser.open(base+DASH)
        if worker:
            print('演示期间请保留此窗口，按 Ctrl+C 停止。',flush=True)
            while worker.is_alive():time.sleep(.5)


if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
    except Exception as exc:
        print('启动失败：',exc,'请检查 docs/DEPLOY.md',file=sys.stderr)
        sys.exit(1)
