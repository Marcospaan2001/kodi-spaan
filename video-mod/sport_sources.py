"""Zelfstandige sportbronnen. Parsers aangepast uit JetExtractors 3.3.31 (MIT).

Zie SPORT-LICENSE.txt. Geen Loop-catalogus, externe code-updater of telemetrie.
"""
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'
PROVIDERS = ('FawaNews', 'StreamsCenter')
SPORTS = ('Voetbal', 'Formule 1', 'Darts', 'Boksen / kickboksen', 'MMA / UFC', 'Wielrennen', 'Tennis', 'Schaatsen')
SPORT_ART = dict(zip(SPORTS, ('voetbal', 'f1', 'darts', 'boxing', 'mma', 'cycling', 'tennis', 'skating')))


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
    for pattern, sport in (
        (r'\b(mma|ufc|bellator|pfl)\b', 'MMA / UFC'),
        (r'\b(boxing|boksen|kickboxing|kickboksen|glory|one championship)\b', 'Boksen / kickboksen'),
        (r'\b(cycling|wielrennen|cyclocross|uci|tour de france|giro|vuelta)\b', 'Wielrennen'),
        (r'\b(tennis|atp|wta|wimbledon|roland garros|davis cup)\b', 'Tennis'),
        (r'\b(speed skating|schaatsen|short track|shorttrack)\b', 'Schaatsen'),
    ):
        if re.search(pattern, value):return sport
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


def events(sport, cache, refresh=False):
    """Twee begrensde aanvragen parallel, alleen na openen Sport; cache 2 minuten."""
    path = cache / 'sports-events.json'
    if not refresh:
        try:
            saved = json.loads(path.read_text(encoding='utf-8'))
            if 0 <= time.time() - saved['time'] < 120:
                return [r for r in saved['rows'] if r['sport'] == sport], saved['errors']
        except (OSError, ValueError, KeyError, TypeError):
            pass
    def load(provider):
        try:
            if provider == 'FawaNews':
                return parse_fawa(request('http://www.fawanews.sc/')), None
            return parse_center(request('https://streamcenter.st/game-cards/embed')), None
        except SportError:
            return [], provider
    rows, errors = [], []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for result, error in pool.map(load, PROVIDERS):
            rows.extend(result)
            if error:
                errors.append(error)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(time=time.time(), rows=rows, errors=errors)), encoding='utf-8')
    tmp.replace(path)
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


def resolve(row):
    address = row.get('embed_url') or row['url']
    if row.get('provider') == 'StreamsCenter' and not row.get('embed_url'):
        match = urlsplit(address).path.rsplit('/', 1)[-1]
        raw = request('https://streamcenter.st/api/stream/iframe/' + quote(match, safe=''))
        try:
            entries = json.loads(raw)
            address = next(e['embedUrl'] for e in entries if isinstance(e, dict) and e.get('embedUrl'))
        except (ValueError, TypeError, KeyError, StopIteration):
            raise SportError('Deze uitzending heeft nog geen beschikbare stream')
    visited = set()
    referer = row['url']
    # Geen onbeperkte iframeketens of externe resolver-add-ons.
    for _ in range(3):
        if address in visited:
            break
        visited.add(address)
        page = request(address, referer)
        links = direct_links(page, address)
        if links:
            origin = '{0.scheme}://{0.netloc}'.format(urlsplit(address))
            return [dict(url=u, headers={'User-Agent': UA, 'Referer': address, 'Origin': origin}) for u in links]
        frame = re.search(r'''<iframe\b[^>]*\bsrc=["']([^"']+)["']''', page, re.I)
        if not frame:
            break
        referer, address = address, urljoin(address, html.unescape(frame[1]))
    raise SportError('Deze bron biedt nu geen ondersteunde stream. Kies een andere uitzending of bron.')


def playable_stream(sources):
    """Probeer CDN-alternatieven voordat een onbeschikbare HLS-bron naar Kodi gaat."""
    for stream in sources[:4]:
        address = stream.get('url', '')
        if urlsplit(address).scheme not in ('http', 'https'):
            continue
        headers = dict(stream.get('headers') or {})
        headers.setdefault('User-Agent', UA)
        quality = ''
        try:
            # Een masterplaylist kan beschikbaar zijn terwijl de mediaplaylist 404 geeft.
            for depth in range(3):
                with urlopen(Request(address, headers=headers), timeout=4) as response:
                    final_url = response.geturl()
                    body = response.read(512 * 1024 + 1)
                if len(body) > 512 * 1024:
                    raise SportError('Ongeldige afspeellijst')
                text = body.decode('utf-8-sig').lstrip()
                if not text.startswith('#EXTM3U'):
                    raise SportError('De bron geeft geen HLS-afspeellijst')
                lines = [line.strip() for line in text.splitlines()]
                if '#EXT-X-STREAM-INF:' in text:
                    heights = [int(h) for h in re.findall(r'RESOLUTION=\d+x(\d+)', text)]
                    if heights:
                        quality = 'Bron biedt maximaal ' + str(max(heights)) + 'p'
                    variant = next((lines[i + 1] for i, line in enumerate(lines[:-1])
                                    if line.startswith('#EXT-X-STREAM-INF:')
                                    and lines[i + 1] and not lines[i + 1].startswith('#')), None)
                    if not variant:
                        raise SportError('Geen videovariant beschikbaar')
                    address = urljoin(final_url, variant)
                    continue
                if not any(line.startswith('#EXTINF:') for line in lines):
                    raise SportError('De uitzending is nog niet begonnen')
                if not any(line and not line.startswith('#') for line in lines):
                    raise SportError('De uitzending heeft nog geen videofragmenten')
                # Bewaar master-URL voor Kodi's normale kwaliteitskeuze.
                return dict(stream, quality=quality) if quality else stream
        except (OSError, ValueError, UnicodeError, SportError):
            continue
    raise SportError('Deze uitzending is nog niet beschikbaar of tijdelijk offline. '
                     'De bronadressen zijn gecontroleerd. Probeer het rond de starttijd opnieuw '
                     'of kies een andere uitzending. Er wordt niets aan je instellingen veranderd.')


