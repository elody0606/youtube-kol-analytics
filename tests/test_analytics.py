import unittest
from datetime import datetime, timezone
from io import BytesIO
from zipfile import ZipFile
from unittest.mock import Mock, patch
from analytics import analyze, demo, excel_bytes, YouTubeClient, APIError, collect

class AnalyticsTests(unittest.TestCase):
    def test_missing_and_zero(self):
        channel = {'id': 'x', 'snippet': {'title': 'x'}, 'statistics': {'hiddenSubscriberCount': True}}
        now = datetime.now(timezone.utc)
        rows = [{'播放量': 0, '点赞数': None, '评论数': 0,
                 'Cities 相关': False, '发布时间 UTC': now.isoformat()}]
        result = analyze(channel, rows, rows, now, True)
        self.assertIsNone(result['订阅人数'])
        self.assertIsNone(result['基于播放量的互动率'])
        self.assertIsNone(result['播放订阅比'])
        self.assertEqual(result['最近30天发布数量'], 1)

    def test_export_literal_and_sheets(self):
        summary, videos = demo()
        summary.loc[0, '频道名称'] = '=1+1'
        with ZipFile(BytesIO(excel_bytes(summary, videos))) as archive:
            workbook = archive.read('xl/workbook.xml').decode()
            self.assertIn('KOL Summary', workbook)
            self.assertIn('Video Details', workbook)
            self.assertNotIn('<f>', archive.read('xl/worksheets/sheet1.xml').decode())
        self.assertEqual(len(videos), 60)

    def test_quota_stops_without_retry(self):
        client = YouTubeClient('fake')
        response = Mock(status_code=403)
        response.json.return_value = {'error': {'errors': [{'reason': 'quotaExceeded'}]}}
        client.session.get = Mock(return_value=response)
        summary, videos, warnings = collect(client, ['test'], 20, 10)
        self.assertEqual(summary, [])
        self.assertTrue(warnings)
        self.assertEqual(client.session.get.call_count, 1)

    @patch('analytics.time.sleep')
    def test_transient_retry(self, sleep):
        client = YouTubeClient('fake')
        first, second = Mock(status_code=503), Mock(status_code=200)
        first.json.return_value = {'error': {}}
        second.json.return_value = {'items': []}
        client.session.get = Mock(side_effect=[first, second])
        self.assertEqual(client.get('videos'), {'items': []})
        self.assertEqual(client.calls['videos'], 2)

if __name__ == '__main__':
    unittest.main()
