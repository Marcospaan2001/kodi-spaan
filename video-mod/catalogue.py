"""Eén verzoek per cataloguspagina, lokale cache en herkenbare fouten. GPL-3.0."""
from datetime import date
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import hashlib
import json
import os
import time
from tempfile import NamedTemporaryFile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

class CatalogueError(Exception):
    pass

class CatalogueCancelled(CatalogueError):
    pass

class Catalogue:
    def __init__(self, token, cache_dir, transport=None, clock=time.time):
        self.token, self.cache_dir = token, Path(cache_dir)
        self.cancelled=lambda:False
        self.transport, self.clock = transport or self._request, clock
        self.requests = ThreadPoolExecutor(max_workers=2, thread_name_prefix='krispijn-catalogue')
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _request(self, path):
        cancelled = self.cancelled
        if cancelled():
            raise CatalogueCancelled()
        future = self.requests.submit(self._download, path)
        while not cancelled():
            try:
                return future.result(timeout=0.1)
            except TimeoutError:
                if future.done():
                    return future.result()
        future.cancel()
        raise CatalogueCancelled()

    def close(self):
        self.requests.shutdown(wait=False, cancel_futures=True)

    def _save(self, file, data):
        # Unieke tijdelijke bestanden voorkomen botsingen tussen Kodi-aanroepen.
        temp = NamedTemporaryFile(mode='w', encoding='utf-8', dir=file.parent, delete=False)
        try:
            with temp:
                json.dump({'time': self.clock(), 'data': data}, temp)
            os.replace(temp.name, file)
        finally:
            Path(temp.name).unlink(missing_ok=True)

    def _download(self, path):
        try:
            request = Request('https://api.themoviedb.org/3/' + path, headers={'Authorization': 'Bearer ' + self.token, 'User-Agent': 'Krispijn/1.1'})
            with urlopen(request, timeout=8) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 401: raise CatalogueError('De cataloguskoppeling is verlopen. Controleer of er een update is.') from None
            if error.code == 429: raise CatalogueError('De catalogus is even druk. Probeer het straks opnieuw.') from None
            raise CatalogueError('De catalogus is tijdelijk niet bereikbaar.') from None
        except (URLError, OSError, ValueError):
            raise CatalogueError('Geen verbinding met de catalogus. Controleer je internetverbinding.') from None

    def fetch(self, section='trending', page=1, query='', media='movie', genres='', year=None, min_rating=None, tmdb_id=None, season=None):
        page = max(1, min(500, int(page)))
        params = {'language':'nl-NL', 'page':page, 'include_adult':'false'}
        kind = media
        if section == 'search':
            endpoint = 'search/multi'; params['query'] = query.strip()
        elif section == 'home':
            endpoint='discover/movie'; kind='movie'
            params.update(seasonal_selection()[1])
        elif section == 'trending':
            endpoint = 'trending/all/week'
        elif section == 'cinema':
            endpoint='movie/now_playing'; params['region']='NL'; kind='movie'
        elif section == 'seasons':
            endpoint=f'tv/{int(tmdb_id)}'; kind='season'
        elif section == 'episodes':
            endpoint=f'tv/{int(tmdb_id)}/season/{int(season)}'; kind='episode'
        else:
            kind = 'tv' if section in ('tv','newshows') else media
            endpoint = 'discover/' + ('tv' if kind in ('tv','tvshow') else 'movie')
            params['sort_by']='popularity.desc'
            if genres: params['with_genres']=genres
            if year: params['first_air_date_year' if kind == 'tv' else 'primary_release_year']=str(year)
            if min_rating: params.update({'vote_average.gte':str(min_rating),'vote_count.gte':'50'})
        path=endpoint+'?'+urlencode(params)
        file=self.cache_dir/(hashlib.sha256(path.encode()).hexdigest()+'.json')
        cached=None
        try:
            cached=json.loads(file.read_text(encoding='utf-8'))
            if isinstance(cached['data'], dict) and 0 <= self.clock()-cached['time'] < 900: return released_catalogue(dict(cached['data'],stale=False), section)
        except (OSError,ValueError,KeyError,TypeError): cached=None
        try:
            data=self.transport(path)
            if not isinstance(data,dict) or data.get('success') is False: raise CatalogueError('De catalogus gaf geen geldig antwoord.')
            raw=data.get('seasons' if kind=='season' else 'episodes' if kind=='episode' else 'results',[])
            if not isinstance(raw,list):raise CatalogueError('De catalogus gaf geen geldig overzicht.')
            results=[]
            for row in raw:
                if not isinstance(row,dict):continue
                typ=row.get('media_type',kind)
                if typ not in ('movie','tv','tvshow','season','episode') or row.get('adult'): continue
                item=dict(row,krispijn_type='tvshow' if typ=='tv' else typ)
                if typ in ('season','episode'): item.update(krispijn_show_id=tmdb_id, krispijn_season=season)
                results.append(item)
            output={'results':results,'page':page,'total_pages':min(500,data.get('total_pages',1)),'stale':False}
            try:self._save(file, output)
            except OSError:pass
            return released_catalogue(output, section)
        except CatalogueCancelled:
            raise
        except (CatalogueError, OSError):
            if cached and isinstance(cached.get('data'),dict) and 0 <= self.clock()-cached.get('time',0)<7*86400: return released_catalogue(dict(cached['data'],stale=True), section)
            raise

    def cached_raw(self, path, ttl=86400):
        file=self.cache_dir/('raw-'+hashlib.sha256(path.encode()).hexdigest()+'.json')
        try:
            saved=json.loads(file.read_text(encoding='utf-8'))
            if isinstance(saved['data'],dict) and 0 <= self.clock()-saved['time']<ttl:return saved['data']
        except (ValueError,KeyError,OSError,TypeError):pass
        data=self.transport(path)
        if not isinstance(data,dict) or data.get('success') is False:
            raise CatalogueError('De catalogus gaf geen geldig antwoord.')
        try:self._save(file, data)
        except OSError:pass
        return data

    def trailer(self, row):
        kind='movie' if row['krispijn_type']=='movie' else 'tv'
        identifier=row.get('krispijn_show_id') or row['id']
        # Zonder taalfilter: één aanvraag met alle taalvarianten.
        data=self.cached_raw(f'{kind}/{int(identifier)}/videos')
        videos=[v for v in (data.get('results') or []) if isinstance(v,dict) and v.get('site')=='YouTube'
                and v.get('type')=='Trailer' and v.get('key')]
        videos.sort(key=lambda v:(bool(v.get('official')),v.get('iso_639_1') in ('nl','en'),v.get('published_at','')),reverse=True)
        return videos[0] if videos else None


