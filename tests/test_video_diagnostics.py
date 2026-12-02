import unittest
from datetime import date
from video_diagnostics import parse_video_id, diagnose_video
from analytics import APIError

TARGET = 'abcdefghijk'

class MockClient:
    def __init__(self, found=False, capped=False, missing=False, fail=False):
        self.calls={}; self.found=found; self.capped=capped; self.missing=missing; self.fail=fail
    def get(self, endpoint, **params):
        self.calls[endpoint]=self.calls.get(endpoint,0)+1
        if endpoint=='videos':
            return {'items':[] if self.missing else [{'id':TARGET,'snippet':{
                'title':'MOCK City Masterplan Reaction','description':'mock only',
                'channelId':'mock_creator','channelTitle':'Mock Third Party',
                'publishedAt':'2026-01-02T12:00:00Z'},'status':{'privacyStatus':'public'}}]}
        if self.fail: raise APIError('模拟配额失败',fatal=True)
        return {'items':[{'id':{'videoId':TARGET if self.found else 'other_id'}}],
                **({'nextPageToken':'next'} if self.capped else {})}

class DiagnosticTests(unittest.TestCase):
    def test_user_sample_is_parse_only_not_real_metadata(self):
        self.assertEqual(parse_video_id('https://www.youtube.com/watch?v=hMrN5LPHD7Y'), 'hMrN5LPHD7Y')
    def test_urls_and_invalid_hosts(self):
        for value in [TARGET,'https://youtu.be/'+TARGET+'?t=1','https://youtube.com/shorts/'+TARGET,
                      'https://youtube.com/watch?v='+TARGET+'&t=5','https://youtube.com/embed/'+TARGET]:
            self.assertEqual(parse_video_id(value),TARGET)
        for value in ['bad','https://youtube.com.evil.test/watch?v='+TARGET,'https://evil.test/'+TARGET]:
            with self.assertRaises(ValueError): parse_video_id(value)
    def run_diagnostic(self,client=None,start=date(2026,1,1),excluded=(),keywords=None):
        return diagnose_video(client or MockClient(),TARGET,start,date(2026,1,3),keywords or ['City Masterplan'],1,excluded)
    def test_not_returned_and_no_manual_result_insertion(self):
        report=self.run_diagnostic()
        self.assertIsNotNone(report['metadata'])
        self.assertFalse(report['queries'][0]['目标是否返回'])
        self.assertTrue(any('API搜索未返回' in f for f in report['findings']))
        self.assertNotIn('results',report)
        self.assertEqual(report['calls'],{'videos':1,'search':1})
    def test_cap_and_keyword_hint(self):
        r=self.run_diagnostic(MockClient(capped=True),keywords=['unmatched term'])
        self.assertTrue(r['queries'][0]['分页截断'])
        self.assertTrue(any('关键词字面不匹配' in f for f in r['findings']))
    def test_date_and_official_separate_from_return(self):
        r=self.run_diagnostic(MockClient(found=True),start=date(2026,1,3),excluded=['mock_creator'])
        self.assertTrue(r['queries'][0]['目标是否返回'])
        self.assertFalse(r['metadata']['日期范围内'])
        self.assertTrue(r['metadata']['命中官方排除ID'])
        self.assertTrue(any('日期过滤' in f for f in r['findings']))
        self.assertTrue(any('官方频道排除' in f for f in r['findings']))
    def test_missing_details_and_failure(self):
        r=self.run_diagnostic(MockClient(missing=True))
        self.assertIsNone(r['metadata'])
        self.assertNotIn('search',r['calls'])
        r=self.run_diagnostic(MockClient(fail=True),keywords=['one','two'])
        self.assertEqual(len(r['queries']),1)
        self.assertTrue(r['warnings'])

class DiagnosticUIIndependentTests(unittest.TestCase):
    def test_diagnostic_does_not_populate_normal_results(self):
        from pathlib import Path
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        root=Path(__file__).resolve().parents[1]
        with patch('requests.sessions.Session.request',side_effect=AssertionError('network forbidden')),patch('video_monitor_ui.YouTubeClient',return_value=MockClient()):
            app=AppTest.from_file(str(root/'app.py'))
            app.secrets['APP_PASSWORD']='fake-password'
            app.secrets['YOUTUBE_API_KEY']='fake-key'
            app.session_state['authenticated']=True
            app.run();app.radio[0].set_value('新视频监测').run()
            app.text_input[0].set_value(TARGET)
            app.date_input[2].set_value(date(2026,1,1));app.date_input[3].set_value(date(2026,1,3))
            app.button[1].click().run()
            self.assertEqual(len(app.exception),0)
            self.assertIn('known_video_diagnostic',app.session_state)
            self.assertNotIn('video_monitor_result',app.session_state)
            self.assertEqual(len(app.get('download_button')),0)
