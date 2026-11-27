import importlib.util
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'video-mod'/f'{name}.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
sport=load('sport_sources')

class Upgrade(unittest.TestCase):
    def test_extra_sports_are_classified_before_generic_world_cup(self):
        cases={'UFC 321':'MMA / UFC','GLORY kickboxing':'Boksen / kickboksen','UCI World Cup cycling':'Wielrennen','ATP tennis':'Tennis','World Cup speed skating':'Schaatsen','UEFA league':'Voetbal'}
        for title,expected in cases.items():self.assertEqual(sport.sport_for(title),expected)
        self.assertIsNone(sport.sport_for('NFL football'))

    def test_event_country_is_not_commentary_language(self):
        self.assertEqual(sport.language_code('Netherlands vs England'),'other')
        self.assertEqual(sport.language_code(None),'other')
        self.assertEqual(sport.language_code('Dutch'),'nl')
        self.assertEqual(sport.language_code('English'),'en')

    def test_language_metadata_cached_and_exact_stream_preserved(self):
        row=dict(url='https://streamcenter.st/watch/match',provider='StreamsCenter',sport='Voetbal',title='Match',detail='20:00')
        entries=[dict(language='Dutch',embedUrl='https://example.org/nl'),dict(language='English',embedUrl='https://example.org/en'),dict(language='Russian',embedUrl='https://example.org/ru')]
        with tempfile.TemporaryDirectory() as tmp,patch.object(sport,'request',return_value=json.dumps(entries)) as request,patch.object(sport,'events',return_value=([row],[])):
            nl=sport.hub_events('Voetbal',Path(tmp),'/addon')
            en=sport.hub_events('Voetbal',Path(tmp),'/addon',language='en')
            other=sport.hub_events('Voetbal',Path(tmp),'/addon',language='other')
            self.assertEqual([r['embed_url'] for r in nl['results']],['https://example.org/nl'])
            self.assertEqual(en['results'][0]['embed_url'],'https://example.org/en')
            self.assertEqual(other['results'][0]['embed_url'],'https://example.org/ru')
            self.assertEqual(request.call_count,1)
        with patch.object(sport,'request',return_value='"https://example.org/live.m3u8"') as req:
            sport.resolve(en['results'][0])
            self.assertEqual(req.call_args.args[0],'https://example.org/en')

    def test_missing_language_is_visible_only_in_other(self):
        row=dict(url='https://example.org',provider='FawaNews',sport='Voetbal',title='Nederland',detail='20:00')
        with tempfile.TemporaryDirectory() as tmp,patch.object(sport,'events',return_value=([row],[])):
            self.assertEqual(sport.hub_events('Voetbal',Path(tmp),'/addon')['results'],[])
            self.assertEqual(len(sport.hub_events('Voetbal',Path(tmp),'/addon',language='other')['results']),1)

    def test_single_portrait_stays_for_session_then_advances(self):
        welcome=load('welcome');props={}
        window=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=lambda k,v:props.update({k:v}))
        with tempfile.TemporaryDirectory() as tmp:
            addon=types.SimpleNamespace(getAddonInfo=lambda k:tmp if k=='profile' else '/addon')
            with patch.dict('sys.modules',{'xbmcgui':types.SimpleNamespace(Window=lambda _:window),'xbmcaddon':types.SimpleNamespace(Addon=lambda _:addon),'xbmcvfs':types.SimpleNamespace(translatePath=lambda x:x)}):
                first=welcome.prepare();self.assertEqual(welcome.prepare(),first)
                props.clear();second=welcome.prepare();self.assertNotEqual(second,first)
                self.assertTrue(second.endswith('portret-2.jpg'))

    def test_both_layouts_have_top_navigation_and_reachable_controls(self):
        for filename in ('Krispijn.xml','Krispijn-Fuse.xml'):
            root=ET.parse(ROOT/'video-mod/resources/skins/Default/1080i'/filename).getroot()
            controls={e.get('id'):e for e in root.find('controls') if e.get('id')}
            self.assertEqual(controls['50'].findtext('orientation'),'horizontal')
            self.assertLess(int(controls['50'].findtext('top')),100)
            self.assertEqual([c for c in controls if 300<=int(c)<=306],['300'])
            for control in ('51','80','81','83','84','90','95','96','97'):self.assertIn(control,controls)
            for node in root.iter():
                if node.tag in ('onleft','onright','onup','ondown') and (node.text or '').isdigit():self.assertIn(node.text,controls)
            self.assertEqual(controls['60'].find('itemlayout').get('width'),'240')
