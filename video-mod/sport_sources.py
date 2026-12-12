"""Zelfstandige sportbronnen. Parsers aangepast uit JetExtractors 3.3.31 (MIT).

Zie SPORT-LICENSE.txt. Geen Loop-catalogus, externe code-updater of telemetrie.
"""
import html
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'
PROVIDERS = ('FawaNews', 'StreamsCenter')
SPORTS = ('Formule 1', 'Voetbal', 'Darts')


class SportError(Exception):
    pass


def request(url, referer='', post=None, timeout=8):
    if urlsplit(url).scheme not in ('http', 'https'):
        raise SportError('Ongeldig bronadres')
    headers = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if referer:
        headers['Referer'] = referer
    data = urlencode(post).encode() if post else None
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=timeout) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise SportError('Bronantwoord te groot')
            return raw.decode('utf-8', 'replace')
    except (OSError, ValueError) as exc:
        raise SportError('De sportbron is niet bereikbaar') from exc


def clean(value):
    return html.unescape(re.sub('<[^>]+>', '', value)).strip()


def sport_for(title):
    value = title.lower()
    if re.search(r'\b(darts|pdc|wdf)\b', value):
        return 'Darts'
    if re.search(r'\b(f1|formula\s*1|formule\s*1|formula one)\b', value):
        return 'Formule 1'
    # American football and other sports must not enter the football category.
    if re.search(r'\b(nfl|ncaa|basketball|nba|hockey|nhl|rugby|cricket|tennis|boxing|golf|pga)\b', value):
        return None
    if re.search(r'soccer|football|voetbal|league|liga|serie a|uefa|fifa|cup of nations|world cup|eredivisie|bundesliga|championship|fa cup|ligue', value):
        return 'Voetbal'
    return None


def parse_fawa(page):
    rows = []
    for block in re.split(r'<div\s+class=["\']user-item\s', page)[1:]:
        title = re.search(r'class=["\']user-item__name["\'][^>]*>(.*?)</div>', block, re.S)
        link = re.search(r'href=["\']([^"\']+)', block)
        league = re.search(r'class=["\']user-item__playing["\'][^>]*>(.*?)</div>', block, re.S)
        if not title or not link:
            continue
        title, league = clean(title[1]), clean(league[1]) if league else ''
        sport = sport_for(title + ' ' + league)
        if not sport:
            continue
        address = urljoin('http://www.fawanews.sc/', quote(html.unescape(link[1]), safe='/:?=&%'))
        if urlsplit(address).hostname not in ('www.fawanews.sc', 'fawanews.sc'):
            continue
        rows.append(dict(title=title, detail=league + (' (brontijd)' if re.search(r'\b\d{1,2}:\d{2}\b', league) else ''), sport=sport, url=address, provider='FawaNews'))
    return rows


def parse_center(page):
    rows = []
    for block in re.findall(r'<article class="game-card-row">.*?</article>', page, re.S):
        title = re.search(r'<h3[^>]*aria-label="([^"]+)"', block)
        link = re.search(r'href="(/watch/[^"]+)"', block)
        league = re.search(r'<p class="game-card-league">([^<]*)</p>', block)
        if not title or not link:
            continue
        title, league = clean(title[1]), clean(league[1]) if league else ''
        sport = sport_for(title + ' ' + league)
        if not sport:
            continue
        stamp = re.search(r'<time[^>]*dateTime="([^"]+)"', block)
        detail = league
        if stamp:
            try:
                start = datetime.fromisoformat(stamp[1].replace('Z', '+00:00')).astimezone()
                detail += ' | ' + start.strftime('%d-%m %H:%M')
            except ValueError:
                pass
        rows.append(dict(title=title, detail=detail, sport=sport, url=urljoin('https://streamcenter.st', link[1]), provider='StreamsCenter'))
    return rows


class SportCancelled(SportError):
    pass


def check_cancelled(cancelled=None, deadline=None):
    if cancelled and cancelled():
        raise SportCancelled('Ophalen geannuleerd')
    if deadline is not None and time.monotonic() >= deadline:
        raise SportError('De sportbron reageert te langzaam. Probeer een andere uitzending of probeer opnieuw.')


