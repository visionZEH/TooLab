from live_core import *
from PyQt5.QtWidgets import *
from PyQt5.QtNetwork import QLocalSocket, QLocalServer
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtSvg import QSvgRenderer
import nba_player,requests,re,concurrent.futures
from pathlib import Path

ROOT=Path(sys.executable if getattr(sys,'frozen',False) else __file__).parent
HEAD={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36','Referer':'https://www.nba.com/','Accept':'application/json, text/plain, */*'}
def official(url):
    r=requests.get(url,headers=HEAD,timeout=8)
    r.raise_for_status()
    return json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',r.text,re.S)[1])['props']['pageProps']
def games(day,zone=None):
    try:
        out={}
        for date in eastern_dates(day,zone):
            data=official(f'https://www.nba.com/games?date={date}')
            if data['selectedDate']!=str(date) or data.get('hasError'): raise ValueError()
            for mod in data['gameCardFeed']['modules']:
                for card in mod.get('cards',[]):
                    g=card.get('cardData',{})
                    if not g.get('gameId'):continue
                    t=dt.datetime.fromisoformat(g['gameTimeUtc']).astimezone(zone)
                    if t.date()!=day:continue
                    teams=[g['awayTeam'],g['homeTeam']]
                    a,b=[x['teamTricode'].lower() for x in teams]
                    gid=g['gameId']
                    out[gid]=dict(id=gid,time=t,names=[x['teamName'] for x in teams],scores=[x['score'] for x in teams],state=g['gameStatus'],status=g['gameStatusText'],logos=[f"https://cdn.nba.com/logos/nba/{x['teamId']}/primary/L/logo.svg" for x in teams],url=f'https://www.nba.com/game/{a}-vs-{b}-{gid}/box-score',path=f'/embed/nba/{t.astimezone(ET):%Y-%m-%d}/{a}-{b}')
        if out:return sorted(out.values(),key=lambda g:g['time'])
    except Exception:pass
    return espn_games(day,zone)
import logging
from logging.handlers import RotatingFileHandler
log=logging.getLogger("games")
log.setLevel(logging.INFO)
log.addHandler(RotatingFileHandler(ROOT/"games.log",maxBytes=256000,backupCount=1,encoding="utf-8"))

def player_record(p):
    p=dict(p)
    full=' '.join(str(p.get(k) or '').strip() for k in ('firstName','familyName')).strip()
    p['name']=p.get('name') or full or p.get('nameI') or p.get('playerSlug','').replace('-',' ').title() or 'Unknown player'
    stats=p.get('statistics')
    if not isinstance(stats,dict):stats={}
    p['statistics']=stats
    if p.get('played') is None:
        p['played']=int(bool(re.search('[1-9]',str(stats.get('minutes') or ''))))
    return p

def roster(g):
    if 'url' in g:
        game=official(g['url'])['game']
        if game['gameId']!=g['id']:raise ValueError()
        return [[player_record(p) for p in ((game.get(k) or {}).get('players') or []) if isinstance(p,dict)] for k in ('awayTeam','homeTeam')]
    data=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+g['id'],timeout=10).json()
    teams={}
    for group in data.get('boxscore',{}).get('players',[]):
        teams[group['team']['displayName']]=[dict(name=a['athlete']['displayName'],jerseyNum=a['athlete'].get('jersey',''),starter=int(bool(a.get('starter'))),played=int(not a.get('didNotPlay',True)),photo=a['athlete'].get('headshot',{}).get('href')) for st in group.get('statistics',[]) for a in st.get('athletes',[])]
    return [teams.get(g[k],[]) for k in ('away','home')]
