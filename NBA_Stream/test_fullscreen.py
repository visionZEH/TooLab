from playwright.sync_api import sync_playwright
from nba_player import guarded_page,Fullscreen,MEDIA
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=False)
 page=guarded_page(b,'http://localhost/test')
 page.route('http://localhost/test',lambda r:r.fulfill(content_type='text/html',body='<div style="transform:scale(.8)"><video></video></div>'))
 page.goto('http://localhost/test')
 t=page.query_selector('video')
 c=page.context.new_cdp_session(page)
 wid=c.send('Browser.getWindowForTarget')['windowId']
 f=Fullscreen(c,wid)
 def step():
  a=page.evaluate('s=>window.__streamUI(s)',dict(t.evaluate(MEDIA,[]),full=f.active))
  f.update(t,a)
 step()
 for key,want in [('button',True),('Escape',False),('f',True),('button',False),('double',True),('double',False)]:
  if key=='button':page.locator('[data-cmd=full]').click(timeout=2500)
  elif key=='double':page.mouse.dblclick(400,300)
  else:page.keyboard.press(key)
  step()
  page.wait_for_timeout(550)
  step()
  size=t.evaluate('v=>[v.offsetWidth,v.offsetHeight,innerWidth,innerHeight]')
  print(key,f.active,size,flush=True)
  assert f.active==want and (size[:2]==size[2:])==want
