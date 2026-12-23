from unittest.mock import Mock,patch
from live_core import dt,ZoneInfo,eastern_dates,ip_zone,key
from nba_schedule import games
import requests

def run():
    with patch('requests.get',side_effect=requests.Timeout()):
        assert ip_zone() is None
    with patch('requests.get',side_effect=[Mock(text='Invalid/Zone'),Mock(json=lambda:dict(timezone=dict(id='Asia/Tokyo')))]):
        assert ip_zone().key=='Asia/Tokyo'
    day=dt.date(2026,12,21)
    assert eastern_dates(day,ZoneInfo('America/Los_Angeles'))==[day,day+dt.timedelta(days=1)]
    assert eastern_dates(day,ZoneInfo('Asia/Tokyo'))==[day-dt.timedelta(days=1),day]
    assert eastern_dates(dt.date(2026,11,1),ZoneInfo('America/New_York'))==[dt.date(2026,11,1)]
    assert eastern_dates(day,None)
    def team(code):
        return dict(teamTricode=code,teamName=code,teamId=1,score=0)
    card=dict(gameId='42',gameTimeUtc='2026-12-22T03:00:00Z',awayTeam=team('CHI'),homeTeam=team('DAL'),gameStatus=1,gameStatusText='')
    def fixture(url):
        return dict(selectedDate=url.split('=')[-1],gameCardFeed=dict(modules=[dict(cards=[dict(cardData=card)])]))
    with patch('nba_schedule.official',side_effect=fixture):
        a=games(day,ZoneInfo('America/Los_Angeles'))[0]
        b=games(day+dt.timedelta(days=1),ZoneInfo('Asia/Kolkata'))[0]
        assert a['time'].strftime('%H:%M')=='19:00' and b['time'].strftime('%H:%M')=='08:30'
        assert a['path']==b['path'] and key(a)==key(b) and a['time'].timestamp()==b['time'].timestamp()
    print('Timezone tests passed')

if __name__=='__main__':run()
