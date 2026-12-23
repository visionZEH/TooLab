import os
from unittest.mock import Mock,patch
os.environ['QT_QPA_PLATFORM']='offscreen'
import nba_schedule as n
from PyQt5.QtTest import QTest

def run():
    app=n.QApplication([])
    with patch.object(n.App,'setup_tray'),patch.object(n.App,'job'):
        w=n.App()
    w.idx=0
    w.rows=[dict(names=['A','B'],checks={'Main HD':'Ready'},streams={'Main HD':'https://example.org'})]
    w.source='Main HD'
    w.controls()
    b=w.buttons[0]
    with patch.object(n.subprocess,'Popen') as launch:
        launch.return_value.poll.return_value=None
        b.click()
        assert not b.isEnabled() and b.text()=='Opening…' and not b.icon().isNull()
        pix=b.icon().pixmap(16,16).toImage()
        QTest.qWait(160)
        assert b.icon().pixmap(16,16).toImage()!=pix
        w.controls()
        b.click()
        assert launch.call_count==1
        with patch.dict(os.environ,launch.call_args.kwargs['env']):
            n.nba_player.signal_opened()
        QTest.qWait(100)
        assert b.isEnabled() and b.text()=='Watch' and b.icon().isNull()
        launch.side_effect=OSError()
        b.click()
        assert b.isEnabled() and not w.spin.isActive()
        launch.side_effect=None
        launch.return_value.poll.return_value=1
        b.click()
        assert b.isEnabled() and not w.spin.isActive()
    print('Spinner animation, duplicate guard, ready signal and failure recovery passed')

if __name__=='__main__':run()
