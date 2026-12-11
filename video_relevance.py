"""City Masterplan identity matching, shared by discovery and diagnostics."""
import html
import re
import unicodedata

DEFAULT_VIDEO_KEYWORDS = '"City Masterplan"\n"城市蓝图"'
NAME = re.compile(r'(?<![a-z0-9])city\s*master\s*plan(?![a-z0-9])|城\s*市\s*[蓝藍]\s*[图圖]', re.I)
REAL_WORLD = re.compile(r'real\s+estate|property\s+(?:development|investment|tour)|urban\s+planning|municipal|zoning\s+hearing|房地产|房地產|楼盘|樓盤|市政规划|市政規劃|现实城市规划|現實城市規劃')
GAME = re.compile(r'\b(?:game|gameplay|gaming|steam|reaction|trailer|simulation|review|spiel|juego|jogo)\b|游戏|遊戲|实机|實機|试玩|試玩|预告|預告|ゲーム|게임|cities\s+skylines')


def normalize(value):
    text = unicodedata.normalize('NFKC', html.unescape(value or '')).casefold()
    text = re.sub(r'[\u200b-\u200d\ufeff]', '', text)
    return re.sub(r'[\W_]+', ' ', text, flags=re.UNICODE).strip()


def _city_masterplan_relevance(snippet):
    title, description = normalize(snippet.get('title')), normalize(snippet.get('description'))
    fields = [label for label, text in [('标题', title), ('简介', description)] if NAME.search(text)]
    if not fields:
        return {'相关': False, '原因': '标题和简介均未明确提及完整游戏名', '命中字段': ''}
    # The exact phrase can also describe real municipal/property projects.
    if REAL_WORLD.search(title) and not GAME.search(title + ' ' + description):
        return {'相关': False, '原因': '明确的现实城市规划或房地产语境，未见游戏语境', '命中字段': '、'.join(fields)}
    return {'相关': True, '原因': '明确提及完整游戏名', '命中字段': '、'.join(fields)}


CITY_MODE = 'City Masterplan 专属过滤'
CUSTOM_MODE = '自定义游戏名称过滤'
OFF_MODE = '关闭相关性过滤'
MODES = (CITY_MODE, CUSTOM_MODE, OFF_MODE)


def filter_config(mode=CITY_MODE, aliases=()):
    """Validate before API access; search queries never supply these aliases."""
    if mode not in MODES:
        raise ValueError('未知相关性过滤模式。')
    names = list(dict.fromkeys(normalize(x) for x in aliases if normalize(x))) if mode == CUSTOM_MODE else []
    if mode == CUSTOM_MODE and not names:
        raise ValueError('自定义过滤需要至少一个有效游戏名称或别名。')
    return {'相关性模式': mode, '过滤名称': names}


def filter_description(mode=CITY_MODE, aliases=()):
    config = filter_config(mode, aliases)
    if mode == CITY_MODE:
        return '仅保留标题或简介明确提及City Masterplan或城市蓝图的视频，兼容大小写、空格、标点及繁体；泛城建词不作相关依据。'
    if mode == CUSTOM_MODE:
        return '标题或简介标准化后包含任一自定义名称即可保留：' + '、'.join(config['过滤名称']) + '。不额外应用City Masterplan专属语境规则。'
    return '已关闭游戏名称相关性过滤；仍执行日期、公开状态、视频去重及官方频道ID排除。'


def relevance(snippet, mode=CITY_MODE, aliases=()):
    config = filter_config(mode, aliases)
    if mode == CITY_MODE:
        return _city_masterplan_relevance(snippet)
    if mode == OFF_MODE:
        return {'相关': True, '原因': '已关闭游戏名称相关性过滤（未判断游戏相关性）', '命中字段': ''}
    fields = [label for label, value in [('标题', snippet.get('title')), ('简介', snippet.get('description'))]
              if any(name in normalize(value) for name in config['过滤名称'])]
    return {'相关': bool(fields), '原因': '命中自定义游戏名称或别名' if fields else '标题和简介均未匹配自定义游戏名称或别名',
            '命中字段': '、'.join(fields)}
