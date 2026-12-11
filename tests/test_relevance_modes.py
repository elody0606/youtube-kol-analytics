"""Offline fixtures only: no real YouTube requests or credentials."""
import unittest
from datetime import date
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest
from video_relevance import relevance, filter_config, filter_description, CITY_MODE, CUSTOM_MODE, OFF_MODE
from video_monitor import search_videos, export_videos
from video_diagnostics import diagnose_video
from test_video_monitor import Client
from test_video_diagnostics import MockClient, TARGET


class CompetitorClient(Client):
    def get(self, endpoint, **params):
        result = super().get(endpoint, **params)
        if endpoint == 'videos':
            for video in result['items']:
                video['snippet']['title'] = 'Citystate Metropolis gameplay'
                if video['id'] == 'b':
                    video['snippet']['title'] = 'Unrelated game'
                if video['id'] == 'c':
                    video['snippet']['title'] = 'Preview'
                    video['snippet']['description'] = 'CITYSTATE—METROPOLIS demo'
        return result


class ModeTests(unittest.TestCase):
    def test_custom_normalization_and_aliases(self):
        for snippet in [{'title': 'ＣＩＴＹＳＴＡＴＥ—ＭＥＴＲＯＰＯＬＩＳ gameplay'},
                        {'description': 'Citystate\u200b Metropolis preview'},
                        {'title': '都市【竞品】介绍'}]:
            self.assertTrue(relevance(snippet, CUSTOM_MODE, ['Citystate Metropolis', '都市 竞品'])['相关'])
        self.assertFalse(relevance({'title':'City Masterplan'}, CUSTOM_MODE, ['Citystate Metropolis'])['相关'])
        self.assertFalse(relevance({'title':'Citystate Metropolis'})['相关'])
        self.assertTrue(relevance({}, OFF_MODE)['相关'])
        self.assertTrue(relevance({'title':'City Masterplan real estate'}, OFF_MODE)['相关'])
        self.assertEqual(filter_config(CUSTOM_MODE, [' CITYSTATE Metropolis ', 'citystate metropolis'])['过滤名称'], ['citystate metropolis'])

    def test_invalid_configuration_prevents_requests(self):
        for mode, aliases in [(CUSTOM_MODE, []), (CUSTOM_MODE, ['---', '  ']), ('unknown', [])]:
            client = CompetitorClient()
            with self.assertRaises(ValueError):
                search_videos(client, date(2026,1,1), date(2026,1,2), ['query'], relevance_mode=mode, aliases=aliases)
            self.assertEqual(client.requests, [])
            with self.assertRaises(ValueError):
                diagnose_video(client, TARGET, date(2026,1,1), date(2026,1,2), ['query'], relevance_mode=mode, aliases=aliases)
            self.assertEqual(client.requests, [])

    def test_search_rules_modes_and_query_independence(self):
        for mode, names, expected, filtered in [(CITY_MODE, [], [], 3),
                (CUSTOM_MODE, ['Citystate Metropolis'], ['c','a'], 1),
                (OFF_MODE, [], ['b','c','a'], 0)]:
            client = CompetitorClient()
            frame, _, calls, stats = search_videos(client, date(2026,1,1), date(2026,1,2),
                ['city builder'], 7, ['official_id'], mode, names)
            self.assertEqual(frame['视频ID'].tolist(), expected)
            self.assertEqual(stats['相关性过滤'], filtered)
            self.assertEqual(len(stats['相关性过滤明细']), filtered)
            self.assertEqual(stats['相关性模式'], mode)
            self.assertEqual(stats['官方ID排除'], 1)
            self.assertEqual(stats['时间或可见性排除'], 2)
            self.assertEqual(calls, {'search':2, 'videos':2})
            self.assertTrue(all(p['q']=='city builder' for e,p in client.requests if e=='search'))
            before = dict(client.calls)
            self.assertTrue(export_videos(frame))
            self.assertEqual(before, client.calls)

    def test_diagnostic_uses_same_mode(self):
        class CompetitorDiagnostic(MockClient):
            def get(self, endpoint, **params):
                result = super().get(endpoint, **params)
                if endpoint == 'videos':
                    result['items'][0]['snippet']['title'] = 'Citystate Metropolis'
                return result
        for mode, names, accepted in [(CITY_MODE, [], False), (CUSTOM_MODE, ['Citystate Metropolis'], True), (OFF_MODE, [], True)]:
            report = diagnose_video(CompetitorDiagnostic(found=True), TARGET, date(2026,1,1), date(2026,1,3),
                ['independent query'], 1, (), mode, names)
            self.assertEqual(report['relevance']['相关'], accepted)
            self.assertEqual(report['相关性模式'], mode)
            self.assertIn(filter_description(mode, names), report['findings'][-1])

    def test_ui_modes_and_reruns_do_not_request(self):
        client = CompetitorClient()
        with patch('requests.sessions.Session.request', side_effect=AssertionError('No network')), patch('video_monitor_ui.YouTubeClient', return_value=client):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'))
            app.secrets['APP_PASSWORD'] = 'fake-password'
            app.secrets['YOUTUBE_API_KEY'] = 'fake-key'
            app.session_state['authenticated'] = True
            app.run(); app.radio[0].set_value('新视频监测').run()
            self.assertEqual(app.selectbox[0].value, CITY_MODE)
            app.selectbox[0].set_value(CUSTOM_MODE).run()
            app.text_area[0].set_value('Citystate Metropolis').run()
            app.date_input[0].set_value(date(2026,1,1)); app.date_input[1].set_value(date(2026,1,2))
            app.text_area[1].set_value('city builder')
            app.text_area[2].set_value('official_id')
            app.number_input[0].set_value(7)
            app.button[0].click().run()
            self.assertFalse(app.exception)
            result = app.session_state['video_monitor_result']
            self.assertEqual(set(result[0]['视频ID']), {'a','c'})
            before = dict(client.calls)
            app.selectbox[1].set_value('播放量最高在前').run()
            app.selectbox[0].set_value(OFF_MODE).run()
            self.assertEqual(client.calls, before)
            self.assertEqual(app.session_state['video_monitor_result'][3]['相关性模式'], CUSTOM_MODE)
            self.assertTrue(any('已关闭游戏名称' in x.value for x in app.caption))
            self.assertFalse(app.exception)
