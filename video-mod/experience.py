"""Zelfstandige Kodi-interface met één cataloguswerker en directe bediening."""
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

NAV=[('home','Filmavond'),('trending','Trending'),('cinema','Bioscoop'),('tv','Series'),('sports','Sport'),('genres','Genres en filters'),('continue','Verder kijken'),('stop','Afspelen stoppen'),('settings','Instellen')]
BASE='plugin://plugin.video.krispijn/?'


def route(row):
    if row.get('krispijn_route'): return row['krispijn_route']
    kind=row['krispijn_type']
    if kind=='movie':return {'mode':'play_media','mediatype':'movie','tmdb_id':row['id']}
    if kind=='episode':return {'mode':'play_media','mediatype':'episode','tmdb_id':row['krispijn_show_id'],'season':row.get('season_number',row.get('krispijn_season')),'episode':row['episode_number']}
    return None


def launch(params=None):
    import xbmc,xbmcgui,xbmcaddon,xbmcvfs
    from modules.krispijn_catalogue import from_kodi, CatalogueError, seasonal_selection
    from modules.krispijn_accounts import offline_status, manage as manage_accounts
    from modules.krispijn_sport_sources import SportError
    from modules.krispijn_playback_setup import migrate
    addon=xbmcaddon.Addon('plugin.video.krispijn')
    marker=xbmcgui.Window(10000)
    if marker.getProperty('Krispijn.WindowOpen')=='true': return
    marker.setProperty('Krispijn.WindowOpen','true')
    profile=Path(xbmcvfs.translatePath(addon.getAddonInfo('profile')))
    artfile=profile/'catalogue-art.json'
    try: saved_art=json.loads(artfile.read_text(encoding='utf-8'))
    except (ValueError,OSError): saved_art={}
    if not isinstance(saved_art, dict):saved_art={}

    class Cinema(xbmcgui.WindowXML):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.catalogue=from_kodi(); self.closed=False; self.generation=0
            self.condition=threading.Condition(); self.pending=None
            self.rows=[]; self.section='home'; self.query=''; self.page=1; self.pages=1
            self.groups={};self.active_list=60;self.focus_results=False; self.extra={}; self.history=[]; self.artist=saved_art; self.started=False
            self.positions={}
            self.detail_key=None
            self.last_sport=''
            self.trailer_video=None
            self.return_focus=50
            self.suspended=False

        def onInit(self):
            self.suspended=False
            if self.started:
                self.setFocusId(self.return_focus)
                return
            self.started=True
            nav=self.getControl(50)
            for key,title in NAV: nav.addItem(xbmcgui.ListItem(label=title))
            for i in range(7):self.getControl(300+i).setImage(os.path.join(addon.getAddonInfo('path'),'extras/portraits',f'portret-{i+1}.jpg'))
            self.setProperty('account',offline_status(addon));self.setProperty('welcome','true')
            self.setFocusId(50)
            threading.Thread(target=self.worker,daemon=True).start()
            initial=(params or {}).get('section','home')
            self.load(initial if initial in ('home','trending','cinema','tv','movie','search','continue','action','scifi') else 'home',query=(params or {}).get('query',''))

        def position_key(self):
            return (self.section,self.page,self.query,json.dumps({k:v for k,v in self.extra.items() if k!='refresh'},sort_keys=True))

        def load(self,section,page=1,query='',extra=None):
            if self.groups.get(self.active_list):
                self.positions[self.position_key()]=max(0,self.getControl(self.active_list).getSelectedPosition())
                self.positions=dict(list(self.positions.items())[-40:])
            self.detail_key=None
            self.focus_results=self.getFocusId() in (60,62,63,70)
            if self.focus_results:self.setFocusId(50)
            self.section,self.page,self.query=section,page,query
            self.extra=extra or {}
            self.generation+=1
            self.setProperty('section',dict(NAV).get(section,{'search':'Zoeken','movie':'Films','episodes':'Afleveringen','seasons':'Seizoenen'}.get(section,'Films')))
            self.setProperty('status','Even ophalen…');self.setProperty('loading','true')
            self.setProperty('welcome','true' if section=='home' else '')
            self.setProperty('home','true' if section=='home' else '')
            self.setProperty('sports','true' if section=='sports' else '')
            self.setProperty('sport_choice',self.extra.get('sport',''))
            self.setProperty('sport_items','')
            self.setProperty('season_title',seasonal_selection()[0])
            self.setProperty('season_status','Wordt geladen…')
            for cid in (60,62,63):self.getControl(cid).reset()
            self.rows=[];self.groups={};self.active_list=62 if section=='home' else 63 if section=='sports' else 60
            self.setProperty('title','Een avond voor ons samen' if section=='home' else dict(NAV).get(section,'Kies wat je wilt kijken'))
            self.setProperty('overview','Films en series, op jouw tempo.');self.setProperty('detail','')
            self.getControl(201).setImage('')
            self.setProperty('action','')
            with self.condition:
                self.pending=(self.generation,section,page,query,dict(self.extra));self.condition.notify()

        def worker(self):
            while True:
                with self.condition:
                    self.condition.wait_for(lambda:self.pending is not None or self.closed)
                    if self.closed:return
                    job=self.pending;self.pending=None
                gen,section,page,query,extra=job
                self.catalogue.cancelled=lambda gen=gen:self.closed or gen!=self.generation
                try:
                    if section=='home':
                        for category,cid,status in [('home',62,'season_status')]:
                            if self.closed or gen!=self.generation:break
                            try:
                                data=self.catalogue.fetch(category)
                                if self.closed or gen!=self.generation:break
                                self.present(dict(data,results=data['results'][:12]),section,1,cid)
                                self.setProperty(status,'' if data['results'] else 'Geen titels gevonden. Bekijk het volledige overzicht.')
                            except (CatalogueError,OSError):
                                if gen==self.generation:self.setProperty(status,'Tijdelijk niet beschikbaar. Kies Opnieuw.')
                        if gen==self.generation:self.setProperty('loading','')
                        continue
                    elif section=='sports':
                        from modules.krispijn_sport_sources import hub_events
                        data=hub_events(extra.get('sport',''),profile,addon.getAddonInfo('path'),extra.get('refresh',False),cancelled=lambda gen=gen:self.closed or gen!=self.generation)
                    elif section=='continue':data=self.progress()
                    else:
                        if section=='action':extra.update(media='movie',genres='28')
                        if section=='scifi':extra.update(media='movie',genres='878')
                        data=self.catalogue.fetch(section if section not in ('action','scifi') else 'movie',page=page,query=query,**extra)
                    if self.closed or gen!=self.generation:continue
                    self.present(data,section,page,63 if section=='sports' else 60)
                except Exception as error:
                    if self.closed or gen!=self.generation:continue
                    self.setProperty('loading','')
                    self.setProperty('status',str(error) if isinstance(error,(CatalogueError,SportError)) else 'Dit overzicht kon niet laden. Kies Opnieuw.')
                    import traceback
                    location=' > '.join(os.path.basename(f.filename)+':'+str(f.lineno) for f in traceback.extract_tb(error.__traceback__))
                    xbmc.log('Krispijn catalogus: '+type(error).__name__+' '+location,xbmc.LOGERROR)

        def present(self,data,section,page,cid=60):
            self.groups[cid]=data['results']
            if cid in (60,63):self.rows=data['results'];self.pages=data.get('total_pages',1)
            items=[]
            for row in data['results']:
                kind=row['krispijn_type'];title=row.get('title') or row.get('name') or 'Onbekende titel'
                if kind=='episode':title=f"{row.get('episode_number','')}. {title}"
                item=xbmcgui.ListItem(label=title)
                poster=row.get('poster_path') or row.get('still_path') or ''
                poster='https://image.tmdb.org/t/p/w342'+poster if poster.startswith('/') and kind != 'sport_event' else poster
                item.setArt({'poster':poster or 'DefaultVideo.png','thumb':poster or 'DefaultVideo.png'})
                item.setProperty('score',f"TMDb {float(row.get('vote_average') or 0):.1f}" if row.get('vote_average') else '')
                item.setProperty('group',row.get('krispijn_group',''))
                item.setProperty('event_detail',row.get('detail',''))
                item.setProperty('provider',row.get('source_caption',row.get('provider','')))
                percent=max(0,min(100,float(row.get('krispijn_progress') or 0)))
                item.setProperty('progress',str(int(percent)))
                item.setProperty('has_progress','true' if percent>0 else '')
                item.setProperty('caption',f'{int(percent)}% bekeken' if percent>0 else item.getProperty('score'))
                item.setProperty('kind',{'movie':'FILM','tvshow':'SERIE','season':'SEIZOEN','episode':'AFLEVERING','sport_event':'SPORT'}[kind])
                items.append(item)
                if kind in ('movie','tvshow') and not row.get('krispijn_route'):self.artist[f"{kind}:{row['id']}"]=row
            if len(self.artist)>600:self.artist=dict(list(self.artist.items())[-500:])
            if cid==62 and not items:items.append(xbmcgui.ListItem(label='Nog geen titels'))
            position=self.positions.get(self.position_key(),0)
            self.getControl(cid).reset()
            self.getControl(cid).addItems(items)
            if items:self.getControl(cid).selectItem(min(position,len(items)-1))
            if self.focus_results and items:
                self.focus_results=False;self.active_list=cid;self.setFocusId(cid)
            if cid==62:
                self.focus_details();return
            self.setProperty('page',f'Pagina {page} van {self.pages}')
            self.setProperty('has_previous','true' if page>1 else '')
            self.setProperty('has_next','true' if page<self.pages else '')
            self.setProperty('status',('Bewaarde resultaten: geen verbinding' if data.get('stale') else f'{len(items)} titels') if items else ('Hier staan straks je onafgekeken films en afleveringen.' if section=='continue' else 'Geen resultaten. Probeer een andere zoekterm of categorie.'))
            self.setProperty('loading','')
            if data.get('home_label'):self.setProperty('status',data['home_label']+(' · Seizoenskeuze niet bereikbaar' if data.get('stale') else ''))
            if section=='sports':
                self.setProperty('status',data.get('status',''))
                self.setProperty('sport_items','true' if items else '')
            self.focus_details()

        def progress(self):
            file=profile/'watched.db'
            if not file.exists():return {'results':[]}
            conn=sqlite3.connect('file:'+str(file)+'?mode=ro',uri=True,timeout=1)
            try: records=conn.execute('SELECT * FROM progress ORDER BY last_played DESC LIMIT 100').fetchall()
            finally:conn.close()
            rows=[];seen=set()
            for row in records:
                if row[0] not in ('movie','episode') or not 0<float(row[4])<95:continue
                kind='movie' if row[0]=='movie' else 'tvshow';key=f'{kind}:{row[1]}'
                if key in seen:continue
                seen.add(key);data=dict(self.artist.get(key,{}))
                data.update(krispijn_progress=float(row[4]),krispijn_group='Verder kijken',id=row[1],krispijn_type=kind,title=row[8],name=row[8],overview=f'{int(float(row[4]))}% bekeken. Hervat waar je bent gebleven.',krispijn_route={'mode':'play_media','mediatype':row[0],'tmdb_id':row[1]})
                if row[0]=='episode':data['krispijn_route'].update(season=row[2],episode=row[3])
                rows.append(data)
                if len(rows)>=20:break
            return {'results':rows}

        def selected(self):
            rows=self.groups.get(self.active_list,[])
            pos=self.getControl(self.active_list).getSelectedPosition()
            return rows[pos] if 0<=pos<len(rows) else None

        def onFocus(self,control):
            if control in (60,62,63):self.active_list=control
            self.focus_details()

        def focus_details(self):
            if getattr(self,'suspended',False):return
            if self.getFocusId() in (60,62,63):self.active_list=self.getFocusId()
            welcoming=self.section=='home' and self.getFocusId()==50
            self.setProperty('welcome','true' if welcoming else '')
            row=self.selected()
            key=(id(row),welcoming,self.section)
            if self.detail_key==key:return
            self.detail_key=key
            if welcoming or not row:
                self.setProperty('title','Een avond voor ons samen' if self.section=='home' else 'Krispijn Sport' if self.section=='sports' else 'Kies wat je wilt kijken')
                self.setProperty('overview','Kies je sport. Bekijk uitzendingen en beschikbare starttijden. We controleren de stream voordat hij start.' if self.section=='sports' else '')
                self.setProperty('detail','')
                self.setProperty('action','')
                self.getControl(201).setImage('')
                return
            self.setProperty('action','Stream bekijken' if row['krispijn_type']=='sport_event' else 'Verder kijken' if row.get('krispijn_progress') else 'Film afspelen' if row['krispijn_type']=='movie' else 'Aflevering afspelen' if row['krispijn_type']=='episode' else 'Bekijk afleveringen' if row['krispijn_type']=='season' else 'Bekijk seizoenen')
            self.setProperty('title',row.get('title') or row.get('name',''))
            self.setProperty('overview',row.get('overview') or 'Kies deze titel om verder te gaan.')
            year=(row.get('release_date') or row.get('first_air_date') or row.get('air_date') or '')[:4]
            score=f"TMDb {float(row.get('vote_average') or 0):.1f}" if row.get('vote_average') else ''
            self.setProperty('detail','  •  '.join(x for x in [row.get('krispijn_group',''),f"{int(row['krispijn_progress'])}% bekeken" if row.get('krispijn_progress') else '',year,score] if x))
            poster=row.get('poster_path') or row.get('still_path') or ''
            if poster.startswith('/') and row['krispijn_type']!='sport_event':poster='https://image.tmdb.org/t/p/w342'+poster
            self.getControl(201).setImage(poster or 'DefaultVideo.png')

        def onAction(self,action):
            if action.getId() in (9,10,92,216,247):
                if self.history:
                    section,page,query,extra=self.history.pop();self.load(section,page,query,extra)
                elif self.getFocusId()!=50:self.setFocusId(50)
                else:self.close()
            elif action.getId() in (1,2,3,4,7,107):self.focus_details()

        def onClick(self,control):
            if control in (90,91,92):
                from modules.krispijn_sport_sources import SPORTS
                self.last_sport=SPORTS[control-90]
                self.load('sports',extra={'sport':self.last_sport});return
            if control==93:
                self.load('sports',extra=dict(self.extra,refresh=True));return
            if control==94:
                from modules.krispijn_sports import open_sports
                open_sports(custom_only=True);return
            if control==81:
                manage_accounts();self.setProperty('account',offline_status(addon));return
            if control==80:
                query=xbmcgui.Dialog().input('Zoek films en series',defaultt=self.query).strip()
                if len(query)>=2:self.history=[];self.load('search',query=query);self.setFocusId(60)
                return
            if control==74:self.show_trailer();return
            if control==75:
                row=self.selected()
                if row:xbmcgui.Dialog().textviewer(row.get('title') or row.get('name','Beschrijving'),row.get('overview') or 'Geen beschrijving beschikbaar.')
                return
            if control==50:
                section=NAV[self.getControl(50).getSelectedPosition()][0]
                if section=='stop':
                    player=xbmc.Player()
                    if player.isPlayingVideo():
                        player.stop()
                    else:
                        xbmcgui.Dialog().notification('Familie Krispijn','Er wordt geen video afgespeeld.',time=2500)
                    return
                if section=='settings':self.settings();return
                if section=='search':
                    query=xbmcgui.Dialog().input('Zoek films en series',defaultt=self.query).strip()
                    if len(query)<2:return
                    self.history=[];self.load('search',query=query);return
                if section=='genres':self.filters();return
                self.history=[];self.load(section,extra={'sport':self.last_sport} if section=='sports' and self.last_sport else None)
            elif control in (60,62,63,70):
                if control in (60,62,63):self.active_list=control
                row=self.selected()
                if not row:return
                if row['krispijn_type']=='sport_event':
                    from modules.krispijn_sports import wait_job,play as play_sport
                    from modules.krispijn_sport_sources import find_stream
                    stream=wait_job('Beschikbare stream controleren…',lambda cancel:find_stream(row,cancel),cancellable=True)
                    if stream is not None:play_sport(row['title'],stream)
                    return
                play=route(row)
                if play:
                    xbmc.executebuiltin('PlayMedia('+BASE+urlencode(play)+')')
                else:
                    self.history.append((self.section,self.page,self.query,dict(self.extra)))
                    if row['krispijn_type']=='tvshow':self.load('seasons',extra={'tmdb_id':row['id']})
                    else:self.load('episodes',extra={'tmdb_id':row['krispijn_show_id'],'season':row['season_number']})
            elif control==71 and self.page>1:self.load(self.section,self.page-1,self.query,self.extra)
            elif control==72 and self.page<self.pages:self.load(self.section,self.page+1,self.query,self.extra)
            elif control in (73,82):self.load(self.section,self.page,self.query,self.extra)

        def show_trailer(self):
            row=self.selected()
            if not row or row['krispijn_type'] in ('sport_event','tv_channel'):return
            if not xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)'):
                if xbmcgui.Dialog().yesno('Trailers','Voor trailers is de YouTube-add-on nodig. Nu installeren?'):
                    xbmc.executebuiltin('InstallAddon(plugin.video.youtube)')
                return
            try:
                from modules.krispijn_trailer_setup import apply
                apply()
            except (OSError,ValueError,RuntimeError,AttributeError):
                xbmcgui.Dialog().notification('Trailers','YouTube-profiel kon niet worden ingesteld; zie Instellen.',time=5000)
            progress=xbmcgui.DialogProgress()
            progress.create('Trailer','Trailer ophalen…')
            result={}
            def lookup():
                try:result['video']=self.catalogue.trailer(row)
                except Exception as error:
                    result['error']=True
                    xbmc.log('Krispijn trailer: '+type(error).__name__,xbmc.LOGERROR)
            task=threading.Thread(target=lookup,daemon=True);task.start()
            monitor=xbmc.Monitor()
            while task.is_alive():
                if progress.iscanceled() or monitor.waitForAbort(.1):progress.close();return
            cancelled=progress.iscanceled() or monitor.abortRequested()
            progress.close()
            if cancelled:return
            if result.get('error'):
                xbmcgui.Dialog().ok('Trailer','De trailerinformatie is tijdelijk niet beschikbaar.');return
            video=result.get('video')
            if not video:
                xbmcgui.Dialog().ok('Trailer','Voor deze titel is geen trailer beschikbaar.');return
            if xbmc.Player().isPlayingVideo():
                if not xbmcgui.Dialog().yesno('Trailer bekijken','De huidige video wordt gestopt. Trailer starten?'):return
                xbmc.Player().stop()
            # Return from the hub callback before opening another native window.
            self.trailer_video=video
            self.suspended=True
            self.generation+=1
            self.return_focus=self.getFocusId()
            super().close()

        def filters(self):
            dialog=xbmcgui.Dialog();choice=dialog.select('Wat wil je zien?',['Films','Series'])
            if choice<0:return
            genres= [('Actie','28'),('Avontuur','12'),('Sciencefiction','878'),('Komedie','35'),('Thriller','53'),('Misdaad','80'),('Drama','18'),('Horror','27'),('Fantasy','14'),('Animatie','16'),('Familie','10751'),('Documentaire','99'),('Romantiek','10749')] if choice==0 else [('Actie en avontuur','10759'),('Sciencefiction en fantasy','10765'),('Komedie','35'),('Misdaad','80'),('Drama','18'),('Animatie','16'),('Familie','10751'),('Documentaire','99')]
            selected=dialog.multiselect('Kies genres',[g[0] for g in genres])
            if selected is None:return
            year=dialog.input('Jaar (leeg = alle jaren)',type=xbmcgui.INPUT_NUMERIC)
            rating=dialog.select('Minimale TMDb-score',['Alle scores','6 of hoger','7 of hoger','8 of hoger'])
            extra={'media':'movie' if choice==0 else 'tv','genres':','.join(genres[i][1] for i in selected)}
            if year.isdigit() and 1900<=int(year)<=2100:extra['year']=year
            if rating>0:extra['min_rating']=rating+5
            self.load('movie' if choice==0 else 'tv',extra=extra)

        def settings(self):
            dialog=xbmcgui.Dialog()
            selection=dialog.select('Instellen',[offline_status(addon),'OpenSubtitles (optioneel)','Uitgebreide instellingen','Over Familie Krispijn','YouTube en trailers'])
            if selection==0:manage_accounts();self.setProperty('account',offline_status(addon))
            elif selection==1:
                sid='service.subtitles.opensubtitles-com'
                if xbmc.getCondVisibility('System.HasAddon('+sid+')'):xbmcaddon.Addon(sid).openSettings()
                else:xbmc.executebuiltin('InstallAddon('+sid+')')
            elif selection==2:addon.openSettings()
            elif selection==3:dialog.ok('Familie Krispijn','Een avond voor ons samen.[CR]Versie '+addon.getAddonInfo('version')+'[CR]TMDb levert de catalogus en scores.[CR]Gebaseerd op POV van kodifitzwell, GPL-3.0. Skin: Arctic Fuse van jurialmunkey, CC BY-NC-SA 4.0.')

            elif selection==4:
                from modules.krispijn_trailer_setup import manage as manage_trailers
                try:manage_trailers()
                except (OSError,ValueError,RuntimeError,AttributeError):dialog.ok('YouTube','Deze instellingen konden niet worden aangepast. Open de YouTube-add-oninstellingen.')

        def close(self):
            self.closed=True
            self.catalogue.close()
            with self.condition:self.condition.notify()
            try:
                profile.mkdir(parents=True,exist_ok=True)
                artfile.write_text(json.dumps(dict(list(self.artist.items())[-500:])),encoding='utf-8')
            except OSError:pass
            super().close()

    class Trailer(xbmcgui.WindowXML):
        def __init__(self,*args,**kwargs):
            self.video=kwargs.pop('video')
            self.started=False
            self.stopped=threading.Event()
            self.playback_ready=threading.Event()
            self.pending_status=None
            super().__init__(*args,**kwargs)
            self.player=TrailerPlayer(self)
        def onInit(self):
            self.window_id=xbmcgui.getCurrentWindowId()
            self.started=True
            self.setProperty('title',self.video.get('name','Trailer'))
            self.setFocusId(91)
            self.setProperty('status',self.pending_status or 'Trailer wordt via YouTube opgehaald…')
        def flush_status(self):
            if self.stopped.is_set():return
            if self.pending_status is not None:
                message=self.pending_status
                self.pending_status=None
                self.setProperty('status',message)
        def run(self):
            monitor=xbmc.Monitor()
            deadline=time.monotonic()+45
            sent=False
            try:
                self.show()
                while not self.stopped.is_set() and not monitor.abortRequested():
                    # No GUI calls or player.stop from window callbacks or a worker
                    # holding a lock. YouTube is free to show its own dialogs.
                    if self.started and not sent:
                        if monitor.waitForAbort(.1):break
                        if self.stopped.is_set():break
                        url='plugin://plugin.video.youtube/play/?'+urlencode({'video_id':self.video['key'],'audio_only':'false','ask_for_quality':'false'})
                        xbmc.executebuiltin('PlayMedia('+url+',1)')
                        sent=True
                    self.flush_status()
                    if not self.playback_ready.is_set() and time.monotonic()>=deadline:
                        self.setProperty('status','YouTube is niet gestart. Sluit de trailer en controleer YouTube via Instellen.')
                        self.playback_ready.set()
                    if (self.player.isPlayingVideo() and xbmcgui.getCurrentWindowId()!=self.window_id
                            and xbmcgui.getCurrentWindowDialogId()==9999):
                        self.show()
                        self.pending_status=''
                    if monitor.waitForAbort(.1):break
            finally:
                self.stopped.set()
                self.player.stop()
                super().close()
        def onClick(self,control):
            if control==91:
                if self.player.isPlayingVideo():xbmc.executebuiltin('PlayerControl(Play)')
            elif control==92:self.close()
        def onAction(self,action):
            if action.getId() in (9,10,92,216,247):self.close()
        def close(self):
            # The owning script closes the native window after callbacks return.
            self.stopped.set()

    class TrailerPlayer(xbmc.Player):
        def __init__(self, preview):
            super().__init__()
            self.preview = preview
        def onAVStarted(self):
            self.preview.playback_ready.set()
            if self.preview.stopped.is_set():
                xbmc.executebuiltin('PlayerControl(Stop)')
            else:self.preview.pending_status=''
        def onPlayBackError(self):
            self.preview.playback_ready.set()
            self.preview.pending_status='YouTube kon de trailer niet afspelen. Open YouTube via Instellen voor de foutmelding.'
        def onPlayBackEnded(self):
            self.preview.playback_ready.set()
            self.preview.pending_status='Trailer afgelopen. Kies Trailer sluiten om terug te gaan.'
        def onPlayBackStopped(self):
            self.preview.playback_ready.set()
            self.preview.pending_status='Trailer gestopt. Kies Trailer sluiten om terug te gaan.'

    try:
        migrate(addon)
        filename='Krispijn-Fuse.xml' if xbmc.getSkinDir().startswith('skin.arctic.fuse.') else 'Krispijn.xml'
        window=Cinema(filename,addon.getAddonInfo('path'),'Default','1080i')
        while not window.closed:
            window.doModal()
            video=window.trailer_video
            window.trailer_video=None
            if not video:break
            filename='Krispijn-Trailer-Fuse.xml' if xbmc.getSkinDir().startswith('skin.arctic.fuse.') else 'Krispijn-Trailer.xml'
            preview=Trailer(filename,addon.getAddonInfo('path'),'Default','1080i',video=video)
            try:preview.run()
            except Exception as error:
                xbmc.log('Krispijn trailervenster: '+type(error).__name__,xbmc.LOGERROR)
                xbmcgui.Dialog().ok('Trailer','Het trailervenster kon niet openen. Je keert terug naar de film.')
            finally:del preview
        window.closed=True
        window.catalogue.close()
        with window.condition:window.condition.notify()
        del window
    finally:marker.clearProperty('Krispijn.WindowOpen')