def events(sport, cache, refresh=False, cancelled=None):
    """De drie sporten delen twee bronaanvragen en een cache van twee minuten."""
    path = cache / 'sports-events.json'
    saved = {}
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(saved, dict) or not isinstance(saved.get('rows'), list):
            saved = {}
        if not isinstance(saved.get('provider_times', {}), dict):saved = {}
        if not isinstance(saved.get('errors', []), list):saved = {}
        saved['rows'] = [r for r in saved.get('rows', []) if valid_event(r)]
        ttl = 20 if saved.get('errors') else 120
        if not refresh and 0 <= time.time() - saved.get('time', 0) < ttl:
            return [r for r in saved['rows'] if isinstance(r, dict) and r.get('sport') == sport], saved.get('errors', [])
    except (OSError, ValueError, KeyError, TypeError):
        saved = {}
    check_cancelled(cancelled)
    def load(provider):
        try:
            if provider == 'FawaNews':
                return parse_fawa(request('http://www.fawanews.sc/', timeout=4)), False
            return parse_center(request('https://streamcenter.st/game-cards/embed', timeout=4)), False
        except Exception:
            # A changed provider page must not break results from the other source.
            return [], True
    pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='krispijn-sports')
    futures = {pool.submit(load, provider): provider for provider in PROVIDERS}
    rows, errors, provider_times = [], [], {}
    try:
        while futures:
            check_cancelled(cancelled)
            done, _ = wait(futures, timeout=0.1, return_when=FIRST_COMPLETED)
            for future in done:
                provider = futures.pop(future)
                result, failed = future.result()
                stamp = time.time()
                if failed:
                    errors.append(provider)
                    stamp = saved.get('provider_times', {}).get(provider, saved.get('time', 0))
                    if not isinstance(stamp,(int,float)):stamp=0
                    if 0 <= time.time() - stamp < 900:
                        result = [dict(r, stale=True) for r in saved.get('rows', [])
                                  if isinstance(r, dict) and r.get('provider') == provider]
                rows.extend(r for r in result if valid_event(r))
                provider_times[provider] = stamp
        check_cancelled(cancelled)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    # Een vaste volgorde voorkomt verspringende lijsten door snellere bronantwoorden.
    rows.sort(key=lambda r: PROVIDERS.index(r['provider']))
    errors.sort(key=PROVIDERS.index)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False)
        try:
            with temp:
                json.dump(dict(time=time.time(), rows=rows, errors=errors, provider_times=provider_times), temp)
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    except OSError:
        pass
    return [r for r in rows if r['sport'] == sport], errors


def direct_links(page, base):
    """Lees URL-literals; voer nooit JavaScript van een sportwebsite uit."""
    page = html.unescape(page).replace('\\/', '/').replace('\\u0026', '&')
    links = re.findall(r'''["'](https?://[^"'<>\s]+\.m3u8[^"'<>\s]*)["']''', page)
    # Oud en nieuw FawaNews-formaat: losse strings of een array van CDN-adressen.
    parts = re.findall(r'''var\s+d\d+\s*=\s*["']([^"']*)["']''', page)
    if len(parts) >= 3:
        links.append(''.join(parts))
    array = re.search(r'var\s+S1\s*=\s*\[(.*?)\]', page, re.S)
    tail = [re.search(r'''var\s+S%s\s*=\s*["']([^"']*)["']''' % n, page) for n in (2, 3)]
    if array and all(tail):
        links.extend(s + tail[0][1] + tail[1][1] for s in re.findall(r'''["']([^"']+)["']''', array[1]))
    return list(dict.fromkeys(urljoin(base, u) for u in links if '.m3u8' in u))


