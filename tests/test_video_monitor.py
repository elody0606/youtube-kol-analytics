import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from zipfile import ZipFile
import pandas as pd
from streamlit.testing.v1 import AppTest
from analytics import APIError
from video_monitor import search_videos, utc_bounds, export_videos, COLUMNS

class Client:
    def __init__(self):
        self.calls, self.requests = {}, []
    def get(self, endpoint, **params):
        self.calls[endpoint] = self.calls.get(endpoint,0)+1
        self.requests.append((endpoint,params))
        if endpoint == 'search':
            ids = ['a','b','official','outside','end'] if 'pageToken' not in params else ['a','c']
            return {'items':[{'id':{'videoId':v}} for v in ids], **({'nextPageToken':'next'} if 'pageToken' not in params else {})}
        if endpoint == 'videos':
            times = {'a':'2026-01-01T00:00:00Z','b':'2026-01-02T23:59:59Z','c':'2026-01-02T12:00:00Z','official':'2026-01-02T10:00:00Z','outside':'2025-12-31T23:59:59Z','end':'2026-01-03T00:00:00Z'}
            return {'items':[{'id':v, 'snippet':{'title':'=City Masterplan Reaction '+v,'channelId':'official_id' if v=='official' else 'third_'+v,'channelTitle':'City Masterplan','publishedAt':times[v]},'statistics':{'viewCount':'0'},'status':{'privacyStatus':'public'}} for v in params['id'].split(',')]}
        raise AssertionError(endpoint)

class VideoTests(unittest.TestCase):
    def search(self,client=None,limit=7):
        return search_videos(client or Client(), date(2026,1,1), date(2026,1,2), ['City Masterplan','城市蓝图'],limit,['official_id'])
    def test_boundaries_dedup_sort_and_keyword_union(self):
        client=Client()
        frame,warnings,calls,d=self.search(client)
        self.assertEqual(frame['视频ID'].tolist(),['b','c','a'])
        self.assertTrue(all('城市蓝图' in x and 'City Masterplan' in x for x in frame['匹配关键词']))
        self.assertEqual(len(set(frame['频道ID'])),3) # No channel limit.
        self.assertEqual(d['官方ID排除'],1)
        self.assertEqual(d['时间或可见性排除'],2)
        self.assertGreater(d['重复视频条数'],0)
        self.assertTrue(frame['点赞数'].isna().all())
        self.assertEqual(frame.iloc[0]['播放量'],0)
        searches=[p for e,p in client.requests if e=='search']
        self.assertEqual(len(searches),4)
        for p in searches:
            self.assertEqual(p['publishedAfter'],'2026-01-01T00:00:00Z')
            self.assertEqual(p['publishedBefore'],'2026-01-03T00:00:00Z')
            self.assertEqual(p['order'],'date')
            self.assertNotIn('regionCode',p)
        self.assertEqual(sum(len(p['id'].split(',')) for e,p in client.requests if e=='videos'),6)
    def test_invalid_dates_and_limits(self):
        with self.assertRaises(ValueError): utc_bounds(date(2026,2,1),date(2026,1,1))
        with self.assertRaises(ValueError): self.search(limit=501)
    def test_cap(self):
        frame,warnings,*_=self.search(limit=5)
        self.assertTrue(any('上限' in x for x in warnings))
    def test_error_preserves_completed_videos(self):
        client=Client();original=client.get
        def get(endpoint,**params):
            if endpoint=='search' and 'pageToken' in params:
                raise APIError('模拟配额不足',fatal=True)
            return original(endpoint,**params)
        client.get=get
        frame,warnings,*_=self.search(client)
        self.assertEqual(set(frame['视频ID']),{'a','b'})
        self.assertTrue(warnings)
    def test_excel_sort_links_literal_and_empty(self):
        frame,*_=self.search()
        data=export_videos(frame.iloc[::-1])
        with ZipFile(BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            xml=z.read('xl/worksheets/sheet1.xml').decode()
            self.assertIn('autoFilter',xml)
            self.assertIn('hyperlinks',xml)
            self.assertNotIn('<f>',xml)
            self.assertIn('Latest Videos',z.read('xl/workbook.xml').decode())
            strings=z.read('xl/sharedStrings.xml').decode()
            self.assertLess(strings.index('Reaction b'),strings.index('Reaction a'))
        self.assertGreater(len(export_videos(pd.DataFrame(columns=COLUMNS))),0)
    def test_ui_auth_gate_then_mock_search_and_download(self):
        root=Path(__file__).resolve().parents[1]
        with patch('requests.sessions.Session.request',side_effect=AssertionError('No API calls')),patch('video_monitor_ui.YouTubeClient',return_value=Client()):
            app=AppTest.from_file(str(root/'app.py'))
            app.secrets['APP_PASSWORD']='fake-password'
            app.secrets['YOUTUBE_API_KEY']='fake-api-key'
            app.run()
            self.assertEqual(len(app.radio),0) # Mode switch is protected.
            app.text_input[0].set_value('fake-password');app.button[0].click().run()
            app.radio[0].set_value('新视频监测').run()
            app.date_input[0].set_value(date(2026,1,1));app.date_input[1].set_value(date(2026,1,2))
            app.number_input[0].set_value(7)
            app.button[0].click().run()
            self.assertEqual(len(app.exception),0)
            self.assertTrue(any('新视频监测结果' in element.value for element in app.markdown))
            self.assertEqual(len(app.get('download_button')),1)


