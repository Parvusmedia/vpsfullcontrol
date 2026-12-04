import os, json, secrets, sqlite3, threading, time, re, subprocess
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime
import requests
from flask import Flask, request, send_from_directory, abort
from video import script,speak,render,lesson,piece,montage,BEATS

app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=2000000
root=Path('data').resolve()
root.mkdir(exist_ok=True)
token=os.environ['SYNC_TOKEN']
base=os.environ['PUBLIC_URL'].rstrip('/')
if len(token)<32 or not base.startswith('https://'):
    raise RuntimeError('Revisa .env')

def openai_key():
    current=os.environ.get('OPENAI_API_KEY','').strip()
    if current:
        return current
    path=root/'openai.key'
    if path.exists():
        current=path.read_text().strip()
        if current:
            os.environ['OPENAI_API_KEY']=current
            return current
    raise ValueError('Falta OPENAI_API_KEY')

def remember_openai_key(value):
    value=(value or '').strip()
    if len(value)<20:
        return
    path=root/'openai.key'
    path.write_text(value)
    path.chmod(0o600)
    os.environ['OPENAI_API_KEY']=value

def shotstack_key():
    current=os.environ.get('SHOTSTACK_API_KEY','').strip()
    if current: return current
    path=root/'shotstack.key'
    if path.exists():
        current=path.read_text().strip()
        if current:
            os.environ['SHOTSTACK_API_KEY']=current
            return current
    raise ValueError('Etapa montaje: falta la clave de Shotstack')

def remember_shotstack_key(value):
    value=(value or '').strip()
    if len(value)<20: return
    path=root/'shotstack.key'
    path.write_text(value)
    path.chmod(0o600)
    os.environ['SHOTSTACK_API_KEY']=value
scenes={'orbita':('astro',1,30,'alloy'),'caida':('fisica',1,100,'coral'),'fraccion':('mates',2,16,'echo')}
header='id cuenta escena valor enfoque accion codigo fecha'.split()

@contextmanager
def database():
    db=sqlite3.connect(root/'jobs.db',timeout=20)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            yield db
    finally:db.close()

def save(db,j):
    db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?)',(j['id'],j['state'],json.dumps(j)))

def account(name):
    return os.getenv('IG_'+name.upper()+'_ID','')

def sync_row(db,row,budget):
    uid,name,scene,value,focus,action,code,date=row
    if not re.fullmatch('[a-zA-Z0-9_-]{1,50}',uid) or scene not in scenes:
        raise ValueError('Revisa id y escena')
    expected,low,high,voice=scenes[scene]
    if name!=expected or not value.isascii() or not value.isdigit() or len(value)>3 or not low<=int(value)<=high or len(focus)>300:
        raise ValueError('Revisa cuenta, valor y enfoque')
    if action not in ('','CREAR','PUBLICAR'):raise ValueError('Acción desconocida')
    old=db.execute('SELECT body FROM jobs WHERE id=?',(uid,)).fetchone()
    if not old:
        if action=='PUBLICAR':raise ValueError('Primero crea el vídeo')
        if action!='CREAR' or budget==0:return 0
        save(db,dict(id=uid,inputs=row[:5],state='COLA'))
        return 1
    j=json.loads(old[0])
    if j['inputs']!=row[:5]:raise ValueError('ID ya usado con otros datos. Crea otro ID')
    if j['state']=='REVISAR':
        target=account(name)
        if j.get('target')!=target:
            j.update(target=target,code='ok-'+secrets.token_hex(6))
            save(db,j)
        if action=='PUBLICAR':
            if not target.isdigit() or os.getenv('PUBLISH')!='yes' or not os.getenv('IG_'+name.upper()+'_TOKEN'):
                raise ValueError('Publicación desactivada o falta configurar Instagram')
            if code!=j['code']:raise ValueError('Comprueba vídeo, destino y código')
            if date:
                when=datetime.fromisoformat(date)
                if when.tzinfo is None:raise ValueError('Fecha sin zona horaria')
                if when.timestamp()>time.time():return 0
            j.update(state='APROBADO')
            save(db,j)
    return 0

