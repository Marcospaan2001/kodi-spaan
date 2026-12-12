"""Controleer hubdetails en navigatie zonder Kodi."""
import ast
import types
import unittest
from pathlib import Path
from unittest.mock import Mock
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[1]
class HubInterface(unittest.TestCase):
    def setUp(self):
        source=ast.parse((ROOT / 'video-mod/experience.py').read_text())
        launch=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='launch')
        definitions=[n for n in launch.body if isinstance(n,ast.ClassDef) and n.name=='Cinema']
        self.namespace={'xbmcgui':types.SimpleNamespace(WindowXML=object)}
        exec(compile(ast.Module(body=definitions,type_ignores=[]),'hub','exec'),self.namespace)

    def test_sport_details_do_not_require_a_native_selected_item(self):
        cinema=object.__new__(self.namespace['Cinema'])
        cinema.section='sports';cinema.detail_key=None
        cinema.getFocusId=Mock(return_value=63)
        cinema.setProperty=Mock()
        cinema.selected=Mock(return_value={'krispijn_type':'sport_event','title':'Event','poster_path':'/addon/sport.png'})
        image=Mock()
        image.getSelectedItem.side_effect=RuntimeError('Native list not ready')
        cinema.getControl=Mock(return_value=image)
        cinema.focus_details()
        image.getSelectedItem.assert_not_called()
        image.setImage.assert_called_with('/addon/sport.png')

    def test_restored_sidebar_has_reachable_controls_and_family(self):
        for name in ('Krispijn.xml', 'Krispijn-Fuse.xml'):
            root = ET.parse(ROOT / 'video-mod/resources/skins/Default/1080i' / name)
            controls = {node.get('id'): node for node in root.findall('./controls/control') if node.get('id')}
            self.assertNotEqual(controls['50'].findtext('orientation'), 'horizontal')
            self.assertEqual(int(controls['50'].findtext('left')), 22)
            self.assertTrue(all(str(i) in controls for i in range(300, 307)))
            for node in root.iter():
                if node.tag in ('onleft', 'onright', 'onup', 'ondown') and (node.text or '').isdigit():
                    self.assertIn(node.text, controls)