def hub_events(sport, profile, addon_path, refresh=False, language='nl'):
    if sport not in SPORTS:
        return {'results': [], 'status': 'Kies je sport. Nederlands staat vooraan; Engels en overige streams hebben een eigen tab.'}
    rows, errors = events(sport, profile, refresh)
    rows = language_rows(rows, profile, refresh)
    counts = {code: sum(language_code(r.get('language')) == code for r in rows) for code in ('nl','en','other')}
    rows = [r for r in rows if language_code(r.get('language')) == language]
    art = SPORT_ART[sport]
    results = []
    for row in rows:
        title = re.sub(r'\s*---\s*CH\s*\d+\s*$', '', row['title'], flags=re.I)
        channel = re.search(r'CH\s*(\d+)\s*$', row['title'], re.I)
        results.append(dict(row, title=title, provider=row['provider'], source_caption=row['provider'] + (' | Kanaal ' + channel[1] if channel else '') + ' | ' + {'nl':'Nederlands','en':'Engels','other':'Overige / taal onbekend'}[language], krispijn_type='sport_event', krispijn_group=sport,
                            poster_path=str(Path(addon_path) / 'resources/media/sports' / (art + '.png')),
                            overview=row['detail'] + '\nBron: ' + row['provider'] +
                            '\nBeschikbaarheid en beeldkwaliteit hangen af van de bron. Een vermelding betekent niet dat de stream al actief is.'))
    label = {'nl':'Nederlands','en':'Engels','other':'Overige streams'}[language]
    status = f'{sport} | {label} | {len(results)} uitzendingen' if results else f'{sport} | Geen uitzendingen onder {label}.'
    status += ' | NL: {nl} · EN: {en} · Overige: {other}'.format(**counts)
    if not results:status += ' Kies een andere taaltab. Onbekende talen staan bij Overige.'
    if errors:
        status += ' | Niet bereikbaar: ' + ', '.join(errors)
    return {'results': results, 'status': status}


def language_code(value):
    value = str(value or '').strip().lower()
    if value in ('nl', 'nld', 'dut', 'dutch', 'nederlands'):return 'nl'
    if value in ('en', 'eng', 'english', 'engels'):return 'en'
    return 'other'


def language_rows(rows, profile, refresh=False):
    """Bronmetadata, nooit wedstrijdnamen. Maximaal 12 API-aanvragen, cache 2 minuten."""
    import hashlib
    target = Path(profile) / 'sport-languages'
    target.mkdir(parents=True, exist_ok=True)
    def enrich(row):
        if row.get('provider') != 'StreamsCenter':return [row]
        cache = target / (hashlib.sha256(row['url'].encode()).hexdigest() + '.json')
        entries = None
        if not refresh:
            try:
                saved = json.loads(cache.read_text())
                if 0 <= time.time()-saved['time'] < 120:entries = saved['entries']
            except (OSError, ValueError, KeyError, TypeError):pass
        if entries is None:
            try:
                match = urlsplit(row['url']).path.rsplit('/',1)[-1]
                entries = json.loads(request('https://streamcenter.st/api/stream/iframe/'+quote(match,safe=''), timeout=3))
                if not isinstance(entries,list):return [row]
                cache.write_text(json.dumps({'time':time.time(),'entries':entries}),encoding='utf-8')
            except (SportError, OSError, ValueError):return [row]
        result = []
        for entry in entries:
            if not isinstance(entry,dict):continue
            address = entry.get('embedUrl','')
            if not isinstance(address,str) or urlsplit(address).scheme not in ('http','https'):continue
            result.append(dict(row, language=entry.get('language',''), embed_url=address))
        return result or [row]
    # Bounded work: uninspected events remain visible under Overige, never mislabeled.
    selected = [i for i,r in enumerate(rows) if r.get('provider')=='StreamsCenter'][:12]
    with ThreadPoolExecutor(max_workers=4) as pool:
        enriched = dict(zip(selected,pool.map(enrich,[rows[i] for i in selected])))
    return [item for i,row in enumerate(rows) for item in enriched.get(i,[row])]
