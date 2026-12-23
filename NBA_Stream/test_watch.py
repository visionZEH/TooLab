from nba_player import guarded_page, prepare, MEDIA
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True,args=['--autoplay-policy=no-user-gesture-required'])
 page=guarded_page(b,'http://localhost/test')
 page.route('http://localhost/test',lambda r:r.fulfill(content_type='text/html',body="""<body style="margin:0"><script>
 let n=0;
 window.addEventListener('click',()=>{
 n++;window.open('about:blank');if(n!==3)return;
 const c=document.createElement('canvas'),x=c.getContext('2d');
 setInterval(()=>{x.fillText(Date.now(),1,30)},30);
 const v=document.createElement('video');v.muted=true;v.volume=0;document.body.append(v);
 const s=c.captureStream(25),a=new AudioContext(),d=a.createMediaStreamDestination(),o=a.createOscillator();o.connect(d);o.start();s.addTrack(d.stream.getAudioTracks()[0]);v.srcObject=s;
 },true)</script>"""))
 page.goto('http://localhost/test')
 t=prepare(page,16)
 def step():
  s=t.evaluate(MEDIA,[])
  return t.evaluate(MEDIA,page.evaluate('s=>window.__streamUI(s)',s))
 state=step()
 assert not state['paused'] and not state['muted'] and state['volume']>0
 for key,field,expected in [('toggle','paused',True),('toggle','paused',False),
                            ('mute','muted',True),('mute','muted',False),('volume','volume',.5)]:
  page.locator('[data-cmd="'+key+'"]').click(timeout=2000)
  assert abs(step()[field]-expected)<.01
 page.keyboard.press('Space')
 assert step()['paused']
 assert page.evaluate('n')==3 and len(page.context.pages)==1
 print('Watch controls passed')
