"""Local-only learning app. Run: python3 app.py; open http://127.0.0.1:8765."""
import argparse
import csv
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from engine import scenario, schedule, risk
ROOT=Path(__file__).resolve().parent

def calculate(payload):
    if not isinstance(payload,dict):
        raise ValueError('Ожидается JSON-объект')
    model=payload.get('model')
    if not isinstance(model,dict):
        raise ValueError('Не задана модель')
    opts=payload.get('options',{})
    if not isinstance(opts,dict) or set(opts)-{'delivery_delay','finisher_capacity','electrician_capacity','deadline'}:
        raise ValueError('Неизвестные параметры сценария')
    policy=payload.get('policy','slack')
    selected=scenario(model,**opts)
    plan=schedule(selected,policy)
    base_model=payload.get('baseline_model',model)
    if not isinstance(base_model,dict):raise ValueError('Неверная эталонная модель')
    base=scenario(base_model,deadline=selected['deadline'])
    baseline=schedule(base,'slack')
    result=risk(selected,payload.get('runs',500),payload.get('seed',430912),policy)
    return dict(model=selected,plan=plan,risk=result,baseline=baseline,
                units='Условные рабочие дни',method='CPM + эвристическое расписание + Монте-Карло')

def to_csv(result):
    f=io.StringIO();w=csv.writer(f)
    w.writerow(['Код','Работа','Старт, дни','Финиш, дни','Резерв CPM, дни','Ожидание бригады, дни','Объяснение'])
    for t in result['model']['tasks']:
        i=t['id'];v=result['plan']['tasks'][i];c=result['plan']['cpm']['tasks'][i]
        w.writerow([i,t['name'],v['start'],v['finish'],c['slack'],v['resource_wait'],v['reason']])
    return f.getvalue()

class Handler(BaseHTTPRequestHandler):
    def respond(self,status,body,mime='application/json; charset=utf-8',filename=None):
        if not isinstance(body,bytes):body=body.encode('utf-8')
        self.send_response(status);self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        
        if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=='/api/project':
            return self.respond(200,(ROOT/'data/project.json').read_bytes())
        assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
        if path not in assets:return self.respond(404,'{"error":"Не найдено"}')
        ext={'/':'text/html','/app.js':'application/javascript','/style.css':'text/css'}[path]
        self.respond(200,(ROOT/'web'/assets[path]).read_bytes(),ext+'; charset=utf-8')
    def do_POST(self):
        if self.path not in ('/api/calculate','/api/csv'):
            return self.respond(404,'{"error":"Не найдено"}')
        # Cross-site browser forms are not accepted; app is bound to loopback.
        if not self.headers.get('Content-Type','').startswith('application/json'):
            return self.respond(415,'{"error":"Нужен application/json"}')
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://{self.headers.get("Host")}':
            return self.respond(403,'{"error":"Запрос с другого сайта отклонён"}')
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=250000:raise ValueError('Размер запроса: от 1 до 250000 байт')
            payload=json.loads(self.rfile.read(size))
            result=calculate(payload)
            if self.path=='/api/csv':
                return self.respond(200,'\ufeff'+to_csv(result),'text/csv; charset=utf-8')
            self.respond(200,json.dumps(result,ensure_ascii=False,allow_nan=False))
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            self.respond(400,json.dumps({'error':str(e)},ensure_ascii=False))
    def log_message(self,fmt,*args):pass

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true');a=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    print(f'СтройПлан: http://127.0.0.1:{a.port}\nОстановить: Ctrl+C',flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(f'http://127.0.0.1:{a.port}')
    try:server.serve_forever()
    except KeyboardInterrupt:print('\nОстановлено.')
