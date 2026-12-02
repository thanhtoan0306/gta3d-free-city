from __future__ import annotations
import argparse, json, os, re, subprocess, sys, threading, time, uuid, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
os.environ.setdefault('HF_HUB_DISABLE_IMPLICIT_TOKEN', '1')
BASE = Path(__file__).resolve().parent
WORK = BASE / 'projects'
WORK.mkdir(exist_ok=True)
FFMPEG = None
FW_CACHE = Path.home() / '.cache/huggingface/hub/models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots'
FW_MATCHES = list(FW_CACHE.glob('*/model.bin'))
FW_MODEL = FW_MATCHES[0].parent if FW_MATCHES else Path('large-v3-turbo')
TTS_MODEL = Path.home() / '.cache/huggingface/hub/models--pnnbao-ump--VieNeu-TTS-v3-Turbo/snapshots/61b85e3d937fbbacb387714180e8182823512523'
CODEC_MODEL = Path.home() / '.cache/huggingface/hub/models--OpenMOSS-Team--MOSS-Audio-Tokenizer-Nano-ONNX/snapshots'
TTS_GRAPH = TTS_MODEL / 'onnx_update'
_CODEC_MATCHES = list(CODEC_MODEL.glob('*/moss_audio_tokenizer_decode_full.onnx'))
CODEC_DIR = _CODEC_MATCHES[0].parent if _CODEC_MATCHES else None


def ffmpeg_path():
    global FFMPEG
    if FFMPEG: return FFMPEG
    try:
        import imageio_ffmpeg
        FFMPEG=imageio_ffmpeg.get_ffmpeg_exe()
        return FFMPEG
    except Exception: pass
    from shutil import which
    FFMPEG=which('ffmpeg')
    if not FFMPEG: raise RuntimeError('Không tìm thấy FFmpeg. Chạy: python -m pip install imageio-ffmpeg')
    return FFMPEG


def run(args, timeout=3600):
    p=subprocess.run([str(x) for x in args],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-3500:])
    return p.stdout


