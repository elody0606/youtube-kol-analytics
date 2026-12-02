import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from streamlit.proto.TextInput_pb2 import TextInput

ROOT = Path(__file__).resolve().parents[1]

class AuthTests(unittest.TestCase):
    def app(self, password='offline-密码-only'):
        app = AppTest.from_file(str(ROOT/'app.py'))
        if password is not None:
            app.secrets['APP_PASSWORD'] = password
        return app

    def test_unverified_cannot_search_or_see_old_results(self):
        with patch('analytics.YouTubeClient') as client, patch('config.get_api_key') as key, patch('requests.sessions.Session.request', side_effect=AssertionError('network forbidden')):
            app = self.app()
            app.session_state['result'] = 'must remain hidden'
            app.run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.sidebar.slider), 0)
            self.assertEqual(len(app.checkbox), 0)
            self.assertEqual(len(app.dataframe), 0)
            self.assertEqual(len(app.get('download_button')), 0)
            self.assertEqual(app.text_input[0].proto.type, TextInput.PASSWORD)
            self.assertEqual([b.label for b in app.button], ['进入应用'])
            client.assert_not_called()
            key.assert_not_called()

    def test_wrong_then_correct_password_and_session(self):
        with patch('requests.sessions.Session.request', side_effect=AssertionError('network forbidden')):
            app = self.app().run()
            app.text_input[0].set_value('wrong')
            app.button[0].click().run()
            self.assertFalse(app.session_state['authenticated'])
            self.assertEqual(len(app.error), 1)
            self.assertEqual(len(app.checkbox), 0)
            self.assertEqual(app.text_input[0].value, '')
            app.text_input[0].set_value('offline-密码-only')
            app.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertTrue(app.session_state['authenticated'])
            self.assertEqual(len(app.text_input), 0)
            self.assertEqual(len(app.checkbox), 1)
            self.assertNotIn('_access_password', app.session_state)
            app.checkbox[0].check().run()
            app.button[0].click().run()
            self.assertEqual(len(app.dataframe), 2)
            self.assertEqual(len(app.exception), 0)

    def test_missing_and_blank_password_fail_closed(self):
        for value in [None, '', '   ']:
            with self.subTest(value=value), patch('analytics.YouTubeClient') as client:
                app = self.app(value)
                app.session_state['authenticated'] = True
                app.run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(len(app.error), 1)
                self.assertEqual(len(app.checkbox), 0)
                client.assert_not_called()

    def test_new_session_requires_password(self):
        app = self.app().run()
        self.assertEqual(app.title[0].value, '访问验证')
        self.assertEqual(len(app.checkbox), 0)
