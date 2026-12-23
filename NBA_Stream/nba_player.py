import os
import sys
import time
from contextlib import suppress
from urllib.parse import urlsplit
import tkinter as tk
from tkinter import messagebox

# Install before site handlers, including in child frames.
GUARD = r"""
(() => {
  Object.defineProperty(window,'open',{value:()=>null, configurable:false,writable:false});
  if(window!==top)return;
  let host, bar, slider, timer, dragging=false, cmds=[];
  const send=c=>cmds.push(c);
  function wake(){
    bar.style.opacity=1;
    clearTimeout(timer);
    timer=setTimeout(()=>bar.style.opacity=0,3000);
  }
  function full(){
    send('full');
  }
  function volume(x){
    const r=slider.getBoundingClientRect();
    send(Math.min(1,Math.max(0,(x-r.left)/r.width)));
  }
  function intercept(e){
    if(!host)return;
    e.stopImmediatePropagation();
    if(e.cancelable)e.preventDefault();
    wake();
    const a=e.composedPath().find(n=>n.dataset?.cmd)?.dataset.cmd;
    if(e.type==='pointerdown' && a==='volume'){dragging=true;volume(e.clientX)}
    if(e.type==='pointermove' && dragging)volume(e.clientX);
    if(['pointercancel','pointerup'].includes(e.type))dragging=false;
    if(e.type==='dblclick' && !a)full();
    if(e.type==='click' && a && a!=='volume')a==='full'?full():send(a);
    if(e.type==='keydown'){
      const c={Space:'toggle',KeyM:'mute',KeyF:'full',Escape:'exit',ArrowUp:'up',ArrowDown:'down'}[e.code];
      if(c && (!e.repeat||['up','down'].includes(c)))c==='full'?full():send(c);
    }
  }
  for(const t of 'pointerdown pointerup pointermove pointercancel mousedown mouseup mousemove click auxclick dblclick contextmenu keydown keypress keyup touchstart touchend'.split(' '))
    window.addEventListener(t,intercept,{capture:true,passive:false});
  window.__streamUI=(state)=>{
    if(!host){
      host=document.createElement('div');
      host.style.cssText='all:initial!important;position:fixed!important;inset:0!important;z-index:2147483647!important;pointer-events:auto!important;touch-action:none!important';
      const root=host.attachShadow({mode:'open'});
      root.innerHTML='<style>section{position:absolute;bottom:0;left:0;right:0;display:flex;align-items:center;gap:16px;padding:40px 22px 18px;background:linear-gradient(transparent,#000d);transition:opacity .2s;font:14px Arial;color:white}button{background:none;border:0;color:white;font:bold 14px Arial;cursor:pointer;padding:10px}input{accent-color:white;width:130px;cursor:pointer}span{flex:1}</style><section><button data-cmd="toggle"></button><button data-cmd="mute"></button><input aria-label="Volume" data-cmd="volume" type="range" max="100"><span></span><button data-cmd="full">Fullscreen</button></section>';
      bar=root.querySelector('section');slider=root.querySelector('input');wake();
    }
    if(!host.isConnected)document.documentElement.append(host);
    bar.lastElementChild.textContent=state.full?'Exit fullscreen':'Fullscreen';
    bar.children[0].textContent=state.paused?'Play':'Pause';
    bar.children[1].textContent=state.muted?'Unmute':'Mute';
    slider.value=Math.round(state.volume*100);
    bar.children[3].textContent=state.muted?'Muted':slider.value+'%';
    return cmds.splice(0);
  };
})();
"""

MEDIA = r"""(v,actions)=>{
  for(const a of actions){
    if(a==='start'){v.muted=false;if(!v.volume)v.volume=.8;if(v.paused)v.play().catch(()=>{})}
    if(a==='toggle'){if(v.paused)v.play().catch(()=>{});else v.pause()}
    if(a==='mute'){v.muted=!v.muted;if(!v.volume)v.volume=.5}
    if(typeof a==='number'||a==='up'||a==='down'){
      v.volume=typeof a==='number'?a:Math.min(1,Math.max(0,v.volume+(a==='up'?.05:-.05)));
      v.muted=!v.volume;
    }
  }
  return {paused:v.paused,muted:v.muted,volume:v.volume,time:v.currentTime,
    frames:v.getVideoPlaybackQuality?.().totalVideoFrames,ready:v.readyState>=2&&v.videoWidth>0};
}"""


def video(page):
    best, area = None, 0
    for frame in page.frames:
        with suppress(Exception):
            for v in frame.query_selector_all('video'):
                box = v.bounding_box()
                if box and box['width']*box['height'] > area:
                    best, area = v, box['width']*box['height']
    return best


