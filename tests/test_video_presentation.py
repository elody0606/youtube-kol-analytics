import unittest
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import pandas as pd
from video_monitor import COLUMNS, export_videos
from video_presentation import FIRST_COLUMNS, presentation_frame, video_table_html

class PresentationTests(unittest.TestCase):
    def frame(self):
        return pd.DataFrame([{'视频ID':'old','标题':'<script>alert(1)</script>', '视频链接':'https://www.youtube.com/watch?v=old','频道ID':'channel','频道名称':'频道 & 名称','频道链接':'https://www.youtube.com/channel/channel','发布时间 UTC':'2026-01-01T01:02:59Z','播放量':1234567,'点赞数':2,'评论数':1,'匹配关键词':'one | two'},
          {'视频ID':'new','标题':'New title','视频链接':'https://www.youtube.com/watch?v=new','频道ID':'second','频道名称':'Second','频道链接':'https://www.youtube.com/channel/second','发布时间 UTC':'2026-01-02T00:00:30Z','播放量':10,'点赞数':None,'评论数':0,'匹配关键词':'one'}],columns=COLUMNS)
    def test_order_format_links_and_no_mutation(self):
        frame=self.frame();original=frame.copy(deep=True)
        shown=presentation_frame(frame)
        self.assertEqual(shown.columns[:5].tolist(),FIRST_COLUMNS)
        self.assertNotIn('视频ID',shown.columns)
        self.assertEqual(shown['播放量'].tolist(),[10,1234567])
        self.assertEqual(presentation_frame(frame,'播放量最高在前')['播放量'].tolist(),[1234567,10])
        html=video_table_html(frame)
        self.assertIn('1,234,567',html)
        self.assertIn('2026-01-01 01:02',html)
        self.assertNotIn('01:02:59',html)
        self.assertNotIn('<script>',html)
        self.assertIn('&lt;script&gt;',html)
        self.assertIn('>频道 &amp; 名称</a>',html)
        self.assertIn('>New title</a>',html)
        self.assertNotIn('<th scope="col" style="padding:8px;text-align:left;white-space:nowrap">视频ID',html)
        pd.testing.assert_frame_equal(frame,original)
    def test_export_columns_typed_dates_numeric_views_and_links(self):
        with ZipFile(BytesIO(export_videos(self.frame(),'播放量最高在前'))) as z:
            ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            strings=[''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si',ns)]
            root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
            rows=root.findall('s:sheetData/s:row',ns)
            headers=[strings[int(c.find('s:v',ns).text)] for c in rows[0]]
            self.assertEqual(headers[:5],FIRST_COLUMNS)
            self.assertIn('视频ID',headers)
            self.assertIn('匹配关键词',headers)
            self.assertEqual(rows[1][1].find('s:v',ns).text,'1234567')
            self.assertNotEqual(rows[1][0].get('t'),'s')
            self.assertGreaterEqual(len(root.findall('s:hyperlinks/s:hyperlink',ns)),6)
            styles=z.read('xl/styles.xml').decode()
            self.assertIn('yyyy-mm-dd hh:mm',styles)
            self.assertIn('#,##0',styles)
    def test_empty(self):
        self.assertEqual(presentation_frame(pd.DataFrame(columns=COLUMNS)).columns[:5].tolist(),FIRST_COLUMNS)
        self.assertTrue(export_videos(pd.DataFrame(columns=COLUMNS)))
