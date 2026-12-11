import unittest
from unittest.mock import Mock
from video_relevance import judge, relevance, MODE_CITY, MODE_CUSTOM, MODE_OFF, custom_names

class RelevanceModesTest(unittest.TestCase):
    def test_city_regression(self):
        for snippet in [
            {'title':'City Masterplan Reaction', 'description':''},
            {'title':'城市蓝图 新视频', 'description':''},
            {'title':'Cities Skylines 2', 'description':''},
            {'title':'City Masterplan real estate investment', 'description':''},
        ]:
            self.assertEqual(judge(snippet, MODE_CITY), relevance(snippet))
    def test_citystate_competitor(self):
        self.assertTrue(judge({'title':'Citystate Metropolis - first look'}, MODE_CUSTOM, ['Citystate Metropolis'])['相关'])
        self.assertTrue(judge({'title':'First look', 'description':'CITYSTATE: METROPOLIS'}, MODE_CUSTOM, ['Citystate Metropolis'])['相关'])
        self.assertFalse(judge({'title':'City Masterplan Reaction'}, MODE_CUSTOM, ['Citystate Metropolis'])['相关'])
    def test_multiple_aliases(self):
        self.assertTrue(judge({'title':'Metropolis Gameplay'}, MODE_CUSTOM, ['Citystate Metropolis','Metropolis'])['相关'])
        self.assertFalse(judge({'title':'Metropolitan news'}, MODE_CUSTOM, ['Metropolis'])['相关'])
    def test_off(self):
        self.assertTrue(judge({'title':'Unrelated real estate'}, MODE_OFF)['相关'])
    def test_validation(self):
        with self.assertRaises(ValueError):
            judge({}, MODE_CUSTOM, [])
        with self.assertRaises(ValueError):
            judge({}, 'unknown')
    def test_normalization(self):
        self.assertEqual(custom_names('Citystate Metropolis\ncitystate metropolis\n城市藍圖'), ['citystate metropolis','城市藍圖'])

if __name__ == '__main__':
    unittest.main()
