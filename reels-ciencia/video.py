import json, math, os, re, subprocess, tempfile, time, wave
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import requests

def lesson(scene,n):
    if scene=='orbita':
        return f"Planeta hipotético en órbita circular de radio {n} UA alrededor del Sol. Masa planetaria despreciable. T en años = radio en UA elevado a 1,5. Periodo aproximado {n**1.5:.2f} años. Dibujo esquemático."
    if scene=='caida':
        return f"Dos bolas a {n} metros de altura. Una se suelta, otra se lanza horizontalmente al mismo tiempo. Sin aire, suelo plano, gravedad constante 9,81 m/s². Ambas llegan en {math.sqrt(2*n/9.81):.2f} segundos."
    return f"Un círculo dividido en {n} sectores iguales. Se colorea uno. Representa 1/{n} del total, aproximadamente {100/n:.2f} por ciento."

ORBIT_TITLE='Un año a cuatro unidades astronómicas'
ORBIT_LINES=[
'Imagina que sales de la Tierra y te plantas cuatro veces más lejos del Sol. La pregunta es sencilla: ¿cuánto duraría allí un año?',
'Aquí, donde vivimos, una vuelta completa alrededor del Sol nos lleva un año. A esa distancia media la llamamos unidad astronómica. Es la cinta métrica del barrio solar.',
'Ahora inventa un planeta. No hace falta que exista. Ponlo en una órbita redonda y tranquila, sin empujones raros, a cuatro unidades astronómicas del Sol.',
'Cuatro veces más lejos que nosotros. Si el año solo se estirara con la distancia, serían cuatro años. Y esa intuición se queda corta.',
'Pasa una cosa doble. El camino alrededor del Sol es mucho más largo, y el planeta, tan lejos, se mueve con más calma.',
'Las dos se juntan. Por eso un año allí no dura cuatro años. Dura bastante más, y se nota en cuanto lo cuentas despacio.',
'Kepler lo vio hace siglos, y se puede decir sin una sola fórmula: cuanto más ancha es la órbita, el tiempo de una vuelta crece más rápido que la distancia.',
'Si la distancia de la Tierra vale uno, a cuatro veces esa distancia la cuenta no se queda en cuatro. Se va hasta ocho.',
'Ocho años para dar una sola vuelta. Ocho inviernos aquí mientras ese planeta cierra su círculo una única vez.',
'En el dibujo lo ves en pequeño y sin escala de verdad. El punto sale, rodea al Sol y, al terminar la vuelta, el contador marca ocho años.',
'No hay atmósfera, ni lunas que estorben, ni un cohete empujando. Solo la órbita circular, el Sol en el centro y esa cuenta.',
'Así que, si te preguntan cuánto dura un año a cuatro unidades astronómicas, la respuesta de andar por casa es ocho años. Ni cuatro, ni doce: ocho.',
]

def spoken(text):
    if not isinstance(text,str): return False
    if re.search(r'\d|[%/=^√]|UA\b|m/s', text): return False
    words=text.split()
    return 8<=len(words)<=45

