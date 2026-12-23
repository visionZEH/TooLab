import nba_schedule as n
from tempfile import TemporaryDirectory
from unittest.mock import Mock
app=n.QApplication([])
n.App.job=lambda *args:None
with TemporaryDirectory() as tmp:
 settings=n.QSettings(tmp+'/test.ini',n.QSettings.IniFormat)
 n.QSettings=lambda *args:settings
 w=n.App()
 w.zone_busy=False
 w.refresh()
 w.show()
 app.processEvents()
 print('Tray',w.tray.isVisible(),w.tray.isSystemTrayAvailable(),w.tray.supportsMessages())
 w.tray.showMessage=Mock()
 g=dict(path='test',names=['A','B'],time=w.local_now()+n.dt.timedelta(minutes=6),state=1,logos=['',''])
 w.populate(w.gen,[g])
 g['follow'].click()
 assert len(w.followed)==1 and not w.tray.showMessage.called
 w.close()
 assert not w.isVisible() and w.tray.isVisible()
 g['time']-=n.dt.timedelta(seconds=61)
 w.sync_tips([g])
 w.check_alerts()
 assert w.tray.showMessage.call_count==1
 assert n.json.loads(settings.value('followed'))['test']['sent']
 w.open_alert()
 assert w.isVisible() and w.current=='test'
 w.populate(w.gen,[g])
 g['follow'].click()
 assert not w.followed
 w.quit_app()
 print('Reminder passed')
