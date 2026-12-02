import unittest
from datetime import date
from io import BytesIO
from zipfile import ZipFile
from video_relevance import relevance, DEFAULT_VIDEO_KEYWORDS
from video_monitor import search_videos, export_videos
from video_diagnostics import diagnose_video
from test_video_monitor import Client
from test_video_diagnostics import MockClient, TARGET

class RelevanceTests(unittest.TestCase):
    def test_names_case_spacing_punctuation(self):
        for title in ['City Masterplan','CITY MASTERPLAN','city masterplan','City  Master Plan',
                      'CITY—MASTERPLAN Reaction', 'City_Masterplan', 'Ｃｉｔｙ Ｍａｓｔｅｒｐｌａｎ',
                      'City.Masterplan', 'City\u200b Masterplan', '城市蓝图', '城市 藍圖', '城市【蓝图】']:
            with self.subTest(title=title): self.assertTrue(relevance({'title':title})['相关'])
        self.assertTrue(relevance({'title':'Cities: Skylines 2 comparison', 'description':'Compared to City Masterplan'})['相关'])
        self.assertTrue(relevance({'description':'城市蓝图 Reaction'})['相关'])
    def test_generic_and_real_world_excluded(self):
        for title in ['Cities: Skylines 2 gameplay', 'city builder simulation', 'City planning',
                      'Masterplan', 'My City Masterplanner', '房地产楼盘介绍',
                      'City Masterplan urban planning municipal hearing', '城市蓝图 房地产 楼盘介绍']:
            with self.subTest(title=title): self.assertFalse(relevance({'title':title})['相关'])
        self.assertTrue(relevance({'title':'City Masterplan game urban planning gameplay'})['相关'])
    def test_discovery_filter_export_and_diagnostic_consistent(self):
        class Mixed(Client):
            def get(self, endpoint, **params):
                result=super().get(endpoint,**params)
                if endpoint=='videos':
                    for v in result['items']:
                        if v['id']=='b': v['snippet']['title']='Cities Skylines 2 gameplay'
                        if v['id']=='c': v['snippet']['title']='City Masterplan real estate property development'
                return result
        client=Mixed()
        frame,_,_,diagnostics=search_videos(client,date(2026,1,1),date(2026,1,2),['"City Masterplan"','"城市蓝图"'],7,['official_id'])
        self.assertEqual(frame['视频ID'].tolist(),['a'])
        self.assertEqual(diagnostics['相关性过滤'],2)
        self.assertEqual({x['视频ID'] for x in diagnostics['相关性过滤明细']},{'b','c'})
        self.assertTrue(all('原因' in x for x in diagnostics['相关性过滤明细']))
        self.assertEqual([p['q'] for e,p in client.requests if e=='search'][0], '"City Masterplan"')
        with ZipFile(BytesIO(export_videos(frame))) as z:
            strings=z.read('xl/sharedStrings.xml').decode()
            self.assertNotIn('Cities Skylines 2 gameplay',strings)
            self.assertNotIn('property development',strings)
        class Unrelated(MockClient):
            def get(self,endpoint,**params):
                r=super().get(endpoint,**params)
                if endpoint=='videos': r['items'][0]['snippet']['title']='Cities Skylines 2';r['items'][0]['snippet']['description']=''
                return r
        report=diagnose_video(Unrelated(found=True),TARGET,date(2026,1,1),date(2026,1,3),['"City Masterplan"'],1)
        self.assertFalse(report['relevance']['相关'])
        self.assertIsNotNone(report['metadata'])
        self.assertTrue(report['queries'][0]['目标是否返回'])
    def test_exact_defaults(self):
        self.assertEqual(DEFAULT_VIDEO_KEYWORDS.splitlines(),['"City Masterplan"','"城市蓝图"'])
