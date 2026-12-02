import ast
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]

class StandaloneTests(unittest.TestCase):
    def test_no_monitor_dependency(self):
        tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
        imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertFalse(any(name and name.startswith('monitor') for name in imports))

    def test_demo_without_network(self):
        with patch('requests.sessions.Session.request', side_effect=AssertionError('No network in offline test')):
            app = AppTest.from_file(str(ROOT / 'app.py'))
            app.secrets['APP_PASSWORD'] = 'offline-test-only'
            app.session_state['authenticated'] = True
            app.run(timeout=30)
            self.assertEqual(len(app.exception), 0)
            app.checkbox[0].check().run()
            app.button[0].click().run(timeout=30)
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.dataframe), 2)
            self.assertEqual(len(app.session_state['result'][0]), 3)
            self.assertEqual(len(app.session_state['result'][1]), 60)
            self.assertEqual(len(app.get('download_button')), 1)