def prepare(page, timeout=26):
    start = time.monotonic()
    target = None
    old = None
    clicks = moving = 0
    next_click = start + 2
    while time.monotonic()-start < timeout and not page.is_closed():
        if target is None:
            target = video(page)
        if target:
            try:
                state = target.evaluate(MEDIA, ['start'])
                advancing = (old and state['ready'] and not state['paused'] and
                    state['time'] > old['time'] and (state.get('frames') is None or
                    state['frames'] > old['frames']))
                moving = moving+1 if advancing else 0
                old = state
                if moving >= 3 and not state['muted'] and state['volume'] > 0:
                    page.evaluate('s=>window.__streamUI(s)', state)
                    return target
            except Exception:
                if page.is_closed(): break
                target = old = None
                moving = 0
        if clicks < 3 and time.monotonic() >= next_click and not moving and (
                not old or old['paused'] or not old['ready']):
            w,h = page.evaluate('()=>[innerWidth,innerHeight]')
            page.mouse.click(w/2,h/2,delay=60)
            clicks += 1
            next_click = time.monotonic()+3
            target = old = None
        page.wait_for_timeout(350)
    raise RuntimeError('No moving video with sound enabled. Try another stream or Open in browser.')


def guarded_page(browser, url):
    ctx = browser.new_context(no_viewport=True, accept_downloads=False, service_workers='block')
    ctx.add_init_script(GUARD)
    page = ctx.new_page()
    def close_extra(p):
        with suppress(Exception): p.close()
    ctx.on('page', close_extra)
    def route(r):
        req = r.request
        if req.is_navigation_request() and req.frame == page.main_frame:
            a,b = urlsplit(req.url), urlsplit(url)
            if (a.scheme,a.netloc,a.path.rstrip('/')) != (b.scheme,b.netloc,b.path.rstrip('/')):
                return r.abort()
        r.continue_()
    ctx.route('**/*',route)
    return page


FIT = r"""(el,on)=>{
  for(let n=el;n;n=n.parentElement){
    if(on)n.setAttribute('data-stream-fit',n===el?'media':'parent');
    else n.removeAttribute('data-stream-fit');
  }
  let style=document.getElementById('stream-fit-style');
  if(on&&!style){
    style=document.createElement('style');
    style.id='stream-fit-style';
    style.textContent=`
      [data-stream-fit=parent]{transform:none!important;filter:none!important;contain:none!important;perspective:none!important;clip-path:none!important;overflow:visible!important;opacity:1!important;isolation:auto!important;z-index:auto!important}
      [data-stream-fit=media]{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;max-width:none!important;max-height:none!important;object-fit:contain!important;transform:none!important;border:none!important;margin:0!important;padding:0!important;background:black!important;z-index:2147483646!important}`;
    document.documentElement.append(style);
  }
}"""


def fit_video(target, on):
    target.evaluate(FIT,on)
    frame=target.owner_frame()
    while frame and frame.parent_frame:
        frame.frame_element().evaluate(FIT,on)
        frame=frame.parent_frame


class Fullscreen:
    def __init__(self, cdp, wid):
        self.cdp, self.wid = cdp, wid
        self.active = False
        self.target = None

    def update(self, target, actions):
        bounds=self.cdp.send('Browser.getWindowBounds',{'windowId':self.wid})['bounds']
        active=bounds['windowState']=='fullscreen'
        if 'full' in actions or ('exit' in actions and active):
            want='normal' if active else 'fullscreen'
            self.cdp.send('Browser.setWindowBounds',{'windowId':self.wid,'bounds':{'windowState':want}})
            active=not active
        if active!=self.active or (active and target!=self.target):
            fit_video(target,active)
            self.active,self.target=active,target
        return active


def signal_opened():
    import _winapi
    token=os.environ.pop('NBA_STREAM_OPEN_EVENT','')
    if not token:return
    with suppress(OSError):
        handle=_winapi.OpenEventW(2,False,'Local\\NBAStream-'+token)
        try:_winapi.SetEvent(handle)
        finally:_winapi.CloseHandle(handle)


def run(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        channel = 'chrome' if os.path.isfile(r'C:\Program Files\Google\Chrome\Application\chrome.exe') else 'msedge'
        browser = p.chromium.launch(channel=channel,headless=False,
            ignore_default_args=['--disable-popup-blocking'],
            args=['--window-position=-30000,-30000','--window-size=1100,720',
                  '--autoplay-policy=no-user-gesture-required'])
        page = guarded_page(browser,url)
        try:
            page.goto(url,wait_until='domcontentloaded',timeout=25000)
            target = prepare(page)
            cdp = page.context.new_cdp_session(page)
            window = cdp.send('Browser.getWindowForTarget')
            cdp.send('Browser.setWindowBounds', {'windowId':window['windowId'],
                     'bounds':{'left':100,'top':80,'width':1100,'height':720}})
            page.bring_to_front()
            signal_opened()
            fullscreen = Fullscreen(cdp, window["windowId"])
            actions = []
            while not page.is_closed():
                if not target.evaluate('v=>v.isConnected'):
                    target = prepare(page)
                state = target.evaluate(MEDIA,actions)
                state['full'] = fullscreen.update(target,actions)
                actions = page.evaluate('s=>window.__streamUI(s)',state)
                page.wait_for_timeout(75)
        except Exception:
            if not page.is_closed() and browser.is_connected(): raise
        finally:
            with suppress(Exception): browser.close()


def main():
    try: run(sys.argv[1])
    except Exception as exc:
        signal_opened()
        root=tk.Tk()
        root.withdraw()
        messagebox.showerror('Playback failed',str(exc)[:350])
        root.destroy()


if __name__ == '__main__':
    main()