@app.post('/sync')
def sync():
    if not secrets.compare_digest(request.headers.get('X-Reels-Key','').encode(),token.encode()):abort(403)
    remember_openai_key(request.headers.get('X-OpenAI-Key',''))
    remember_shotstack_key(request.headers.get('X-Shotstack-Key',''))
    payload=request.get_json()
    rows=payload.get('rows',[])
    if not rows or rows[0]!=header:abort(400,'Cabecera incorrecta en Cola')
    data=[[str(a).strip() for a in (r+['']*8)[:8]] for r in rows[1:] if any(r)]
    if len(set(r[0] for r in data))!=len(data):abort(400,'IDs duplicados en Cola')
    budget=max(0,min(20,int(payload['limit'])))
    values=[['id','estado','cuenta','destino_ig','mp4','texto_ig','base_calculo','codigo','media_id','aviso']]
    errors={}
    with database() as db:
        for row in data:
            try:budget-=sync_row(db,row,budget)
            except ValueError as e:errors[row[0]]=str(e)
        for (body,) in db.execute('SELECT body FROM jobs ORDER BY id'):
            j=json.loads(body)
            uid,name,scene,value,_=j['inputs']
            values.append([uid,j['state'],name,j.get('target',''),j.get('url',''),j.get('caption',''),
                           lesson(scene,int(value)),j.get('code',''),j.get('media',''),
                           errors.pop(uid,'') or j.get('error','') or j.get('note','')])
        for uid,msg in errors.items():values.append([uid,'DATOS','','','','','','','',msg])
        size=db.execute('SELECT size FROM sheet').fetchone()[0]
        db.execute('UPDATE sheet SET size=?',(max(size,len(values)),))
        values.extend([['']*10 for _ in range(size-len(values))])
    return {'values':values}

@app.get('/clips/<name>')
def clip(name):
    if not re.fullmatch('[a-f0-9]{48}[.]mp4',name):abort(404)
    return send_from_directory(root,name)

def seconds(path):
    out=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)],text=True)
    return float(out.strip())

def probe(path):
    out=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_name,width,height','-of','json',str(path)],text=True)
    data=json.loads(out)
    streams=data.get('streams') or []
    video=next(s for s in streams if s.get('width'))
    audio=next(s['codec_name'] for s in streams if s.get('codec_name') in ('aac','mp3'))
    loud=subprocess.run(['ffmpeg','-i',str(path),'-af','volumedetect','-f','null','-'],capture_output=True,text=True)
    match=re.search(r'mean_volume:\s*(-?\d+(?:\.\d+)?) dB',loud.stderr)
    return dict(duration=float(data['format']['duration']),width=int(video['width']),height=int(video['height']),
                vcodec=video['codec_name'],acodec=audio,volume=float(match.group(1)) if match else -99)

def checkpoint(j,stage,detail):
    j.setdefault('stages',{})[stage]=detail
    j['stage']=stage
    with database() as db: save(db,j)

def finish(j,name,file,title,lines):
    j.update(state='REVISAR',url=base+'/clips/'+file,code='ok-'+secrets.token_hex(6),target=account(name),
             caption=title+'\n\n'+' '.join(lines)+'\n\nVoz generada con IA.')

def produce(j):
    uid,name,scene,value,focus=j['inputs']
    n=int(value)
    key=openai_key()
    dynamic=scene=='orbita' and n==4
    checkpoint(j,'guion','en curso')
    title,lines=script(scene,n,focus,key)
    if dynamic:
        blob=' '.join(lines)
        if len(lines)!=len(BEATS) or 'ocho años' not in blob or 'unidades astronómicas' not in blob:
            raise ValueError('Etapa guion: el relato no cierra en ocho años')
    checkpoint(j,'guion','ok')
    checkpoint(j,'voz','en curso')
    clips=None
    for attempt in range(2 if dynamic else 1):
        clips=[speak(line,scenes[scene][3],key) for line in lines]
        heard=sum(len(c) for c in clips)/48000
        if not dynamic or heard>=90: break
        title,lines=script(scene,n,focus,key,fallback=True)
    else:
        raise ValueError('Etapa voz: menos de noventa segundos')
    checkpoint(j,'voz','ok')
    if not dynamic:
        file=secrets.token_hex(24)+'.mp4'
        render(scene,n,title,lines,clips,root/file)
        finish(j,name,file,title,lines)
        return
    paths=[]
    try:
        checkpoint(j,'animaciones','en curso')
        pieces=[]
        for i,pcm in enumerate(clips):
            file=secrets.token_hex(24)+'.mp4'
            path=root/file
            paths.append(path)
            piece(BEATS[i],i,pcm,path)
            if path.stat().st_size<20000: raise ValueError('Etapa animaciones: escena vacía')
            pieces.append(dict(url=base+'/clips/'+file,length=seconds(path),line=lines[i]))
        if len({item['url'] for item in pieces})!=len(BEATS):
            raise ValueError('Etapa animaciones: faltan escenas')
        checkpoint(j,'animaciones','ok')
        checkpoint(j,'subtitulos','en curso')
        if [item['line'] for item in pieces]!=lines:
            raise ValueError('Etapa subtitulos: desalineadas')
        checkpoint(j,'subtitulos','ok')
        checkpoint(j,'montaje','en curso')
        final=secrets.token_hex(24)+'.mp4'
        montage(title,lines,pieces,root/final,shotstack_key())
        checkpoint(j,'montaje','ok')
        checkpoint(j,'comprobacion','en curso')
        info=probe(root/final)
        if info['duration']<90 or (info['width'],info['height'])!=(1080,1920) or info['vcodec']!='h264' or info['acodec']!='aac' or info['volume']<-45:
            (root/final).unlink(missing_ok=True)
            raise ValueError('Etapa comprobacion: formato, duración o voz')
        checkpoint(j,'comprobacion','ok')
        checkpoint(j,'publicacion','desactivada')
        j['note']='Etapas ok: guion, voz, animaciones, subtítulos, montaje, comprobación. Publicación desactivada.'
        finish(j,name,final,title,lines)
    finally:
        for path in paths: path.unlink(missing_ok=True)