def box(parent=None,h=False,pad=0,gap=0):
    w=QFrame(); l=(QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(*([pad]*4 if isinstance(pad,int) else pad));l.setSpacing(gap)
    if parent is not None:parent.addWidget(w)
    return w,l
def label(l,s,size=13,bold=False,color='#172130',font='Segoe UI',stretch=0):
    w=QLabel(str(s));w.setTextFormat(Qt.PlainText)
    w.setProperty('tone',{'white':'white','#c2cbda':'header','#c81838':'live','#087448':'good','#165cb8':'accent','#172130':'main','#101927':'main'}.get(color,'soft'))
    w.setStyleSheet(f'font:{"bold" if bold else "normal"} {size}px "{font}";background:transparent;border:none')
    l.addWidget(w,stretch);return w
def btn(l,s,fn,primary=False):
    b=QPushButton(s);b.setCursor(Qt.PointingHandCursor);b.clicked.connect(lambda:fn());l.addWidget(b)
    if s in ('‹','›'):b.setFixedSize(30,34);b.setObjectName('arrow')
    if s=='Watch':b.setMinimumHeight(40)
    if primary:b.setObjectName('primary')
    return b
def scroll(l):
    sc=QScrollArea();sc.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored);sc.setWidgetResizable(True);sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);l.addWidget(sc,1);return sc
def fade(w):
    fx=QGraphicsOpacityEffect(w);w.setGraphicsEffect(fx)
    anim=QPropertyAnimation(fx,b'opacity',w);anim.setDuration(195);anim.setStartValue(.35);anim.setEndValue(1);anim.setEasingCurve(QEasingCurve.OutCubic);anim.finished.connect(lambda:w.setGraphicsEffect(None));w.anim=anim;anim.start()
