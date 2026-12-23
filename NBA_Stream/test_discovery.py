from live_core import candidates,dt,ZoneInfo
game=dict(time=dt.datetime(2026,12,22,11,tzinfo=ZoneInfo('Australia/Sydney')),path='/embed/nba/2026-12-21/nyk-cle')
url='https://media.example/embed/nba/2026-12-21/ny-cle'
exclude=[url+'/away',url+'/home',url+'_540p',url.replace('ny-cle','por-bkn'),url.replace('21','20'),'https://media.example/play',('国内线路',url)]
assert not candidates(exclude,game)
assert candidates(exclude+[('线路T1',url),url],game)=={'Main HD':url}
assert candidates([url.replace('media','old'),('线路T1',url)],game)=={'Main HD':url}
print('Selection passed')
