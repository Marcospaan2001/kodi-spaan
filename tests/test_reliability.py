import importlib.util,io,tempfile,unittest
from pathlib import Path
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
def load(name):
 s=importlib.util.spec_from_file_location(name,ROOT/'video-mod'/f'{name}.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
accounts=load('accounts');catalogue=load('catalogue');sports=load('sport_sources')

def response(body,url):
 r=io.BytesIO(body.encode());r.geturl=lambda:url;return r

class Reliability(unittest.TestCase):
 def test_expired_oauth_token_is_verified_before_returning_replacement(self):
  old={'rd.token':'old','rd.refresh':'refresh','rd.client_id':'client','rd.secret':'secret'}
  addon=SimpleNamespace(getSetting=lambda k:old.get(k,''))
  with patch.object(accounts,'request',side_effect=[accounts.AccountError('expired',status=401),{'access_token':'new','refresh_token':'new-refresh'},{'username':'demo','type':'premium','premium':99}]) as req:
   user,state,values=accounts.check_connection(addon)
  self.assertEqual(values['rd.token'],'new');self.assertEqual(old['rd.token'],'old')
  self.assertEqual(req.call_args.kwargs['token'],'new');self.assertEqual(user['username'],'demo')
 def test_invalid_personal_key_does_not_attempt_oauth(self):
  addon=SimpleNamespace(getSetting=lambda k:'invalid' if k=='rd.token' else '')
  with patch.object(accounts,'request',side_effect=accounts.AccountError('bad',status=401)) as req:
   with self.assertRaisesRegex(accounts.AccountError,'apitoken'):accounts.check_connection(addon)
  self.assertEqual(req.call_count,1)
 def test_rejected_new_token_never_returns_credentials_to_save(self):
  addon=SimpleNamespace(getSetting=lambda k:'old')
  with patch.object(accounts,'request',side_effect=[accounts.AccountError('bad',status=401),{'access_token':'new'},accounts.AccountError('rejected',status=401)]):
   with self.assertRaises(accounts.AccountError):accounts.check_connection(addon)
 def test_401_code_survives_without_token_in_message(self):
  error=HTTPError('https://example.invalid',401,'bad',{},io.BytesIO(b'{"error":"bad_token"}'))
  with patch.object(accounts,'urlopen',side_effect=error):
   with self.assertRaises(accounts.AccountError) as caught:accounts.request('rest/1.0/user',token='PRIVATE')
  self.assertEqual(caught.exception.status,401);self.assertNotIn('PRIVATE',str(caught.exception))
 def test_trending_excludes_unreleased_unknown_and_invalid_dates(self):
  data={'results':[{'id':1,'release_date':'2020-01-01'},{'id':2,'release_date':'2099-01-01'},{'id':3},{'id':4,'release_date':'not-a-date'},{'id':5,'krispijn_type':'tvshow','first_air_date':'2021-01-01'}]}
  result=catalogue.released_catalogue(data,'trending',date(2026,12,11))
  self.assertEqual([r['id'] for r in result['results']],[1,5]);self.assertEqual(len(data['results']),5)
 def test_trending_cache_also_filters_future_titles(self):
  rows=[{'id':1,'release_date':'2000-01-01','media_type':'movie'},{'id':2,'release_date':'2099-01-01','media_type':'movie'}]
  with tempfile.TemporaryDirectory() as tmp:
   c=catalogue.Catalogue('',tmp,transport=lambda _:dict(results=rows,total_pages=1))
   try:
    self.assertEqual(len(c.fetch('trending')['results']),1)
    self.assertEqual(len(c.fetch('trending')['results']),1)
   finally:c.close()
 def test_highest_muxed_variant_selected_even_when_low_is_first(self):
  master='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=1280x720\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=3000,RESOLUTION=1920x1080\nhigh.m3u8\n'
  with patch.object(sports,'urlopen',side_effect=[response(master,'https://e/master.m3u8'),response('#EXTM3U\n#EXTINF:5,\nsegment.ts\n','https://e/high.m3u8')]) as http:
   result=sports.playable_stream([dict(url='https://e/master.m3u8')])
  self.assertEqual(result['url'],'https://e/high.m3u8');self.assertIn('1080p',result['quality'])
 def test_external_audio_keeps_master(self):
  master='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=3000,RESOLUTION=1920x1080,AUDIO="audio"\nhigh.m3u8\n'
  with patch.object(sports,'urlopen',side_effect=[response(master,'https://e/master.m3u8'),response('#EXTM3U\n#EXTINF:5,\ns.ts\n','https://e/high.m3u8')]):result=sports.playable_stream([dict(url='https://e/master.m3u8')])
  self.assertEqual(result['url'],'https://e/master.m3u8');self.assertIn('maximaal',result['quality'])
 def test_offline_highest_variant_falls_back_to_720p(self):
  master='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=1280x720\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=3000,RESOLUTION=1920x1080\nhigh.m3u8\n'
  with patch.object(sports,'urlopen',side_effect=[response(master,'https://e/master.m3u8'),OSError('offline'),response('#EXTM3U\n#EXTINF:5,\ns.ts\n','https://e/low.m3u8')]):result=sports.playable_stream([dict(url='https://e/master.m3u8')])
  self.assertEqual(result['url'],'https://e/low.m3u8');self.assertIn('720p',result['quality'])


class SportCache(unittest.TestCase):
 def test_partial_cached_row_does_not_break_hub(self):
  import json,time
  with tempfile.TemporaryDirectory() as tmp:
   Path(tmp,'sports-events.json').write_text(json.dumps({'time':time.time(),'rows':[{'sport':'Voetbal','title':'broken'}],'errors':[]}))
   with patch.object(sports,'request') as req:
    data=sports.hub_events('Voetbal',Path(tmp),'/addon')
   self.assertEqual(data['results'],[]);req.assert_not_called()
 def test_changed_provider_page_keeps_other_provider(self):
  row=dict(sport='Voetbal',title='Match',detail='League',url='https://e/match',provider='StreamsCenter')
  with tempfile.TemporaryDirectory() as tmp,patch.object(sports,'request',return_value='page'),patch.object(sports,'parse_fawa',side_effect=TypeError('changed markup')),patch.object(sports,'parse_center',return_value=[row]):
   rows,errors=sports.events('Voetbal',Path(tmp))
  self.assertEqual(rows,[row]);self.assertEqual(errors,['FawaNews'])
