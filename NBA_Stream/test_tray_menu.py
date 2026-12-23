import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from unittest.mock import patch
from tempfile import TemporaryDirectory
import nba_schedule as n

def run():
    app=n.QApplication([])
    with TemporaryDirectory() as tmp:
        settings=n.QSettings(tmp+'/settings.ini',n.QSettings.IniFormat)
        with patch.object(n,'QSettings',return_value=settings),patch.object(n.App,'job'):
            w=n.App()
            font=app.font('QMenu')
            for dark,bg in [(False,'#fafafa'),(True,'#292929')]:
                w.apply_menu_theme(dark,font)
                for menu in (w.menu,w.follows):
                    menu.ensurePolished()
                    menu.resize(menu.sizeHint())
                    image=n.QImage(menu.size(),n.QImage.Format_ARGB32)
                    image.fill(n.Qt.transparent)
                    menu.render(image)
                    color=image.pixelColor(2,2)
                    print(menu.title(),image.width(),image.height(),color.name(),color.alpha(),menu.font().family(),menu.font().pointSizeF())
                    assert color.name()==bg and color.alpha()==255
                    assert menu.font().family()==font.family()
                    assert menu.font().pointSizeF()==font.pointSizeF()
            w.quit_app()
if __name__=='__main__':run()