class Card(QFrame):
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.pick()
class App(QWidget):
    dispatch=pyqtSignal(object)
    def __init__(self):
        super().__init__();self.dispatch.connect(self.receive,Qt.QueuedConnection)
        self.setWindowTitle('NBA Stream');self.resize(1160,790);self.setMinimumSize(1020,610)
        self.setWindowIcon(self.style().standardIcon(QStyle.SP_MediaPlay))
        self.dark=None
        self.theme()
        self.theme_timer=QTimer(self);self.theme_timer.timeout.connect(self.theme);self.theme_timer.start(1800)
        self.gen=0;self.token=0;self.rows=[];self.current=None;self.cache={};self.pool=concurrent.futures.ThreadPoolExecutor(6)
        self.zone=None
        self.zone_busy=False
        self.day=self.local_now().date();self.today=self.day
        self.pending=True
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        top,t=box(root,True,(18,9,28,9),8);top.setObjectName('top')
        label(t,'NBA STREAM',23,True,'white','Segoe UI');t.addStretch()
        self.info=label(t,'',13,False,'#c2cbda')
        _,body=box(root,True,(24,20,24,18),24);left,l=box(body,False,0,14);body.setStretch(0,10)
        _,nav=box(l,True,0,4)
        btn(nav,'‹',lambda:self.shift(-1));self.date=label(nav,'',28,False,'#172130','Segoe UI Semibold')
        btn(nav,'›',lambda:self.shift(1));nav.addStretch();btn(nav,'Today',lambda:self.shift(0));btn(nav,'Refresh',self.locate)
        self.list=scroll(l);self.progress=label(l,'',12,False,'#5d6979')
        side,r=box(body,False,(20,16,20,14),8);side.setObjectName('side');body.setStretch(1,10)
        self.title=label(r,'Lineups',28,False,'#172130','Segoe UI Semibold');self.sub=label(r,'',13,False,'#53647c')
        self.panel=scroll(r)
        self.note=label(r,'',12,False,'#51627b')
        _,actions=box(r,True,0,6)
        self.route=btn(actions,'',self.switch);self.route.hide();self.route.setToolTip('Switch stream')
        self.buttons=[btn(actions,'Watch',lambda:self.play('auto')),btn(actions,'Open in browser',lambda:self.play('web')),btn(actions,'Copy link',lambda:self.play('copy'))]
        self.buttons[0].setObjectName('watch');actions.setStretch(1,1)
        self.open_event=None
        self.spin=QTimer(self)
        self.spin.setInterval(40)
        self.spin.timeout.connect(self.animate_watch)
        self.verified={}
        for b in self.buttons:b.setEnabled(False)
        self.setup_tray()
        self.timer=QTimer(self);self.timer.timeout.connect(self.periodic);self.timer.start(300000)
        self.zone_timer=QTimer(self)
        self.zone_timer.timeout.connect(lambda:self.locate(background=True))
        self.zone_timer.start(3600000)
        self.locate()

    def local_now(self):
        return dt.datetime.now(dt.timezone.utc).astimezone(self.zone)

    def zone_label(self):
        return self.zone.key if self.zone else 'System time'

    def locate(self,background=False):
        if self.zone_busy:return
        self.zone_busy=True
        if not background:self.progress.setText('Detecting time zone…')
        def apply(zone):
            self.zone_busy=False
            if isinstance(zone,Exception):zone=None
            changed=zone!=self.zone
            self.zone=zone
            if self.day==self.today:self.day=self.local_now().date()
            self.today=self.local_now().date()
            self.update_follows()
            self.check_alerts()
            if not background or (changed and self.isVisible()):
                self.refresh(automatic=background)
        self.job(ip_zone,apply)
    def theme(self):
        import winreg,ctypes
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
                dark=not winreg.QueryValueEx(k,'AppsUseLightTheme')[0]
        except OSError:dark=True
        if hasattr(self,'menu'):self.sync_menu_theme()
        if self.dark==dark:return
        self.dark=dark
        bg,surface,ink,soft,active,hover,bar=(
            ('#000000','#141414','#ffffff','#aaaaaa','#292929','#1e1e1e','#545454') if dark else
            ('#f6f6f6','#ffffff','#000000','#545454','#e7e7e7','#f0f0f0','#bdbdbd'))
        pal=self.palette()
        for role,val in [(QPalette.Window,bg),(QPalette.Base,surface),(QPalette.Text,ink),(QPalette.WindowText,ink),(QPalette.Button,surface),(QPalette.ButtonText,ink)]:
            pal.setColor(role,QColor(val))
        self.setPalette(pal);self.setAutoFillBackground(True)
        self.setStyleSheet(f"""
        QWidget{{font:14px "Segoe UI";color:{ink}}}
        QFrame,QScrollArea,QScrollArea>QWidget>QWidget{{background:transparent;border:0}}
        QLabel[tone="soft"]{{color:{soft}}} QLabel[tone="white"]{{color:white}} QLabel[tone="header"]{{color:#ccc}}
        QFrame#top{{background:#000}}
        QFrame#side,QFrame#card{{background:{surface}}}
        QFrame#card:hover,QFrame#line:hover,QPushButton:hover{{background:{hover}}}
        QFrame#card[chosen="yes"]{{background:{active}}}
        QPushButton{{border:none;background:transparent;padding:8px 10px;font:bold 13px "Segoe UI"}}
        QPushButton#arrow{{font:26px "Arial";padding:0 0 3px 0}}
        QPushButton#watch{{background:{ink};color:{bg};font:bold 15px "Segoe UI";padding:8px 15px;border-radius:4px}}
        QPushButton#watch:hover{{background:{soft}}}
        QPushButton:pressed{{background:{active}}}
        QPushButton:disabled,QPushButton#watch:disabled{{color:{soft};background:{surface}}}
        QScrollBar:vertical{{background:transparent;width:6px}} QScrollBar::handle:vertical{{background:{bar};border-radius:3px;min-height:32px}}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{{background:transparent}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0}}
        """)
        with suppress(Exception):
            flag=ctypes.c_int(int(dark))
            for key in (20,19):
                if not ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(self.winId())),key,ctypes.byref(flag),4):break
    def receive(self,callback):
        try:callback()
        except Exception:
            log.exception('Background update failed')
            self.progress.setText('Update failed. Click Refresh to retry.')
    def job(self,fn,cb,pool=False):
        def run():
            try:res=fn()
            except Exception as err:res=err
            with suppress(RuntimeError):self.dispatch.emit(lambda:cb(res))
        if pool:self.pool.submit(run)
        else:threading.Thread(target=run,daemon=True).start()
    def pic(self,l,url,size):
        w=label(l,'');w.setFixedSize(size,size);w.setAlignment(Qt.AlignCenter)
        def draw(data):
            if isinstance(data,Exception):return
            with suppress(RuntimeError):
                if url.endswith('.svg'):
                    pm=QPixmap(160,160);pm.fill(Qt.transparent);q=QPainter(pm);QSvgRenderer(QByteArray(data)).render(q);q.end()
                else:pm=QPixmap();pm.loadFromData(data)
                if not pm.isNull():
                    self.cache[url]=pm;w.setPixmap(pm.scaledToWidth(size,Qt.SmoothTransformation))
        if url in self.cache:w.setPixmap(self.cache[url].scaledToWidth(size,Qt.SmoothTransformation))
        elif url:self.job(lambda:requests.get(url,timeout=7).content,draw,True)
    def shift(self,n):
        self.day=self.day+dt.timedelta(days=n) if n else self.local_now().date();self.refresh()
    def sync_menu_theme(self):
        import winreg
        dark=self.dark
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                dark=not winreg.QueryValueEx(key,'SystemUsesLightTheme')[0]
        except OSError:pass
        font=QApplication.font('QMenu')
        signature=(dark,font.toString())
        if signature!=getattr(self,'menu_signature',None):
            self.apply_menu_theme(dark,font)
            self.menu_signature=signature

    def apply_menu_theme(self,dark,font):
        bg,fg,hover,edge,muted=(
            ('#292929','#f5f5f5','#414141','#505050','#b8b8b8') if dark else
            ('#fafafa','#171717','#e7e7e7','#d2d2d2','#686868'))
        pad=max(4,QFontMetrics(font).height()//3)
        css=f"""
        QMenu {{background-color:{bg};color:{fg};border:1px solid {edge};padding:4px;}}
        QMenu::item {{padding:{pad}px 32px {pad}px 14px;background-color:{bg};color:{fg};}}
        QMenu::item:selected {{background-color:{hover};color:{fg};border-radius:4px;}}
        QMenu::item:disabled {{color:{muted};}}
        QMenu::separator {{height:1px;background-color:{edge};margin:4px 8px;}}
        """
        for menu in (self.menu,self.follows):
            menu.setAttribute(Qt.WA_TranslucentBackground,False)
            menu.setWindowOpacity(1.0)
            menu.setFont(font)
            palette=menu.palette()
            for role,color in ((QPalette.Window,bg),(QPalette.Base,bg),(QPalette.Button,bg),
                               (QPalette.Text,fg),(QPalette.ButtonText,fg),(QPalette.WindowText,fg),
                               (QPalette.Highlight,hover),(QPalette.HighlightedText,fg)):
                palette.setColor(role,QColor(color))
            menu.setPalette(palette)
            menu.setStyleSheet(css)

    def setup_tray(self):
        self.settings=QSettings('NBA Stream','Desktop')
        self.followed=json.loads(self.settings.value('followed','{}'))
        self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.tray.setToolTip('NBA Stream')
        self.menu=QMenu()
        self.menu.addAction('Open NBA Stream',self.restore)
        self.follows=self.menu.addMenu('Following')
        self.menu.addSeparator()
        self.menu.addAction('Quit',self.quit_app)
        self.menu.aboutToShow.connect(self.sync_menu_theme)
        self.sync_menu_theme()
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason:self.restore() if reason==QSystemTrayIcon.Trigger else None)
        self.tray.messageClicked.connect(self.open_alert)
        self.tray.show()
        self.alert=None
        self.update_follows()
        self.reminder=QTimer(self)
        self.reminder.timeout.connect(self.check_alerts)
        self.reminder.start(5000)

    def restore(self):
        hidden=not self.isVisible()
        if self.isMinimized():self.showNormal()
        self.show();self.raise_();self.activateWindow()
        if hidden and not self.pending:self.periodic()

    def open_alert(self):
        if self.alert:
            self.current,stamp=self.alert
            self.day=dt.datetime.fromtimestamp(stamp,self.zone).date()
            self.showNormal();self.raise_();self.activateWindow();self.refresh()
        else:self.restore()

    def update_follows(self):
        self.settings.setValue('followed',json.dumps(self.followed))
        self.settings.sync()
        self.follows.clear()
        if not self.followed:self.follows.addAction('No upcoming games').setEnabled(False)
        for key,item in sorted(self.followed.items(),key=lambda pair:pair[1]['tip']):
            tip=dt.datetime.fromtimestamp(item['tip'],self.zone)
            self.follows.addAction(f"{tip:%b %d %H:%M}  {item['name']}",lambda checked=False,k=key:self.open_game(k))
        self.tray.setToolTip(f'NBA Stream • {len(self.followed)} following • 5 min alerts')

    def open_game(self,key):
        item=self.followed.get(key)
        if item:
            self.alert=(key,item['tip'])
            self.open_alert()

    def toggle_follow(self,g):
        key=g['path']
        if key in self.followed:del self.followed[key]
        elif g['time'].timestamp()>time.time():
            self.followed[key]=dict(tip=g['time'].timestamp(),name=' @ '.join(g['names']),sent=False)
        g['follow'].setText('Following' if key in self.followed else '+ Follow')
        self.update_follows()
        self.check_alerts()
        if key in self.followed and 'On demand' in g['checks'].values():
            self.refresh(only=key)

    def sync_tips(self,rows):
        if isinstance(rows,Exception):return
        for g in rows:
            key=g['path']
            if key in self.followed:
                if g['state']!=1:del self.followed[key]
                else:self.followed[key]['tip']=g['time'].timestamp()
        self.update_follows()
        self.check_alerts()

    def check_alerts(self):
        if self.zone_busy:return
        now=time.time()
        due=[]
        changed=False
        for key,item in list(self.followed.items()):
            left=item['tip']-now
            if left<=0:
                del self.followed[key]
                changed=True
            elif left<=300 and not item['sent']:
                due.append((key,item))
                item['sent']=True
                changed=True
        if due:
            due.sort(key=lambda pair:pair[1]['tip'])
            key,item=due[0]
            self.alert=(key,item['tip'])
            lines=[f"{g['name']}  {dt.datetime.fromtimestamp(g['tip'],self.zone):%H:%M}" for _,g in due]
            self.tray.showMessage('NBA Stream • Tip-off soon','\n'.join(lines),QSystemTrayIcon.Information,15000)
        if changed:self.update_follows()

    def quit_app(self):
        self.menu.close()
        self.tray.hide()
        self.gen+=1
        self.pool.shutdown(wait=False,cancel_futures=True)
        QApplication.quit()

    def periodic(self):
        now=self.local_now().date()
        if self.day==self.today:self.day=now
        self.today=now
        for day in {dt.datetime.fromtimestamp(i['tip'],self.zone).date() for i in self.followed.values()}:
            if day!=self.day or not self.isVisible():
                self.job(lambda d=day,z=self.zone:games(d,z),self.sync_tips)
        if self.isVisible() and not self.pending:self.refresh(automatic=True)


    def refresh(self,automatic=False,only=None):
        self.manual_target=only
        self.verified={k:v for k,v in self.verified.items() if v>dt.datetime.now().timestamp()}
        self.reuse=dict(self.verified) if automatic or only else {}
        self.oldscroll=(self.current,self.list.verticalScrollBar().value(),self.panel.verticalScrollBar().value())
        self.gen+=1;gen=self.gen;self.token+=1;day=self.day;self.pending=True
        self.date.setText(QLocale(QLocale.English).toString(QDate(day.year,day.month,day.day),'ddd, MMM d').upper())
        self.info.setText(self.zone_label())
        self.rows=[];self.cards=[];self.route.hide();self.source=None;self.title.setText('Lineups');self.sub.clear();self.note.clear()
        for b in self.buttons:b.setEnabled(False)
        self.panel.takeWidget();self.list.takeWidget();self.progress.setText('Loading games…')
        self.job(lambda z=self.zone:games(day,z),lambda rows:self.populate(gen,rows))
    def populate(self,gen,rows):
        if gen!=self.gen:return
        if isinstance(rows,Exception) or not rows:
            self.progress.setText('Could not load games. Try Refresh.' if rows else 'No games scheduled');self.pending=False;return
        self.sync_tips(rows)
        self.rows=rows;wrap,l=box(pad=(0,0,8,0),gap=8);self.list.setWidget(wrap)
        self.info.setText(('NBA.com' if 'url' in rows[0] else 'ESPN')+f'     {len(rows)} games     {self.zone_label()}     {self.day.year}')
        for i,g in enumerate(rows):
            g['streams']={}
            g['checks']={'88': 'Checking'}
            c=Card();c.setObjectName('card');c.pick=lambda ix=i:self.select(ix);c.setCursor(Qt.PointingHandCursor);l.addWidget(c)
            v=QHBoxLayout(c);v.setContentsMargins(20,14,22,14);v.setSpacing(16)
            _,teams=box(v,False,0,4);v.setStretch(0,1)
            logos=g.get('logos') or [g['away_logo'],g['home_logo']]
            for j,name in enumerate(g['names']):
                _,row=box(teams,True,0,12);self.pic(row,logos[j],44)
                label(row,name,18,True,stretch=1)
                label(row,g['scores'][j] if g['state']!=1 else '',32,False,'#101927','Segoe UI Semibold')
            state,h=box(v,False,(10,0,0,0),5);state.setFixedWidth(138);h.setAlignment(Qt.AlignVCenter)
            live=g['state']==2
            if g['state']==1 and g['time'].timestamp()>time.time():
                b=btn(h,'Following' if g['path'] in self.followed else '+ Follow',lambda game=g:self.toggle_follow(game))
                b.setFixedHeight(26)
                b.setStyleSheet('padding: 2px; text-align:left; font-weight:bold;')
                b.setToolTip('Notify me 5 minutes before tip-off. Click again to unfollow.')
                g['follow']=b
            else:
                label(h,'●  LIVE' if live else 'FINAL' if g['state']==3 else 'UPCOMING',15,True,'#172130','Segoe UI')
            label(h,g['status'] if live else g['time'].strftime('%H:%M'),14,False,'#586781')
            g['badge']=label(h,'Checking…',12,False,'#586781')
            self.cards.append(c)
        l.addStretch();self.select(next((i for i,g in enumerate(rows) if g['path']==self.current),next((i for i,g in enumerate(rows) if g['state']==2),0)))
        if self.oldscroll[0]==self.current:self.list.verticalScrollBar().setValue(self.oldscroll[1])
        else:self.list.ensureWidgetVisible(self.cards[self.idx])
        reuse=self.reuse
        only=self.manual_target
        followed=set(self.followed)
        self.progress.setText('Finding streams on 88kanqiu…')
        def initialize(results):
            if gen!=self.gen:return
            for i,(links,status) in enumerate(results):
                g=rows[i]
                g['streams']=links
                g['checks']={k:'Checking' for k in links}
                if not links:self.checked(gen,i,'88',status)
            self.controls()
        def report(i,s,state):
            self.dispatch.emit(lambda:self.checked(gen,i,s,state))
        def found(results):
            self.dispatch.emit(lambda:initialize(results))
        def finished(result):
            if gen==self.gen:
                if isinstance(result,tuple):
                    discovery,total,probes,cached,deferred=result
                    summary=f'Links {discovery:.1f}s  •  Total {total:.1f}s  •  {probes} checked  •  {cached} cached  •  {deferred} deferred'
                    log.info(summary)
                    self.progress.setToolTip(summary)
                    self.progress.setText(f'Updated {self.local_now():%H:%M}   •   {total:.1f}s')
                elif isinstance(result,Exception):log.warning('Discovery failed %s',type(result).__name__)
                for i,g in enumerate(rows):
                    for s in g['checks']:
                        if g['checks'][s]=='Checking':self.checked(gen,i,s,'Lookup failed' if s=='88' else 'Check failed')
        self.job(lambda:asyncio.run(test_sources(rows,report,found,lambda:self.gen!=gen,reuse,followed,only)),finished)
    def checked(self,gen,i,s,state):
        if gen!=self.gen:return
        g=self.rows[i];g['checks'][s]=state;values=list(g['checks'].values());count=values.count('Ready')
        if count:
            url=g['streams'][s]
            if url not in self.reuse or self.reuse[url]<=dt.datetime.now().timestamp():
                self.verified[url]=dt.datetime.now().timestamp()+900
        elif s in g['streams']:self.verified.pop(g['streams'][s],None)
        g['badge'].setText('HD ready' if count else state)
        if self.idx==i:self.controls()
        total=sum(len(row['checks']) for row in self.rows);done=sum(v!='Checking' for row in self.rows for v in row['checks'].values());self.pending=done<total
        self.progress.setText(f'Checking streams   {done}/{total}' if self.pending else 'Updated '+self.local_now().strftime('%H:%M')+'     Auto-refresh every 5 min')
    def controls(self):
        checks=self.rows[self.idx]['checks']
        self.available=[k for k,v in checks.items() if v=='Ready']
        if self.source not in self.available:self.source=next(iter(self.available),None)
        self.route.setVisible(len(self.available)>1);self.route.setText(self.source or '')
        self.note.setText('Checking streams…' if not self.available and 'Checking' in checks.values() else 'No verified stream' if not self.available else '')
        self.note.setVisible(not self.available)
        self.progress.setToolTip('    '.join(k+'   '+v for k,v in checks.items()))
        for b in self.buttons:b.setEnabled(bool(self.available))
        deferred='On demand' in checks.values()
        self.buttons[0].setText('Check now' if deferred else 'Watch')
        if deferred:
            self.buttons[0].setEnabled(True)
            self.note.setText('Automatic check 15 min before tip-off')
        if 'Final' in checks.values():self.note.setText('Game finished')
        if self.open_event is not None:self.busy_watch()

    def busy_watch(self):
        button=self.buttons[0]
        button.setEnabled(False)
        button.setText('Opening…')
        button.setToolTip(self.open_title)

    def animate_watch(self):
        import _winapi
        if self.open_event is None:return
        if (_winapi.WaitForSingleObject(self.open_event,0)==0 or
            self.player_process.poll() is not None or time.monotonic()-self.started>75):
            self.end_open()
            return
        icon=QPixmap(36,36)
        icon.setDevicePixelRatio(2)
        icon.fill(Qt.transparent)
        painter=QPainter(icon)
        painter.setRenderHint(QPainter.Antialiasing)
        color=self.buttons[0].palette().color(QPalette.Disabled,QPalette.ButtonText)
        painter.setPen(QPen(color,2,Qt.SolidLine,Qt.RoundCap))
        angle=int((time.monotonic()-self.started)*360)%360
        painter.drawArc(QRectF(2,2,14,14),-angle*16,270*16)
        painter.end()
        self.buttons[0].setIcon(QIcon(icon))

    def end_open(self):
        import _winapi
        self.spin.stop()
        if self.open_event is not None:_winapi.CloseHandle(self.open_event)
        self.open_event=None
        button=self.buttons[0]
        button.setIcon(QIcon())
        button.setToolTip('')
        button.setText('Watch')
        if self.rows:self.controls()
        else:button.setEnabled(False)

    def switch(self):
        if len(self.available)>1:
            self.source=self.available[(self.available.index(self.source)+1)%len(self.available)];self.controls()
    def select(self,i):
        self.idx=i;g=self.rows[i];self.current=g['path'];self.token+=1;token=self.token
        for j,c in enumerate(self.cards):
            c.setProperty('chosen','yes' if i==j else 'no');c.style().unpolish(c);c.style().polish(c);c.update()
        self.controls();self.title.setText('  @  '.join(g['names']).upper());self.sub.setText('Loading lineups…')
        self.panel.takeWidget()
        self.job(lambda:roster(g),lambda data:self.players(token,g,data))
    def players(self,token,g,data):
        if token!=self.token:return
        source='NBA.com' if 'url' in g else 'ESPN'
        self.sub.setText(f'Lineups     {source}     {self.local_now():%H:%M}')
        wrap,l=box(pad=(0,0,8,0),gap=3);self.panel.setWidget(wrap)
        if isinstance(data,Exception):
            log.warning('Lineup unavailable: %s',type(data).__name__);label(l,'Lineup unavailable. Select the game again to retry.');data=[]
        for j,team in enumerate(data):
            _,h=box(l,True,(0,10,8,6),8);self.pic(h,(g.get('logos') or [g['away_logo'],g['home_logo']])[j],32)
            label(h,g['names'][j].upper(),23,False,'#172130','Segoe UI Semibold');h.addStretch();label(h,['Away','Home'][j],12,False,'#62748a')
            if not team:label(l,'Lineup not yet available',13,False,'#63738a')
            last=None
            def group(p):
                if g['state']==3 and p.get('starter') is None and str(p.get('played'))=='1':return 'PLAYED'
                return 'INACTIVE' if p.get('status')=='INACTIVE' else 'STARTERS' if str(p.get('starter'))=='1' else 'BENCH' if str(p.get('played'))=='1' else 'YET TO PLAY' if g['state']==2 else 'DID NOT PLAY' if g['state']==3 else 'ROSTER'
            order=['PLAYED','STARTERS','BENCH','YET TO PLAY','DID NOT PLAY','ROSTER','INACTIVE']
            for p in sorted(team,key=lambda p:order.index(group(p))):
                tag=group(p)
                if tag!=last:
                    groupbar,head=box(l,True,(9,5,8,5),4);groupbar.setObjectName('group')
                    label(head,tag,12,True,'#48617d',stretch=1)
                    if 'url' in g:
                        for stat in ('PTS','REB','AST'):
                            x=label(head,stat,11,True,'#48617d');x.setFixedWidth(34);x.setAlignment(Qt.AlignCenter)
                    last=tag
                row,line=box(l,True,(2,1,8,1),4);row.setObjectName('line')
                self.pic(line,f"https://cdn.nba.com/headshots/nba/latest/260x190/{p['personId']}.png" if p.get('personId') else p.get('photo'),40)
                _,bio=box(line,False,0,0);line.setStretch(1,1)
                label(bio,p['name'],15,True)
                detail='  '.join(filter(None,['#'+str(p['jerseyNum']) if p.get('jerseyNum') not in ('',None) else '',p.get('position') or '',str((p.get('statistics') or {}).get('minutes') or '') if g['state']==3 else '']))
                if detail:label(bio,detail,11,False,'#64748a')
                if str(p.get('oncourt'))=='1' and g['state']==2:label(line,'ON',11,True,'#62748a')
                if 'url' in g:
                    for key in ('points','reboundsTotal','assists'):
                        value=(p.get('statistics') or {}).get(key,'–') if str(p.get('played'))=='1' else '–'
                        x=label(line,value,15,key=='points','#172130','Segoe UI');x.setFixedWidth(34);x.setAlignment(Qt.AlignCenter)
        l.addStretch();offset=self.oldscroll[2] if self.oldscroll[0]==self.current else 0
        if offset:QTimer.singleShot(80,lambda:self.panel.verticalScrollBar().setValue(offset) if token==self.token else None)
        self.oldscroll=(None,0,0);fade(wrap)
    def play(self,mode):
        if not self.rows or (mode=='auto' and self.open_event is not None):return
        g=self.rows[self.idx];s=self.source
        if mode=='auto' and 'On demand' in g['checks'].values():
            self.refresh(only=g['path'])
            return
        if g['checks'].get(s)!='Ready':return
        url=source_url(g,s)
        if mode=='web':webbrowser.open(url)
        elif mode=='copy':QApplication.clipboard().setText(url);self.progress.setText('Link copied')
        else:
            import _winapi,uuid
            token=uuid.uuid4().hex
            self.open_title='Opening '+' @ '.join(g['names'])
            self.started=time.monotonic()
            try:
                self.open_event=_winapi.CreateEventW(0,True,False,'Local\\NBAStream-'+token)
                self.busy_watch()
                cmd=[sys.executable]+([] if getattr(sys,'frozen',False) else [__file__])
                self.player_process=subprocess.Popen(cmd+['--player',url],
                    env=dict(os.environ,NBA_STREAM_OPEN_EVENT=token),creationflags=subprocess.CREATE_NO_WINDOW)
                self.spin.start()
                self.animate_watch()
            except OSError:
                self.end_open()
                self.progress.setText('Could not open player. Try Watch again.')

    def closeEvent(self,event):
        if QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
        else:
            event.accept()
            self.quit_app()
if __name__=='__main__':
    if len(sys.argv)>2 and sys.argv[1]=='--player':
        sys.argv.pop(1);nba_player.main()
    else:
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
        app=QApplication(sys.argv)
        def report_error(t,v,tb):
            log.error('UI error',exc_info=(t,v,tb))
            if 'w' in globals():w.progress.setText('Action failed. Click Refresh to retry.')
        sys.excepthook=report_error
        name='NBAStreamDesktop-'+os.environ.get('USERNAME','local')
        client=QLocalSocket()
        client.connectToServer(name)
        if client.waitForConnected(500):sys.exit(0)
        server=QLocalServer()
        server.setSocketOptions(QLocalServer.UserAccessOption)
        if not server.listen(name):
            client=QLocalSocket()
            client.connectToServer(name)
            if client.waitForConnected(1200):sys.exit(0)
        app.setQuitOnLastWindowClosed(False)
        w=App()
        def wake():
            peer=server.nextPendingConnection()
            if peer:peer.deleteLater()
            w.restore()
        server.newConnection.connect(wake)
        w.show()
        sys.exit(app.exec_())