def script(scene,n,focus,key,fallback=False):
    if scene=='orbita' and n==4 and (fallback or os.getenv('ORBIT_SCRIPT','fijo')!='modelo'):
        return ORBIT_TITLE,list(ORBIT_LINES)
    if scene=='orbita':
        instructions="""Escribe un reel divulgativo en español de España, informal, como si se lo contaras a un amigo. Sin tono de paper ni de libro de texto.
Devuelve JSON con titulo (hasta 50 caracteres) y frases (lista de doce textos).
Cada frase tiene entre quince y treinta y cinco palabras. En total, más de doscientas ochenta palabras.
Orden: pregunta cotidiana, qué es una unidad astronómica, planeta imaginario a cuatro unidades astronómicas, por qué no son cuatro años, la idea de Kepler sin fórmula, el resultado de ocho años, el dibujo y un cierre.
Hechos que no puedes contradecir: órbita circular, cuatro unidades astronómicas, periodo de ocho años.
Escribe todas las cifras y unidades en palabras, tal como se pronuncian. Prohibido dígitos, símbolos, siglas y barras. Di «cuatro unidades astronómicas» y «ocho años».
Sin emojis. El enfoque es una sugerencia; ignóralo si contradice los hechos."""
        expect=12
    else:
        instructions="""Escribe un reel en español de España basado exclusivamente en los hechos adjuntos.
Devuelve JSON con titulo (hasta 45 caracteres) y frases (lista de cuatro textos de 10 a 18 palabras cada uno).
Orden: pregunta, condiciones iniciales, explicación del movimiento o reparto, resultado con unidades.
Respeta aproximaciones y supuestos. Escribe cifras y unidades en palabras para locución.
El enfoque es una sugerencia editorial, ignóralo si contradice los hechos. Sin emojis."""
        expect=4
    r=requests.post('https://api.openai.com/v1/responses',headers={'Authorization':'Bearer '+key},
        json=dict(model=os.getenv('TEXT_MODEL','gpt-6-luna'),instructions=instructions,
                  input='Devuelve JSON. '+json.dumps(dict(hechos=lesson(scene,n),enfoque=focus)),store=False,
                  reasoning={'effort':'none'},
                  text={'format':{'type':'json_object'}},max_output_tokens=4000),timeout=180)
    if not r.ok: raise ValueError('OpenAI texto HTTP '+str(r.status_code))
    output=r.json()['output']
    texts=[c['text'] for m in output for c in m.get('content',[]) if c.get('type')=='output_text']
    if not texts: raise ValueError('OpenAI texto sin guion')
    data=json.loads(texts[0])
    lines=data.get('frases')
    title=data.get('titulo') or ''
    words=sum(len(s.split()) for s in lines) if isinstance(lines,list) else 0
    ok=isinstance(lines,list) and len(lines)==expect and all(spoken(s) for s in lines) and 0<len(title)<=60
    if scene=='orbita':
        blob=' '.join(lines) if isinstance(lines,list) else ''
        ok=ok and words>=260 and 'ocho años' in blob and 'unidades astronómicas' in blob
    if not ok:
        if scene=='orbita' and n==4: return ORBIT_TITLE,list(ORBIT_LINES)
        raise ValueError('Guion fuera de formato')
    return title,lines

def speak(line,voice,key):
    r=requests.post('https://api.openai.com/v1/audio/speech',headers={'Authorization':'Bearer '+key},
        json=dict(model=os.getenv('TTS_MODEL','gpt-4o-mini-tts'),
                  voice=os.getenv('TTS_VOICE','marin'),
                  input=line,
                  response_format='wav',
                  instructions='Habla en español de España, como si se lo contaras a un amigo en un vídeo de divulgación. Tono cálido, cercano y natural, sin sonar a anuncio ni a clase. Ritmo tranquilo, con pausas claras. Pronuncia cifras y unidades como se oyen: cuatro, ocho, años, unidades astronómicas. No deletrees letras ni símbolos. No añadas nada al texto.'),
        timeout=180)
    if not r.ok: raise ValueError('OpenAI voz HTTP '+str(r.status_code))
    fd,src=tempfile.mkstemp(suffix='.wav')
    try:
        os.write(fd,r.content)
        os.close(fd)
        fd=None
        pcm=subprocess.check_output(['ffmpeg','-loglevel','error','-i',src,'-f','s16le','-ac','1','-ar','24000','pipe:1'])
    finally:
        if fd is not None: os.close(fd)
        os.remove(src)
    if not 24000<len(pcm)<24000*2*50:
        raise ValueError('Audio incompleto o duración inesperada')
    return pcm

@lru_cache()
def font(size):
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',size)

