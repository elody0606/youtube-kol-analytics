import os
import unittest
from unittest.mock import patch
import config
from streamlit.errors import StreamlitSecretNotFoundError
from streamlit.testing.v1 import AppTest
from pathlib import Path

class ConfigTests(unittest.TestCase):
    def test_cloud_priority(self):
        with patch.object(config.st, 'secrets', {'YOUTUBE_API_KEY': 'fake-cloud'}), patch.dict(os.environ, {'YOUTUBE_API_KEY': 'fake-local'}):
            self.assertEqual(config.get_api_key(), 'fake-cloud')

    def test_no_secrets_local_env(self):
        with patch.object(config.st, 'secrets') as secrets, patch.dict(os.environ, {'YOUTUBE_API_KEY': 'fake-local'}):
            secrets.get.side_effect = StreamlitSecretNotFoundError('not configured')
            self.assertEqual(config.get_api_key(), 'fake-local')

    def test_dotenv_fallback(self):
        def load(*args, **kwargs):
            os.environ['YOUTUBE_API_KEY'] = 'fake-dotenv'
        with patch.object(config.st, 'secrets', {}), patch.dict(os.environ, {}, clear=True), patch.object(config, 'load_dotenv', side_effect=load):
            self.assertEqual(config.get_api_key(), 'fake-dotenv')

    def test_missing_key(self):
        with patch.object(config.st, 'secrets', {}), patch.dict(os.environ, {}, clear=True), patch.object(config, 'load_dotenv'):
            self.assertEqual(config.get_api_key(), '')

    def test_cloud_key_reaches_client_without_network(self):
        root = Path(__file__).resolve().parents[1]
        with patch('requests.sessions.Session.request', side_effect=AssertionError('network forbidden')), patch('analytics.YouTubeClient') as client, patch('analytics.collect', return_value=([], [], [])):
            app = AppTest.from_file(str(root/'app.py'))
            app.secrets['APP_PASSWORD'] = 'offline-test-only'
            app.session_state['authenticated'] = True
            app.run()
            app.secrets['YOUTUBE_API_KEY'] = 'fake-cloud'
            app.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            client.assert_called_once_with('fake-cloud')