def probe(path):
    result=subprocess.run([ffmpeg_path(),'-hide_banner','-i',str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    text=result.stderr
    d=re.search(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)',text)
    vm=re.search(r'Stream #.*?Video:.*?(\d{2,5})x(\d{2,5})',text)
    if not d: raise RuntimeError('Không đọc được thông tin video. Kiểm tra file MP4.')
    duration=int(d[1])*3600+int(d[2])*60+float(d[3])
    return {'duration':duration,'width':int(vm[1]) if vm else 720,'height':int(vm[2]) if vm else 1280,'has_audio':'Audio:' in text}


def analyze(video, title=''):
    from faster_whisper import WhisperModel
    info=probe(video)
    model_path=str(FW_MODEL) if FW_MODEL.exists() else 'large-v3-turbo'
    try: model=WhisperModel(model_path,device='cuda',compute_type='int8_float16',local_files_only=True)
    except Exception as first_error:
        if model_path == 'large-v3-turbo' and FW_MODEL.exists():
            model_path=str(FW_MODEL)
        model=WhisperModel(model_path,device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
    # If CUDA libraries are incomplete, transparently fall back to CPU.
    subs=[]
    try:
        segments, meta=model.transcribe(str(video),language='vi',task='transcribe',beam_size=3,vad_filter=True,word_timestamps=False,condition_on_previous_text=False)
        for s in segments:
            text=' '.join(s.text.split())
            if text: subs.append({'start':round(s.start,2),'end':round(s.end,2),'text':text})
    except Exception:
        del model
        import gc; gc.collect()
        model=WhisperModel(str(FW_MODEL),device='cpu',compute_type='int8',cpu_threads=6,local_files_only=True)
        segments, meta=model.transcribe(str(video),language='vi',task='transcribe',beam_size=3,vad_filter=True,word_timestamps=False,condition_on_previous_text=False)
        for s in segments:
            text=' '.join(s.text.split())
            if text: subs.append({'start':round(s.start,2),'end':round(s.end,2),'text':text})
    finally:
        del model
    if not subs: raise RuntimeError('Không nhận diện được lời nói trong video.')
    audio=WORK/'audio'; audio.mkdir(exist_ok=True)
    job=audio/f'{uuid.uuid4().hex}.wav'
    run([ffmpeg_path(),'-y','-i',str(video),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(job)])
    project={'title':title or Path(video).stem,'source':str(video),'duration':info['duration'],'width':info['width'],'height':info['height'],'segments':subs,'voice_audio':str(job),'status':'ready'}
    pid=uuid.uuid4().hex[:10]
    save_project(pid,project)
    return {'id':pid,**project}


def project_path(pid):
    if not re.fullmatch(r'[a-f0-9]{10}',pid): raise ValueError('Mã dự án không hợp lệ')
    return WORK/f'{pid}.json'

def save_project(pid,p): project_path(pid).write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
def load_project(pid): return json.loads(project_path(pid).read_text(encoding='utf-8'))


def render(pid, payload):
    p=load_project(pid)
    if payload.get('title') is not None: p['title']=str(payload['title'])[:120]
    if payload.get('segments'):
        cleaned=[]
        for s in payload['segments'][:500]:
            text=str(s.get('text','')).strip()[:400]
            if text: cleaned.append({'start':max(0,float(s.get('start',0))),'end':max(0,float(s.get('end',0))),'text':text})
        if not cleaned: raise ValueError('Thêm ít nhất một đoạn lời dẫn trước khi xuất video.')
        p['segments']=cleaned
    if p.get('segments'):
        end=max(float(s['end']) for s in p['segments'])
        p['duration']=max(float(p.get('duration',0)),end)
    if payload.get('voice_audio'): p['voice_audio']=payload['voice_audio']
    voice=payload.get('voice','preset')
    if voice not in ('preset','original'):
        raise ValueError('Ch? ?? audio kh?ng h?p l?.')
    out=WORK/f'{pid}_final.mp4'; wav=WORK/f'{pid}_voice.wav'
    p['status']='rendering'; save_project(pid,p)
    if voice=='original' and Path(p.get('voice_audio','')).exists():
        narration=p['voice_audio']
    else:
        from vieneu import Vieneu
        if voice=='clone':
            raise RuntimeError('Clone giọng nguồn đang tắt trong bản này; hãy chọn giọng VieNeu preset hoặc giữ audio gốc.')
        backend='onnx' if not _torch_cuda() else 'auto'
        if backend=='onnx' and TTS_GRAPH.exists() and (CODEC_DIR is None or not (CODEC_DIR/'moss_audio_tokenizer_decode_full.onnx').exists()):
            raise RuntimeError('Thiếu model giải mã codec VieNeu trong Hugging Face cache.')
        tts=Vieneu('v3turbo',device='auto',backend=backend,precision='fp32',threads=4,max_batch_size=4,
                   onnx_dir=str(TTS_GRAPH) if backend=='onnx' and TTS_GRAPH.exists() else None,
                   codec_dir=str(CODEC_DIR) if backend=='onnx' and CODEC_DIR else None,
                   moss_tokenizer=str(CODEC_DIR.parent) if backend=='onnx' and CODEC_DIR else 'OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX')
        voice_id=voice if voice not in ('preset','original','clone') else None
        reference_audio=None
        presets=tts.list_preset_voices()
        if voice=='clone':
            voice_id=None
        elif not voice_id and presets: voice_id=presets[0][1]
        pieces=[]; rate=48000
        import numpy as np, soundfile as sf
        gap=np.zeros(int(rate*.22),dtype=np.float32)
        for s in p['segments']:
            a=tts.infer(s['text'],voice=voice_id,ref_audio=reference_audio,apply_watermark=True,denoise=False if backend=='onnx' else True)
            if len(a): pieces.extend([np.asarray(a,dtype=np.float32),gap])
        if not pieces: raise RuntimeError('TTS không tạo được giọng đọc. Kiểm tra model VieNeu local.')
        sf.write(str(wav),np.concatenate(pieces),rate,subtype='PCM_16')
        narration=str(wav)
    try:
        make_video(p,out,narration)
        p['output']=str(out); p['status']='done'; save_project(pid,p)
    except Exception:
        p['status']='ready'; save_project(pid,p); raise
    return {'output':str(out),'size':out.stat().st_size,'duration':p['duration']}


def _torch_cuda():
    try:
        import torch
        return torch.cuda.is_available()
    except Exception: return False


def ass_time(t):
    t=max(0,float(t)); h=int(t//3600); m=int(t%3600//60); sec=t%60
    return f'{h}:{m:02d}:{sec:05.2f}'

def ass_escape(s): return s.replace('\\','\\\\').replace('{','\\{').replace('}','\\}').replace('\n','\\N')

def make_video(p,out,narration):
    w,h=720,1280; events=[]
    title=ass_escape(p['title'][:65])
    events.append((0,min(5,p['duration']),'{\\an8\\fs31\\c&H77F0D0&\\b1}'+title))
    for s in p['segments']:
        text=ass_escape(s['text'])
        if len(text)>90: text=text[:88].rsplit(' ',1)[0]+'…'
        events.append((min(s['start'],p['duration']),min(max(s['end'],s['start']+1.2),p['duration']),text))
    ass='''[Script Info]\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: Default,Roboto,38,&H00FFFFFF,&H0000FFFF,&HCC050810,&H96050A12,1,0,0,0,100,100,0,0,1,3,1,2,64,64,130,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'''
    for start,end,text in events:
        if end<=start: end=start+1.2
        ass+=f'Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}\n'
    assfile=WORK/f'{Path(out).stem}.ass'; assfile.write_text(ass,encoding='utf-8-sig')
    ass_arg=str(assfile).replace('\\','/').replace(':','\\:').replace("'","\\'")
    # Minimalist, code-generated animated timeline graphic. Source footage is used only as a soft blurred texture;
    # all timeline labels and subtitles are original overlays built from the transcribed video.
    filt=(f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,boxblur=22:2,eq=brightness=-0.34:saturation=0.48," 
          f"drawbox=x=44:y=130:w=3:h=1010:color=0x1f4c55@0.8:t=fill," 
          f"drawbox=x=42:y=150:w=636:h=90:color=0x101925@0.83:t=fill," 
          f"ass='{ass_arg}'")
    dur=max(1.0,float(p['duration']))
    run([ffmpeg_path(),'-y','-hide_banner','-loglevel','error','-stream_loop','-1','-i',str(p['source']),'-i',str(narration),'-filter_complex',f"[0:v]{filt}[v]",'-map','[v]','-map','1:a','-t',str(dur),'-r','30','-c:v','libx264','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-af','apad','-movflags','+faststart',str(out)])

HTML='''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Storyforge Local</title><style>
:root{color-scheme:dark;font-family:Roboto,"Segoe UI",system-ui,-apple-system,Arial,sans-serif}*{box-sizing:border-box}body{margin:0;background:#080e12;color:#e8f0f3}.app{max-width:1120px;margin:32px auto;padding:0 22px}.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:22px}.brand{font-size:22px;font-weight:750;letter-spacing:-.4px}.brand i{color:#5fe0bd;font-style:normal}.local{font-size:12px;color:#78d9be;border:1px solid #235344;padding:8px 12px;border-radius:99px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.card{background:#10191f;border:1px solid #203038;border-radius:15px;padding:20px}.card h2{font-size:15px;margin:0 0 15px}.muted{font-size:12px;color:#92a4aa;line-height:1.65}input,textarea,select{background:#091116;color:#e9f2f4;border:1px solid #2a3b40;border-radius:8px;padding:11px;width:100%;font:inherit;font-size:13px}input[type=file]{padding:9px}.row{display:flex;gap:10px;margin:12px 0}.row>*{flex:1}button{background:#5fe0bd;color:#08201a;font-weight:700;border:0;border-radius:8px;padding:11px 15px;font:inherit;cursor:pointer}button.secondary{background:#1b3034;color:#c4ebe0}button:disabled{opacity:.5;cursor:wait}.actions{display:flex;gap:10px;align-items:center;margin-top:13px}.status{font-size:12px;color:#a5babd;white-space:pre-wrap;line-height:1.6}.script{min-height:390px;line-height:1.65;resize:vertical}.small{font-size:11px;color:#82979e;margin:10px 0}.preview{width:100%;background:#05090c;border-radius:9px;max-height:480px}.timeline{max-height:510px;overflow:auto}.segment{padding:8px 0;border-bottom:1px solid #1a292e;font-size:12px}.segment b{color:#62ddba}.output{word-break:break-all;font-size:12px;color:#79e1c1}.wide{grid-column:1/-1}@media(max-width:760px){.grid{grid-template-columns:1fr}.wide{grid-column:auto}.app{margin:15px auto;padding:0 12px}.card{padding:16px}}</style></head><body><main class="app"><header class="top"><div><div class="brand">STORYFORGE <i>LOCAL</i></div><div class="muted">Video mới từ nguồn của bạn · xử lý trên máy · xuất MP4 dọc 720p</div></div><span class="local">● LOCAL · KHÔNG GỬI LÊN CLOUD</span></header><section class="grid"><article class="card"><h2>01 · Chọn video nguồn</h2><input id="file" type="file" accept="video/*"><input id="title" placeholder="Tiêu đề video (tuỳ chọn)" style="margin-top:10px"><div class="actions"><button id="analyze">Phân tích video</button><span class="status" id="status">Whisper nhận diện tiếng Việt; VieNeu đọc lời dẫn ngay trên máy.</span></div><div class="small">Dự án mẫu xử lý video tối đa ~10 phút để đảm bảo tốc độ & RAM.</div></article><article class="card"><h2>02 · Xem trước nguồn và mốc nhận diện</h2><video id="preview" class="preview" controls playsinline></video><div id="timeline" class="timeline muted" style="margin-top:9px">Chưa có dự án.</div></article><article class="card wide"><h2>03 · Chỉnh sửa kịch bản lời dẫn</h2><div class="muted" style="margin-bottom:10px">Nội dung được chép từ video nguồn; chỉnh sửa trực tiếp trước khi tạo video. Mỗi dòng là một đoạn phụ đề/lời đọc.</div><textarea class="script" id="script" placeholder="Chọn video rồi bấm Phân tích video để nhận diện kịch bản…"></textarea><div class="row"><select id="voice"><option value="preset">Giọng tiếng Việt VieNeu (preset)</option><option value="original">Giữ giọng và nhạc nguồn</option></select><button id="render">TẠO VIDEO MP4</button></div><div class="status" id="renderstatus">Thời lượng xuất bám theo video gốc. Lần chạy đầu nạp model có thể tốn thêm thời gian; lần sau chạy offline.</div><div id="download" style="margin-top:12px"></div></article></section></main><script>
let project=null,segments=[];const $=id=>document.getElementById(id);function time(s){s=Math.floor(s);return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}function setbusy(b){$('analyze').disabled=b;$('render').disabled=b}function show(){ $('script').value=segments.map(s=>s.text).join('\\n');$('timeline').innerHTML=segments.map(s=>`<div class="segment"><b>${time(s.start)}</b> · ${s.text.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}</div>`).join('') }
$('file').onchange=()=>{let f=$('file').files[0];if(f){$('preview').src=URL.createObjectURL(f);$('title').value=f.name.replace(/\\.[^.]+$/,'')}};
$('analyze').onclick=async()=>{const f=$('file').files[0];if(!f)return alert('Hãy chọn video nguồn trước.');if(f.size>1500e6)return alert('File giới hạn 1.5 GB.');setbusy(true);$('status').textContent='Đang chép lời offline bằng Whisper…';try{let r=await new Promise((resolve,reject)=>{let x=new XMLHttpRequest();x.open('POST','/analyze');x.upload.onprogress=e=>{if(e.lengthComputable)$('status').textContent=`?ang ch?p video l?n ?ng d?ng local? ${Math.round(100*e.loaded/e.total)}%`};x.onload=()=>{try{resolve({ok:x.status>=200&&x.status<300,json:async()=>JSON.parse(x.responseText)})}catch(e){reject(e)}};x.onerror=()=>reject(Error('Kh?ng k?t n?i ???c ?ng d?ng local.'));let fd=new FormData();fd.append('video',f);fd.append('title',$('title').value);x.send(fd)});let d=await r.json();if(!r.ok)throw Error(d.error);project=d.id;segments=d.segments;show();$('status').textContent=`Phân tích xong · ${segments.length} đoạn · ${Math.round(d.duration)} giây · ${d.width}×${d.height}`;$('renderstatus').textContent='Đã sẵn sàng. Bạn có thể sửa nội dung rồi xuất MP4.'}catch(e){$('status').textContent='Lỗi: '+e.message}finally{setbusy(false)}};
$('script').oninput=()=>{if(!project)return;let lines=$('script').value.split(/\\n+/).map(x=>x.trim()).filter(Boolean);if(lines.length===segments.length)segments=segments.map((s,i)=>({...s,text:lines[i]}));else if(lines.length){let duration=segments.at(-1)?.end||60;segments=lines.map((text,i)=>({text,start:i*duration/lines.length,end:(i+1)*duration/lines.length}))}};
$('render').onclick=async()=>{if(!project)return alert('Hãy phân tích video trước.');setbusy(true);$('renderstatus').textContent='Đang tạo giọng đọc và dựng video… không đóng ứng dụng.';$('download').textContent='';try{let r=await fetch('/render',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:project,title:$('title').value,segments,voice:$('voice').value})});let d=await r.json();if(!r.ok)throw Error(d.error);$('renderstatus').textContent=`Hoàn tất · ${Math.round(d.duration)} giây · ${(d.size/1048576).toFixed(1)} MB`;$('download').innerHTML=`<a class="output" href="/download/${project}" download>Tải MP4: ${d.output}</a>`}catch(e){$('renderstatus').textContent='Lỗi: '+e.message}finally{setbusy(false)}};
</script></body></html>'''

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        u=urlparse(self.path).path
        if u=='/':
            b=HTML.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
        m=re.fullmatch(r'/download/([a-f0-9]{10})',u)
        if m:
            f=WORK/f'{m[1]}_final.mp4'
            if not f.exists(): self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type','video/mp4');self.send_header('Content-Disposition',f'attachment; filename="{m[1]}_story.mp4"');self.send_header('Content-Length',str(f.stat().st_size));self.end_headers()
            with f.open('rb') as r:
                while chunk:=r.read(1024*1024): self.wfile.write(chunk)
            return
        self.send_error(404)
    def do_POST(self):
        try:
            if self.path=='/analyze':
                n=int(self.headers.get('Content-Length','0'))
                if n<=0 or n>1600*1024*1024: return self.reply({'error':'Dung lượng video không hợp lệ hoặc vượt 1.5 GB.'},413)
                import cgi, io
                env={'REQUEST_METHOD':'POST','CONTENT_TYPE':self.headers.get('Content-Type',''),'CONTENT_LENGTH':str(n)}
                fs=cgi.FieldStorage(fp=io.BytesIO(self.rfile.read(n)),headers=self.headers,environ=env,keep_blank_values=True)
                item=fs['video']; ext=Path(item.filename or 'input.mp4').suffix.lower() or '.mp4'
                src=WORK/f'{uuid.uuid4().hex}{ext}'; src.write_bytes(item.file.read())
                title=fs.getfirst('title','')
                try:
                    result=analyze(src,title)
                finally:
                    try: src.unlink()
                    except OSError: pass
                result.pop('source',None); result.pop('voice_audio',None)
                return self.reply(result)
            if self.path=='/render':
                n=int(self.headers.get('Content-Length','0'));data=json.loads(self.rfile.read(n))
                return self.reply(render(data['id'],data))
            self.send_error(404)
        except Exception as e:
            return self.reply({'error':str(e)[-3000:]},500)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    print(f'Storyforge Local ready: http://127.0.0.1:{args.port}',flush=True)
    try: threading.Timer(1.0, lambda: webbrowser.open(f'http://127.0.0.1:{args.port}')).start();server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