def publish(j):
    name=j['inputs'][1]
    if os.getenv('PUBLISH')!='yes' or j['target']!=account(name):
        j.update(state='REVISAR',code='ok-'+secrets.token_hex(6))
        return
    api='https://graph.facebook.com/'+os.getenv('GRAPH_VERSION','v24.0')+'/'
    def call(method,path,**kwargs):
        r=requests.request(method,api+path,headers={'Authorization':'Bearer '+os.environ['IG_'+name.upper()+'_TOKEN']},timeout=90,**kwargs)
        if not r.ok:raise ValueError('Meta HTTP '+str(r.status_code))
        return r.json()
    container=call('POST',j['target']+'/media',data=dict(media_type='REELS',video_url=j['url'],caption=j['caption']))['id']
    j['container']=container
    with database() as db:save(db,j)
    for _ in range(10):
        time.sleep(60)
        status=call('GET',container,params={'fields':'status_code'})['status_code']
        if status=='FINISHED':
            media=call('POST',j['target']+'/media_publish',data={'creation_id':container})['id']
            j.update(state='PUBLICADO',media=media)
            return
        if status!='IN_PROGRESS':raise ValueError('Meta '+status)
    raise ValueError('Meta tardó más de diez minutos')

def worker():
    while True:
        with database() as db:
            row=db.execute("SELECT body FROM jobs WHERE state IN ('COLA','APROBADO') ORDER BY state,rowid LIMIT 1").fetchone()
            if row:
                j=json.loads(row[0])
                creating=j['state']=='COLA'
                j['state']='GENERANDO' if creating else 'PUBLICANDO'
                save(db,j)
        if not row:
            time.sleep(3)
            continue
        try:
            if creating:produce(j)
            else:publish(j)
        except Exception as e:
            if type(e)==ValueError:
                detail=re.sub(r'sk-[A-Za-z0-9_-]{6,}','[clave]',str(e))
                detail=re.sub(r'Bearer\s+\S+','Bearer [clave]',detail)
                for secret in (os.getenv('OPENAI_API_KEY',''),os.getenv('SHOTSTACK_API_KEY','')):
                    if secret: detail=detail.replace(secret,'[clave]')
                detail=detail[:150]
            else:
                detail=type(e).__name__
            j.update(state='ERROR' if creating else 'COMPROBAR_IG',error=detail+' '+j.get('container',''))
        with database() as db:save(db,j)

def init():
    with database() as db:
        db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,state TEXT,body TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS sheet(size INTEGER)')
        db.execute('INSERT INTO sheet SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM sheet)')
        for (body,) in db.execute("SELECT body FROM jobs WHERE state IN ('GENERANDO','PUBLICANDO')").fetchall():
            j=json.loads(body)
            j.update(state='ERROR' if j['state']=='GENERANDO' else 'COMPROBAR_IG',error='Interrumpido '+j.get('container',''))
            save(db,j)

if __name__=='__main__':
    from waitress import serve
    init()
    threading.Thread(target=worker,daemon=True).start()
    serve(app,host='0.0.0.0',port=8080)