def from_kodi():
    import xbmcaddon, xbmcvfs
    import xml.etree.ElementTree as ET
    addon=xbmcaddon.Addon('plugin.video.krispijn')
    token=addon.getSetting('tmdb_read_token')
    if not token:
        root=ET.parse(os.path.join(addon.getAddonInfo('path'),'resources/settings.xml'))
        token=root.find(".//setting[@id='tmdb_read_token']").get('default','')
    return Catalogue(token,os.path.join(xbmcvfs.translatePath(addon.getAddonInfo('profile')),'catalogue'))


def seasonal_selection(today=None):
    """Seizoensselectie voor Nederland, zonder account of extra metadata-aanvragen."""
    today = today or date.today()
    base = {'sort_by':'popularity.desc', 'vote_count.gte':'50',
            'vote_average.gte':'6', 'primary_release_date.lte':today.isoformat()}
    if today.month in (11, 12):
        title = 'Samen richting kerst'
        base['with_keywords'] = '207317'  # TMDb: christmas
    elif today.month in (1, 2):
        title = 'Warme winteravonden'; base['with_genres'] = '35|10751'
    elif today.month in (3, 4, 5):
        title = 'Voorjaarsavonturen'; base['with_genres'] = '12|16'
    elif today.month in (6, 7, 8):
        title = 'Zomerse filmavond'; base['with_genres'] = '12|35'
    elif today.month == 10:
        title = 'Spannende herfstavonden'; base['with_genres'] = '9648|53'
    else:
        title = 'Samen op de bank'; base['with_genres'] = '18|35'
    return title, base


def released_catalogue(data, section, today=None):
    """Trending behoudt zijn volgorde, maar toont geen toekomstige/onbekende releases."""
    if section != 'trending':return data
    today = today or date.today()
    results = []
    for row in data.get('results', []):
        value = row.get('first_air_date') if row.get('krispijn_type') == 'tvshow' else row.get('release_date')
        try:released = date.fromisoformat(value or '')
        except (ValueError,TypeError):continue
        if released <= today:results.append(row)
    return dict(data,results=results)
