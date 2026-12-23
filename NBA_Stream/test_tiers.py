import asyncio
import datetime as dt
from unittest.mock import AsyncMock, MagicMock, patch
import live_core as core

async def scenario():
    now=dt.datetime.now(dt.timezone.utc)
    rows=[dict(path=str(i),state=s,time=now+dt.timedelta(minutes=m))
          for i,(s,m) in enumerate([(1,16),(1,14),(2,0),(1,200),(3,-300),(2,0),(2,0)])]
    urls=['late','soon','live','follow','final','live','cached']
    results=[({'Main HD':url},'') for url in urls]
    api=MagicMock()
    browser=AsyncMock()
    api.chromium.launch=AsyncMock(return_value=browser)
    calls=[]
    async def probe(ctx,url):
        calls.append(url)
        return 'Ready'
    statuses={}
    with patch('playwright.async_api.async_playwright') as start, patch.object(core,'discover',AsyncMock(return_value=results)),patch.object(core,'probe',probe):
        start.return_value.__aenter__.return_value=api
        async def run(only=None):
            return await core.test_sources(rows,lambda i,s,v:statuses.update({i:v}),lambda r:None,reuse={'cached':now.timestamp()+300},followed={'3'},only=only)
        stats=await run()
        assert stats[2:]==(3,1,2),stats
        assert calls==['follow','live','soon'],calls
        assert statuses[0]=='On demand' and statuses[4]=='Final' and statuses[6]=='Ready'
        calls.clear()
        await run('0')
        assert calls[0]=='late' and statuses[0]=='Ready'
    print('Passed priority, expiry window, duplicate URLs, cache and manual check')
if __name__=='__main__':asyncio.run(scenario())
