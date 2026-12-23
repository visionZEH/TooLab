import datetime as dt
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import urllib.request
import webbrowser
import asyncio
import io
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')

def ip_zone():
    import requests
    for url in ('https://ipinfo.io/timezone','https://ipwho.is/?fields=success,timezone.id'):
        try:
            response=requests.get(url,timeout=2,allow_redirects=False)
            response.raise_for_status()
            name=response.text.strip() if url.endswith('/timezone') else response.json()['timezone']['id']
            if isinstance(name,str) and 0<len(name)<=80:
                return ZoneInfo(name)
        except (requests.RequestException,KeyError,TypeError,ValueError,OSError):
            pass
    return None  # astimezone(None) uses the OS timezone at the given instant.


def eastern_dates(day,zone):
    start=dt.datetime.combine(day,dt.time.min,zone).astimezone(ET).date()
    end=dt.datetime.combine(day,dt.time.max,zone).astimezone(ET).date()
    return [start+dt.timedelta(days=i) for i in range((end-start).days+1)]

API = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}&limit=100'
ALIASES = {'NY': 'NYK', 'NO': 'NOP', 'SA': 'SAS', 'GS': 'GSW', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHO': 'PHX'}

def source_url(game, source):
    return game["streams"][source]

from contextlib import suppress
from urllib.parse import urlsplit

import re

LIST_URL='https://www.88kanqiu.tw/match/1/live'
CODES=dict(zip('老鹰 凯尔特人 篮网 黄蜂 公牛 骑士 独行侠 掘金 活塞 勇士 火箭 步行者 快船 湖人 灰熊 热火 雄鹿 森林狼 鹈鹕 尼克斯 雷霆 魔术 76人 太阳 开拓者 国王 马刺 猛龙 爵士 奇才'.split(),
               'atl bos bkn cha chi cle dal den det gsw hou ind lac lal mem mia mil min nop nyk okc orl phi phx por sac sas tor uta was'.split()))
CODES.update({'小牛':'dal','七六人':'phi','黄蜂队':'cha'})

def key(game):
    return (str(game['time'].astimezone(ZoneInfo('Asia/Shanghai')).date()),
            frozenset(game['path'].split('/')[-1].split('-')))


def candidates(urls,game):
    result=[]
    preferred=[]
    for entry in urls:
        label,url=entry if isinstance(entry,(tuple,list)) else ('',entry)
        label=re.sub(r'\s+','',label)
        if re.search(r'国内|國內|中文|国语|國語|普通话|低清|标清|540p|480p|360p',label,re.I):continue
        try:
            u=urlsplit(url)
            if u.scheme!='https' or not u.hostname or u.username or 'embed' not in u.path.lower():continue
            m=re.search(r'/nba/(\d{4}-\d\d-\d\d)/([a-z]{2,3})-([a-z]{2,3})',u.path.lower())
            if m:
                pair=frozenset(ALIASES.get(t.upper(),t).lower() for t in m.groups()[1:])
                if pair!=key(game)[1] or m[1]!=game['path'].split('/')[-2]:continue
            path=u.path.lower().rstrip('/')
            if re.search(r'(?:/|_|-)(?:home|away|[1-6]\d\dp|sd)(?:$|[/_-])',path):continue
            if re.search(r'(?:^|&)(?:feed|view|quality)=(?:home|away|540p?|480p?|360p?|sd)(?:&|$)',u.query.lower()):continue
            if re.search(r'(?:线路|線路)?T1$|原声|原聲|English',label,re.I):preferred.append(url)
            if url not in result:result.append(url)
        except ValueError:continue
    if not result:return {}
    # Prefer a bare matchup over variants, preserving listing order on ties.
    result=preferred+[u for u in result if u not in preferred]
    primary=next((u for u in result if re.search(r'/[a-z]{2,3}-[a-z]{2,3}/?$',urlsplit(u).path.lower())),result[0])
    return {'Main HD':primary}


async def discover(browser,rows,stale):
    ctx=await browser.new_context(accept_downloads=False,service_workers='block')
    async def filter_request(route):
        r=route.request
        if r.resource_type in ('image','media','font','stylesheet') or urlsplit(r.url).hostname!='www.88kanqiu.tw':
            await route.abort()
        else:await route.continue_()
    await ctx.route('**/*',filter_request)
    try:
        page=await ctx.new_page()
        await page.goto(LIST_URL,wait_until='domcontentloaded',timeout=14000)
        items=await page.evaluate(r"""()=>{
          let day='',out=[];
          for(const li of document.querySelectorAll('li.live-list-group-time,li.group-game-item')){
            if(li.matches('.live-list-group-time'))day=li.innerText.match(/\d{4}-\d\d-\d\d/)?.[0];
            else {
              let link=li.querySelector('a[href^="/live/"]');
              if(link && li.querySelector('.game-type')?.textContent.trim()==='NBA')
                out.push([day,Array.from(li.querySelectorAll('.team-name'),x=>x.title.trim()),link.href]);
            }
          }
          return out;
        }""")
        if not items:raise RuntimeError('NBA list unavailable')
        pages={(d,frozenset(CODES.get(t) for t in names)):url for d,names,url in items}
        sem=asyncio.Semaphore(2)
        async def fetch(g):
            url=pages.get(key(g))
            if not url:return {},'Not listed'
            async with sem:
                if stale():return {},'Cancelled'
                tab=await ctx.new_page()
                try:
                    await tab.goto(url,wait_until='domcontentloaded',timeout=12000)
                    links=tab.locator('#livePlaySource a[href]')
                    with suppress(Exception):await links.first.wait_for(state='attached',timeout=6500)
                    found=candidates(await links.evaluate_all('a=>a.map(x=>[x.textContent,x.href])'),g)
                    return found,'No HD main' if await links.count() else 'No lines yet'
                except Exception:return {},'Lookup failed'
                finally:await tab.close()
        return await asyncio.gather(*(fetch(g) for g in rows))
    finally:await ctx.close()


async def probe(ctx,url):
    from nba_player import GUARD
    await ctx.add_init_script(GUARD)
    page=await ctx.new_page()
    async def dismiss(popup):
        with suppress(Exception): await popup.close()
    ctx.on('page',lambda popup: asyncio.create_task(dismiss(popup)))
    res=await page.goto(url,wait_until='domcontentloaded',timeout=13000)
    if res and res.status>=400: return f'HTTP {res.status}'
    with suppress(Exception):
        await page.locator('video').first.wait_for(state='attached',timeout=12000)
    await asyncio.sleep(1.5)
    clicks=0
    previous={}
    reason='No video'
    for tick in range(16):
        if urlsplit(page.url)[:3]!=urlsplit(url)[:3]: return 'Redirected'
        playing=False
        for frame in page.frames:
            if not frame.url.startswith('https://'):continue
            try:
                if tick in (0,3,6):
                    await frame.locator('video').evaluate_all('els=>els.forEach(v=>{v.muted=true;if(v.paused)v.play().catch(()=>{})})')
                videos=await frame.locator('video').evaluate_all("""els=>els.map(v=>[v.currentTime,v.videoWidth,v.videoHeight,v.paused,v.readyState,v.getVideoPlaybackQuality?.().totalVideoFrames,v.currentSrc,v.getBoundingClientRect().width,v.webkitAudioDecodedByteCount,
                    !!(v.matches('.jw-video') && v.closest('.jwplayer')?.querySelector('.jw-controlbar')),
                    !!v.closest('.plyr,.dplayer,.video-js')])""")
            except Exception: continue
            for j,(t,w,h,paused,ready,frames,src,width,audio,jw,other) in enumerate(videos):
                if width<200: continue
                playing |= not paused
                key=(frame,j,src)
                old,n,count=previous.get(key,(t,frames,0))
                moving=not paused and w and h and ready>=2 and t>old+.15 and (frames is None or frames>n)
                count=count+1 if moving else 0
                if count>=2:
                    if other and not jw:return 'Other player'
                    # A changed player can still qualify with an exact main URL.
                    main=re.search(r'/embed/nba/\d{4}-\d{2}-\d{2}/[a-z]{2,3}-[a-z]{2,3}/?$',urlsplit(url).path,re.I)
                    if not (jw or main):return 'Unknown player'
                    if w>=1280 and h>=720 and audio:return 'Ready'
                    reason='Below HD' if w<1280 or h<720 else 'No audio yet'
                previous[key]=(t,frames,count)
        if not playing and clicks<3 and tick>=clicks*3:
            await page.mouse.click(480,300,delay=65)
            clicks+=1
        await asyncio.sleep(1)
    return reason

import time
import logging

def priority(game,followed,now):
    if game['state']==3:return None
    if game['path'] in followed:return 0
    if game['state']==2:return 1
    seconds=game['time'].timestamp()-now.timestamp()
    return 2 if -3600<=seconds<=900 else None


async def test_sources(rows,report,found,stale=lambda:False,reuse=None,followed=(),only=None):
    from playwright.async_api import async_playwright,TimeoutError as BrowserTimeout
    start=time.monotonic()
    log=logging.getLogger('stream_checks')
    async with async_playwright() as p:
        for channel in ('chrome','msedge'):
            try:
                browser=await p.chromium.launch(channel=channel,headless=False,args=['--mute-audio','--disable-renderer-backgrounding','--disable-background-timer-throttling','--autoplay-policy=no-user-gesture-required','--window-position=-30000,-30000','--window-size=960,600','--disable-backgrounding-occluded-windows'])
                break
            except Exception:
                if channel=='msedge': raise
        try:
            results=await discover(browser,rows,stale)
            if stale():return
            found(results)
            now=dt.datetime.now(dt.timezone.utc)
            queue={}
            cached=deferred=0
            for i,(links,_) in enumerate(results):
                rank=priority(rows[i],followed,now)
                for source,url in links.items():
                    if only is not None and rows[i]['path']==only:rank=-1
                    if rank is None:
                        deferred+=1
                        report(i,source,'Final' if rows[i]['state']==3 else 'On demand')
                    elif reuse and reuse.get(url,0)>now.timestamp():
                        cached+=1
                        report(i,source,'Ready')
                    else:
                        queue.setdefault(url,[]).append((rank,i,source))
            elapsed=time.monotonic()-start
            log.info('Discovery %.1fs, %d games, %d probes, %d cached, %d deferred',elapsed,len(rows),len(queue),cached,deferred)
            sem=asyncio.Semaphore(2)
            async def check(url):
                async with sem:
                    if stale():return
                    ctx=None
                    try:
                        ctx=await asyncio.wait_for(browser.new_context(viewport={'width':960,'height':600},accept_downloads=False),8)
                        result=await asyncio.wait_for(probe(ctx,url),45)
                    except (BrowserTimeout,asyncio.TimeoutError):result='Timed out'
                    except Exception as err:
                        result='DNS failed' if 'NAME_NOT_RESOLVED' in str(err) else 'Connection failed'
                    finally:
                        if ctx:
                            with suppress(Exception):await asyncio.wait_for(ctx.close(),4)
                    for _,i,source in queue[url]:report(i,source,result)
            tasks=[asyncio.create_task(check(url)) for url in sorted(queue,key=lambda u:min(queue[u]))]
            while tasks:
                _,tasks=await asyncio.wait(tasks,timeout=.4,return_when=asyncio.FIRST_COMPLETED)
                if stale():
                    for task in tasks:task.cancel()
                    await asyncio.gather(*tasks,return_exceptions=True)
                    return
            return elapsed,time.monotonic()-start,len(queue),cached,deferred
        finally:await browser.close()

def espn_games(day,zone=None):
    results = {}
    for d in eastern_dates(day,zone):
        req = urllib.request.Request(API.format(d.strftime('%Y%m%d')), headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.load(response)
        for event in data.get('events', []):
            stamp = dt.datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
            if stamp.astimezone(zone).date() != day:
                continue
            c = event['competitions'][0]['competitors']
            away = next(x for x in c if x['homeAway'] == 'away')
            home = next(x for x in c if x['homeAway'] == 'home')
            def code(team):
                s = team['team']['abbreviation'].upper()
                return ALIASES.get(s, s).lower()
            slug = code(away) + '-' + code(home)
            event_day = stamp.astimezone(ET).strftime('%Y-%m-%d')
            results[event['id']] = {'id':event['id'],'names':[x['team']['name'] for x in (away,home)],'scores':[x.get('score','–') for x in (away,home)],'state':{'pre':1,'in':2,'post':3}.get(event['status']['type']['state'],1), 'away_logo':away['team'].get('logo',''), 'home_logo':home['team'].get('logo',''), 'time': stamp.astimezone(zone), 'away': away['team']['displayName'],
                'home': home['team']['displayName'], 'status': event['status']['type']['shortDetail'],
                'path': f'/embed/nba/{event_day}/{slug}'}
    return sorted(results.values(), key=lambda x:x['time'])
