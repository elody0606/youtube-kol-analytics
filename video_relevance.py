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


def relevance(snippet):
    title, description = normalize(snippet.get('title')), normalize(snippet.get('description'))
    fields = [label for label, text in [('标题', title), ('简介', description)] if NAME.search(text)]
    if not fields:
        return {'相关': False, '原因': '标题和简介均未明确提及完整游戏名', '命中字段': ''}
    # The exact phrase can also describe real municipal/property projects.
    if REAL_WORLD.search(title) and not GAME.search(title + ' ' + description):
        return {'相关': False, '原因': '明确的现实城市规划或房地产语境，未见游戏语境', '命中字段': '、'.join(fields)}
    return {'相关': True, '原因': '明确提及完整游戏名', '命中字段': '、'.join(fields)}

MODE_CITY = 'City Masterplan 专属过滤'
MODE_CUSTOM = '自定义游戏名称过滤'
MODE_OFF = '关闭相关性过滤'
MODES = (MODE_CITY, MODE_CUSTOM, MODE_OFF)

def custom_names(value):
    """Normalize aliases without treating search queries as filter names."""
    if isinstance(value, str):
        value = value.splitlines()
    names = []
    for item in (value or ()):
        name = normalize(item.strip().strip('"“”'))
        if name and name not in names:
            names.append(name)
    return names

def judge(snippet, mode=MODE_CITY, names=()):
    if mode == MODE_CITY:
        return relevance(snippet)
    if mode == MODE_OFF:
        return {'相关': True, '原因': '已关闭游戏名称相关性过滤', '命中字段': ''}
    if mode != MODE_CUSTOM:
        raise ValueError('未知相关性过滤模式')
    aliases = custom_names(names)
    if not aliases:
        raise ValueError('自定义模式至少需要一个游戏名称或别名。')
    title, description = normalize(snippet.get('title')), normalize(snippet.get('description'))
    fields = []
    for label, content in [('标题', title), ('简介', description)]:
        if any(re.search(r'(?<!\\w)' + re.escape(alias) + r'(?!\\w)', content) for alias in aliases):
            fields.append(label)
    return {'相关': bool(fields), '原因': '命中自定义游戏名称或别名' if fields else '标题和简介均未命中自定义游戏名称或别名', '命中字段': '、'.join(fields)}