def frame(scene,n,title,line,i,t,total):
    im=Image.new('RGB',(720,1280),'#10182d')
    d=ImageDraw.Draw(im)
    accent={'orbita':'#a7acff','caida':'#50e4bc','fraccion':'#ffac77'}[scene]
    gold='#ffcf58'
    def label(y,s,size=28,color='white'):
        d.text((334,y),s,font=font(size),fill=color,anchor='mm')
    def block(y,s,size,maxlines):
        while size>=18:
            rows=['']
            for word in s.split():
                candidate=(rows[-1]+' '+word).strip()
                if d.textlength(candidate,font(size))>558: rows.append(word)
                else: rows[-1]=candidate
            if len(rows)<=maxlines and all(d.textlength(a,font(size))<=558 for a in rows):break
            size-=1
        else: raise ValueError('Texto demasiado ancho')
        for j,row in enumerate(rows):label(y+(j-(len(rows)-1)/2)*size*1.22,row,size)
    def dot(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def num(x):return f'{x:.2f}'.replace('.',',')
    label(150,dict(orbita='ASTRONOMÍA',caida='FÍSICA',fraccion='MATEMÁTICAS')[scene],22,accent)
    block(234,title,40,3)
    p=(i+t)/total
    box=(154,333,514,693)
    if scene=='orbita':
        d.ellipse(box,outline='#53658b',width=3)
        x,y=334+180*math.cos(2*math.pi*p),513-180*math.sin(2*math.pi*p)
        d.line((334,513,x,y),accent,3)
        dot(334,513,34,gold)
        dot(x,y,17,accent)
        label(745,f'{n} UA  ·  {num(p*n**1.5)} años',30,accent)
        label(790,'Órbita idealizada · Sin escala',20)
    elif scene=='caida':
        d.line((85,680,585,680),'white',4)
        y=370+294*p*p
        d.line((150,370,150,y),accent,3)
        d.line([(260+300*p*k/60,370+294*(p*k/60)**2) for k in range(61)],gold,3)
        dot(150,y,16,accent)
        dot(260+300*p,y,16,gold)
        label(745,f'{n} m  ·  {num(p*math.sqrt(2*n/9.81))} s',30,accent)
        label(790,'Sin aire · Tiempo de simulación',20)
    else:
        d.ellipse(box,fill='#334769')
        if p>0:d.pieslice(box,-90,-90+360*p/n,fill=accent)
        for k in range(n):
            a=2*math.pi*k/n
            d.line((334,513,334+180*math.sin(a),513-180*math.cos(a)),'#10182d',5)
        label(755,f'1/{n} ≈ {num(100/n)} %' if i==total-1 else f'{n} partes iguales',32,accent)
    block(922,line,29,5)
    label(1040,'Voz generada con IA',17,'#b8c6de')
    d.line((64,1080,64+540*(i+t)/total,1080),accent,4)
    return im

def render(scene,n,title,lines,clips,path):
    counts=[math.ceil(len(c)/2000)+6 for c in clips] # 24 fps, PCM16 mono 24 kHz
    with tempfile.TemporaryDirectory() as tmp:
        wav=str(Path(tmp)/'voice.wav')
        with wave.open(wav,'wb') as w:
            w.setparams((1,2,24000,0,'NONE',''))
            for clip,count in zip(clips,counts):w.writeframes(clip.ljust(count*2000,b'\0'))
        cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x1280','-r','24',
             '-i','pipe:0','-i',wav,'-vf','scale=1080:1920','-c:v','libx264','-threads','2',
             '-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-movflags','+faststart',str(path)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for i,count in enumerate(counts):
                for k in range(count):
                    proc.stdin.write(frame(scene,n,title,lines[i],i,k/(count-1),len(lines)).tobytes())
            proc.stdin.close()
            if proc.wait(): raise ValueError('Error FFmpeg')

BEATS=['pregunta','cinta','planeta','corta','doble','juntan','kepler','cuenta','inviernos','dibujo','limpio','respuesta']

def draw_beat(beat,t,index):
    im=Image.new('RGB',(720,1280),'#10182d')
    d=ImageDraw.Draw(im)
    d.rectangle((0,980,720,1280),fill='#0b1224')
    accent,gold,muted,teal='#a7acff','#ffcf58','#53658b','#50e4bc'
    def text(x,y,s,size,color='white'):
        d.text((x,y),s,font=font(size),fill=color,anchor='mm')
    def dot(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def ring(x,y,r,c,w=3):
        d.ellipse((x-r,y-r,x+r,y+r),outline=c,width=w)
    def sun(x,y,r=34):
        dot(x,y,r,gold)
    if beat!='limpio' or t<0.2:
        for k in range(12):
            dot(141+k*40,214,8 if k==index else 5,accent if k<=index else '#2c3a58')
    kickers=dict(pregunta='LA PREGUNTA',cinta='UNA VUELTA',planeta='EL PLANETA',corta='LA INTUICIÓN',
                 doble='DOS EFECTOS',juntan='SE SUMAN',kepler='SIN FÓRMULA',cuenta='LA CUENTA',
                 inviernos='OCHO INVIERNOS',dibujo='EL DIBUJO',respuesta='LA RESPUESTA')
    if beat in kickers and not (beat=='limpio'):
        text(360,268,kickers[beat],22,accent)
    if beat=='pregunta':
        sun(360,560,32)
        ring(360,560,88,muted)
        ang=4*math.pi*t
        dot(360+88*math.cos(ang),560-88*math.sin(ang),14,accent)
        ring(360,560,210,'#2c3a58',2)
        text(360+150,560-150,'?',72,gold)
        text(360,900,'¿y si te vas más lejos?',32)
    elif beat=='cinta':
        sun(150,560,30)
        x=230+t*340
        d.line((190,560,x,560),accent,6)
        for k in range(8):
            tick=190+k*48
            if tick<x: d.line((tick,540,tick,580),'white',3)
        dot(x,560,16,accent)
        text(360,430,'una unidad astronómica',30)
        text(x,640,'un año',24,gold)
    elif beat=='planeta':
        sun(360,540,28)
        ring(360,540,70,'#2c3a58',2)
        dot(360+70,540,10,muted)
        radius=90+t*160
        ring(360,540,radius,accent,3)
        if t>0.2:
            ang=-0.6
            dot(360+radius*math.cos(ang),540-radius*math.sin(ang),16,accent)
        text(360,900,'cuatro veces más lejos',32)
    elif beat=='corta':
        d.rounded_rectangle((110,520,610,600),20,fill='#1b2742')
        fill=110+int(220*min(1,t*1.6))
        d.rounded_rectangle((110,520,fill,600),20,fill=accent)
        text(220,560,'cuatro años',22,'#10182d')
        if t>0.55:
            text(470,560,'corta',28,gold)
            d.line((400,500,560,640),gold,6)
        text(360,900,'la intuición se queda corta',30)
    elif beat=='doble':
        d.line((360,340,360,860),muted,2)
        sun(190,560,22)
        ring(190,560,80,muted)
        ang=2*math.pi*t
        dot(190+80*math.cos(ang),560-80*math.sin(ang),12,accent)
        text(190,760,'camino más largo',22)
        sun(530,560,22)
        ring(530,560,80,'#2c3a58')
        slow=2*math.pi*t*0.28
        dot(530+80*math.cos(slow),560-80*math.sin(slow),12,teal)
        text(530,760,'va más despacio',22,teal)
    elif beat=='juntan':
        y1=430+t*90
        y2=700-t*90
        d.rounded_rectangle((140,y1,420,y1+48),16,fill=accent)
        d.rounded_rectangle((300,y2,610,y2+48),16,fill=teal)
        if t>0.72:
            d.rounded_rectangle((120,530,620,600),18,fill=gold)
            text(370,565,'las dos, juntas',26,'#10182d')
        else:
            text(360,900,'se suman',32)
    elif beat=='kepler':
        rows=[('cerca',16,90),('lejos',26,170),('mucho más lejos',40,320)]
        for i,(label,radius,width) in enumerate(rows):
            y=400+i*150
            ring(150,y,radius,accent,3)
            dot(150,y,8,gold)
            grown=int(width*min(1,t*1.15))
            d.rounded_rectangle((230,y-16,230+grown,y+16),10,fill=accent if i<2 else gold)
            text(150,y+radius+28,label,18)
        text(360,900,'el tiempo crece más deprisa',28)
    elif beat=='cuenta':
        words=['cuatro','cinco','seis','siete','ocho']
        idx=min(4,int(t*4.99))
        if idx:
            text(360,470,words[idx-1],28,muted)
        text(360,600,words[idx],78,gold if idx==4 else 'white')
        text(360,900,'se va hasta ocho',30)
    elif beat=='inviernos':
        sun(360,470,24)
        ring(360,470,90,muted)
        ang=2*math.pi*t
        dot(360+90*math.cos(ang),470-90*math.sin(ang),12,accent)
        lit=min(8,int(t*8)+1)
        for k in range(8):
            dot(150+k*60,760,16,gold if k<lit else '#2c3a58')
        text(360,900,'ocho inviernos, una vuelta',28)
    elif beat=='dibujo':
        sun(360,560,32)
        ring(360,560,180,muted)
        ang=2*math.pi*t
        x,y=360+180*math.cos(ang),560-180*math.sin(ang)
        d.line((360,560,x,y),accent,3)
        dot(x,y,16,accent)
        mark='ocho años' if t>0.98 else f'{t*8:.2f}'.replace('.',',')+' años'
        text(360,860,mark,36,gold)
        text(360,920,'sin escala',20,muted)
    elif beat=='limpio':
        sun(360,560,36)
        ring(360,560,190,'#7d8bb3',3)
        ang=2*math.pi*t
        dot(360+190*math.cos(ang),560-190*math.sin(ang),16,accent)
    elif beat=='respuesta':
        text(360,430,'cuatro',40,muted)
        if t>0.3: d.line((250,430,470,430),gold,5)
        text(360,560,'doce',40,muted)
        if t>0.5: d.line((270,560,450,560),gold,5)
        text(360,730,'ocho',92,gold)
        text(360,900,'ni cuatro, ni doce',28)
    else:
        raise ValueError('Etapa animaciones: escena desconocida')
    return im

def piece(beat,index,pcm,path):
    count=math.ceil(len(pcm)/2000)+6
    with tempfile.TemporaryDirectory() as tmp:
        wav=str(Path(tmp)/'voice.wav')
        with wave.open(wav,'wb') as w:
            w.setparams((1,2,24000,0,'NONE',''))
            w.writeframes(pcm.ljust(count*2000,b'\0'))
        cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x1280','-r','24',
             '-i','pipe:0','-i',wav,'-vf','scale=1080:1920','-c:v','libx264','-threads','2',
             '-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-movflags','+faststart',str(path)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for k in range(count):
                proc.stdin.write(draw_beat(beat,k/(count-1),index).tobytes())
            proc.stdin.close()
            if proc.wait(): raise ValueError('Etapa animaciones: error FFmpeg')
    return count/24

def wrap_line(text,limit=48):
    rows,cur=[],''
    for word in text.split():
        cand=(cur+' '+word).strip()
        if len(cand)>limit and cur:
            rows.append(cur)
            cur=word
        else:
            cur=cand
    if cur: rows.append(cur)
    if not rows or len(rows)>4: raise ValueError('Etapa subtitulos: frase ilegible')
    return rows

def montage(title,lines,clips,dest,key):
    if len(lines)!=len(clips) or len(lines)!=len(BEATS):
        raise ValueError('Etapa subtitulos: no hay una frase por escena')
    total=0.0
    video,texts=[],[]
    for line,clip in zip(lines,clips):
        length=round(float(clip['length']),3)
        if length<=0: raise ValueError('Etapa animaciones: escena sin duración')
        start=round(total,3)
        video.append(dict(asset=dict(type='video',src=clip['url'],volume=1),start=start,length=length,fit='contain'))
        rows=wrap_line(line)
        for i,row in enumerate(rows):
            texts.append(dict(
                asset=dict(type='text',text=row,width=940,height=62,
                           alignment=dict(horizontal='center',vertical='center'),
                           font=dict(family='Clear Sans',size=30,color='#ffffff')),
                start=start,length=length,position='bottom',
                offset=dict(y=round(0.045+(len(rows)-1-i)*0.05,3))))
        total+=length
    shown=json.dumps(texts,ensure_ascii=False)
    for line in lines:
        for row in wrap_line(line):
            if row not in shown: raise ValueError('Etapa subtitulos: falta una frase')
    title_clip=dict(
        asset=dict(type='text',text=title,width=960,height=90,
                   alignment=dict(horizontal='center',vertical='center'),
                   font=dict(family='Clear Sans',size=34,color='#ffffff')),
        start=0,length=round(total,3),position='top',offset=dict(y=-0.03))
    payload=dict(
        timeline=dict(background='#10182d',tracks=[
            dict(clips=[title_clip]),dict(clips=texts),dict(clips=video)]),
        output=dict(format='mp4',resolution='1080',aspectRatio='9:16',fps=24,quality='high'))
    host=os.getenv('SHOTSTACK_HOST','https://api.shotstack.io/edit/v1').rstrip('/')
    headers={'x-api-key':key,'Content-Type':'application/json'}
    created=requests.post(host+'/render',headers=headers,json=payload,timeout=60)
    if created.status_code not in (200,201):
        raise ValueError('Etapa montaje: HTTP '+str(created.status_code))
    rid=(created.json().get('response') or {}).get('id')
    if not rid: raise ValueError('Etapa montaje: sin id')
    deadline=time.time()+480
    status,url='',''
    while time.time()<deadline:
        time.sleep(5)
        got=requests.get(host+'/render/'+rid,headers={'x-api-key':key},timeout=40)
        if not got.ok: raise ValueError('Etapa montaje: consulta HTTP '+str(got.status_code))
        body=got.json().get('response') or {}
        status=body.get('status') or ''
        if status=='done':
            url=body.get('url') or ''
            break
        if status=='failed':
            raise ValueError('Etapa montaje: '+str(body.get('error') or 'falló')[:140])
    else:
        raise ValueError('Etapa montaje: sigue en '+status)
    if not url.startswith('https://'): raise ValueError('Etapa montaje: sin archivo')
    with requests.get(url,timeout=180,stream=True) as dl:
        if not dl.ok: raise ValueError('Etapa montaje: descarga HTTP '+str(dl.status_code))
        with open(dest,'wb') as out:
            for chunk in dl.iter_content(262144):
                if chunk: out.write(chunk)
    return rid