def resolve_candidates(row, cancelled=None, deadline=None):
    """Probeer maximaal drie aangeboden kanalen, pas nadat een uitzending is gekozen."""
    check_cancelled(cancelled, deadline)
    addresses = [row['url']]
    if row.get('provider', '').split(' | ', 1)[0] == 'StreamsCenter':
        match = urlsplit(row['url']).path.rsplit('/', 1)[-1]
        raw = request('https://streamcenter.st/api/stream/iframe/' + quote(match, safe=''),
                      timeout=min(4, max(0.1, deadline - time.monotonic())) if deadline else 4)
        try:
            entries = json.loads(raw)
            if not isinstance(entries, list):
                raise ValueError('Ongeldige kanalenlijst')
            entries.sort(key=lambda e: isinstance(e, dict) and e.get('hd') is True, reverse=True)
            addresses = list(dict.fromkeys(e['embedUrl'] for e in entries
                             if isinstance(e, dict) and isinstance(e.get('embedUrl'), str)
                             and urlsplit(e['embedUrl']).scheme in ('http', 'https')))[:3]
        except (ValueError, TypeError, KeyError):
            raise SportError('Deze uitzending heeft nog geen beschikbare stream') from None
    found = False
    for address in addresses:
        visited = set()
        referer = row['url']
        for _ in range(3):
            check_cancelled(cancelled, deadline)
            if address in visited:
                break
            visited.add(address)
            try:
                timeout = min(4, max(0.1, deadline - time.monotonic())) if deadline else 4
                page = request(address, referer, timeout=timeout)
            except SportError:
                break
            check_cancelled(cancelled, deadline)
            links = direct_links(page, address)
            if links:
                origin = '{0.scheme}://{0.netloc}'.format(urlsplit(address))
                found = True
                yield [dict(url=u, headers={'User-Agent': UA, 'Referer': address, 'Origin': origin}) for u in links]
                break
            frame = re.search(r'''<iframe\b[^>]*\bsrc=["']([^"']+)["']''', page, re.I)
            if not frame:
                break
            referer, address = address, urljoin(address, html.unescape(frame[1]))
    if not found:
        raise SportError('Deze bron biedt nu geen ondersteunde stream. Kies een andere uitzending of bron.')


def resolve(row):
    return next(resolve_candidates(row))


def find_stream(row, cancelled=None):
    deadline = time.monotonic() + 15
    last_error = None
    for sources in resolve_candidates(row, cancelled, deadline):
        try:
            return playable_stream(sources, cancelled, deadline)
        except SportCancelled:
            raise
        except SportError as error:
            last_error = error
    raise last_error or SportError('Geen beschikbare stream voor deze uitzending')


def playable_stream(sources, cancelled=None, deadline=None, _depth=0):
    """Probeer CDN-alternatieven voordat een onbeschikbare HLS-bron naar Kodi gaat."""
    if _depth >= 3:raise SportError('Te veel geneste afspeellijsten')
    for stream in sources[:4]:
        check_cancelled(cancelled, deadline)
        address = stream.get('url', '')
        if urlsplit(address).scheme not in ('http', 'https'):
            continue
        headers = dict(stream.get('headers') or {})
        headers.setdefault('User-Agent', UA)
        quality = ''
        try:
            # Een masterplaylist kan beschikbaar zijn terwijl de mediaplaylist 404 geeft.
            for depth in range(3):
                check_cancelled(cancelled, deadline)
                timeout = min(4, max(0.1, deadline - time.monotonic())) if deadline else 4
                with urlopen(Request(address, headers=headers), timeout=timeout) as response:
                    final_url = response.geturl()
                    body = response.read(512 * 1024 + 1)
                check_cancelled(cancelled, deadline)
                if len(body) > 512 * 1024:
                    raise SportError('Ongeldige afspeellijst')
                text = body.decode('utf-8-sig').lstrip()
                if not text.startswith('#EXTM3U'):
                    raise SportError('De bron geeft geen HLS-afspeellijst')
                lines = [line.strip() for line in text.splitlines()]
                if '#EXT-X-STREAM-INF:' in text:
                    variants = hls_variants(lines, final_url)
                    if not variants:raise SportError('Geen videovariant beschikbaar')
                    for variant in variants[:4]:
                        try:
                            chosen = playable_stream([dict(stream,url=variant['url'])],cancelled,deadline,_depth+1)
                            if variant['external'] or not variant['height']:
                                return dict(stream,quality='Bron biedt maximaal '+str(variants[0]['height'])+'p') if variants[0]['height'] else stream
                            return dict(chosen,quality='Geselecteerde variant: '+str(variant['height'])+'p')
                        except SportCancelled:raise
                        except SportError:continue
                    raise SportError('Geen bereikbare videovariant')
                if not any(line.startswith('#EXTINF:') for line in lines):
                    raise SportError('De uitzending is nog niet begonnen')
                if not any(line and not line.startswith('#') for line in lines):
                    raise SportError('De uitzending heeft nog geen videofragmenten')
                # Bewaar master-URL voor Kodi's normale kwaliteitskeuze.
                return dict(stream, quality=quality) if quality else stream
        except SportCancelled:
            raise
        except (OSError, ValueError, UnicodeError, SportError):
            continue
    raise SportError('Deze uitzending is nog niet beschikbaar of tijdelijk offline. '
                     'De bronadressen zijn gecontroleerd. Probeer het rond de starttijd opnieuw '
                     'of kies een andere uitzending. Er wordt niets aan je instellingen veranderd.')


