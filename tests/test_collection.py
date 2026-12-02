import unittest
from analytics import collect

class FakeClient:
    def get(self, endpoint, **params):
        if endpoint == 'search':
            return {'items': [{'snippet': {'channelId': 'c'}}] * 2}
        if endpoint == 'channels':
            return {'items': [{'id': 'c', 'snippet': {'title': 'City'},
                    'statistics': {'subscriberCount': '100'},
                    'contentDetails': {'relatedPlaylists': {'uploads': 'p'}}}]}
        if endpoint == 'playlistItems':
            return {'items': [{'contentDetails': {'videoId': 'v'}}]}
        if endpoint == 'videos':
            return {'items': [{'id': 'v', 'snippet': {'title': 'Cities: Skylines II',
                    'publishedAt': '2020-01-01T00:00:00Z'},
                    'status': {'privacyStatus': 'public'},
                    'statistics': {'viewCount': '50', 'likeCount': '2', 'commentCount': '1'}}]}
        raise AssertionError(endpoint)

class CollectionTests(unittest.TestCase):
    def test_discovery_and_details(self):
        summaries, videos, warnings = collect(FakeClient(), ['a', 'b'], 10, 5)
        self.assertEqual(len(summaries), 1)
        self.assertEqual(len(videos), 1)
        self.assertEqual(summaries[0]['匹配搜索词'], 'a, b')
        self.assertEqual(summaries[0]['Cities 内容占比'], 1)
        self.assertEqual(summaries[0]['基于播放量的互动率'], .06)
        self.assertTrue(summaries[0]['30天数量是否完整'])
        self.assertEqual(warnings, [])