def hub_events(sport, profile, addon_path, refresh=False, cancelled=None):
    if sport not in SPORTS:
        return {'results': [], 'status': 'Kies hierboven Formule 1, Voetbal of Darts.'}
    rows, errors = events(sport, profile, refresh, cancelled)
    art = ('f1', 'voetbal', 'darts')[SPORTS.index(sport)]
    results = []
    for row in rows:
        title = re.sub(r'\s*---\s*CH\s*\d+\s*$', '', row['title'], flags=re.I)
        channel = re.search(r'CH\s*(\d+)\s*$', row['title'], re.I)
        results.append(dict(row, title=title, source_caption=row['provider'] + (' | Kanaal ' + channel[1] if channel else ''), krispijn_type='sport_event', krispijn_group=sport,
                            poster_path=str(Path(addon_path) / 'resources/media/sports' / (art + '.png')),
                            overview=row['detail'] + '\nBron: ' + row['provider'] +
                            '\nBeschikbaarheid en beeldkwaliteit hangen af van de bron. Een vermelding betekent niet dat de stream al actief is.'))
    status = f'{sport} | {len(results)} uitzendingen' if results else sport + ' | Nog geen uitzendingen gevonden. Probeer later opnieuw.'
    if any(r.get('stale') for r in rows):
        status += ' | Deels bewaarde uitzendingen'
    if errors:
        status += ' | Niet bereikbaar: ' + ', '.join(errors)
    return {'results': results, 'status': status}


def hls_variants(lines, base):
    """Hoogste aangeboden video eerst; behoud master bij externe audio/ondertitels."""
    result=[]
    for i,line in enumerate(lines[:-1]):
        if not line.startswith('#EXT-X-STREAM-INF:'):continue
        url=lines[i+1]
        if not url or url.startswith('#'):continue
        resolution=re.search(r'RESOLUTION=\d+x(\d+)',line)
        bandwidth=re.search(r'(?:^|,)BANDWIDTH=(\d+)',line.split(':',1)[1])
        codecs=re.search(r'CODECS="([^"]+)"',line)
        if codecs and not resolution and not re.search(r'avc|hvc|hev|vp0?9|av01',codecs[1],re.I):continue
        result.append(dict(url=urljoin(base,url),height=int(resolution[1]) if resolution else 0,
                           bandwidth=int(bandwidth[1]) if bandwidth else 0,
                           external=bool(re.search(r'(?:AUDIO|SUBTITLES|VIDEO)="',line))))
    return sorted(result,key=lambda r:(r['height'],r['bandwidth']),reverse=True)


def valid_event(row):
    return (isinstance(row,dict) and row.get('provider') in PROVIDERS
            and row.get('sport') in SPORTS
            and all(isinstance(row.get(k),str) for k in ('title','url','detail'))
            and urlsplit(row['url']).scheme in ('http','https'))
