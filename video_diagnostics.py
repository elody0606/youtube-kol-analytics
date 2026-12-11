"""Independent known-video diagnostic; never inserts a video into discovery results."""
import re
from urllib.parse import urlparse, parse_qs
from analytics import APIError, date
from video_monitor import utc_bounds, stamp
from video_relevance import relevance, normalize, filter_config, filter_description, CITY_MODE


def parse_video_id(value):
    value = value.strip()
    if re.fullmatch(r'[A-Za-z0-9_-]{11}', value):
        return value
    url = urlparse(value if '://' in value else 'https://' + value)
    host = (url.hostname or '').lower()
    parts = url.path.strip('/').split('/')
    vid = None
    if host in ('youtu.be', 'www.youtu.be'):
        vid = parts[0]
    elif host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtube-nocookie.com', 'www.youtube-nocookie.com'):
        if url.path == '/watch':
            vid = parse_qs(url.query).get('v', [''])[0]
        elif len(parts) == 2 and parts[0] in ('shorts', 'embed', 'live'):
            vid = parts[1]
    if not vid or not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
        raise ValueError('请输入有效的YouTube视频URL或11位视频ID。')
    return vid


def diagnose_video(client, value, start_day, end_day, keywords, per_keyword=50, excluded_ids=(), relevance_mode=CITY_MODE, aliases=()):
    config = filter_config(relevance_mode, aliases)
    aliases = config['过滤名称']
    vid = parse_video_id(value)
    start, end = utc_bounds(start_day, end_day)
    if not 1 <= per_keyword <= 500:
        raise ValueError('每词搜索上限必须为1至500。')
    queries, seen = [], set()
    for k in keywords:
        k = k.strip()
        key = ' '.join(k.casefold().split())
        if key and key not in seen:
            seen.add(key)
            queries.append(k)
    if not queries or len(queries) > 20:
        raise ValueError('请输入1至20个搜索关键词。')
    initial = dict(client.calls)
    report = {'videoId': vid, 'metadata': None, 'queries': [], 'findings': [], 'warnings': [], **config}
    def finish():
        report['calls'] = {k:v-initial.get(k,0) for k,v in client.calls.items() if v>initial.get(k,0)}
        return report
    try:
        response = client.get('videos', part='snippet,status', id=vid)
    except APIError as exc:
        report['warnings'].append(str(exc))
        report['findings'].append('按ID详情请求失败；无法判断真实标题、日期或公开状态。')
        return finish()
    videos = [v for v in response.get('items', []) if v.get('id') == vid]
    if not videos:
        report['findings'].append('详情API未返回该ID：可能不存在、已删除或当前不可访问，不能确定具体原因。')
        return finish()
    video = videos[0]
    s, status = video.get('snippet', {}), video.get('status', {})
    judgment = relevance(s, relevance_mode, aliases)
    report['relevance'] = judgment
    report['findings'].append(('相关性通过：' if judgment['相关'] else '相关性过滤：') + judgment['原因'])
    published = date(s['publishedAt']) if s.get('publishedAt') else None
    public = status.get('privacyStatus')
    in_window = start <= published < end if published else None
    excluded = s.get('channelId') in {x.strip() for x in excluded_ids if x.strip()}
    report['metadata'] = {'标题':s.get('title'), '频道':s.get('channelTitle'), '频道ID':s.get('channelId'),
        '发布时间 UTC':stamp(published) if published else None, '公开状态':public,
        '日期范围内':in_window, '命中官方排除ID':excluded}
    if in_window is False:
        report['findings'].append('日期过滤：视频不在所选UTC日期范围内。')
    if public != 'public':
        report['findings'].append('公开状态不为public或不可用；正常搜索不保证返回，监测详情过滤不会保留。')
    if excluded:
        report['findings'].append('官方频道排除：channelId命中当前明确配置的排除列表。')
    text = (s.get('title','')+' '+s.get('description','')).casefold()
    fatal = False
    for keyword in queries:
        if fatal:
            break
        row = {'关键词':keyword, '目标是否返回':False, '读取页数':0, '返回条数':0,
               '分页截断':False, '请求失败':False,
               '标题简介字面包含关键词':normalize(keyword) in normalize(text)}
        token, remaining, tokens = None, per_keyword, set()
        while remaining > 0:
            if token in tokens:
                row['请求失败'] = True
                report['warnings'].append('API重复分页标记；无法完成该词搜索。')
                break
            tokens.add(token)
            try:
                response = client.get('search', part='snippet', type='video', q=keyword,
                    order='date', maxResults=min(50,remaining), publishedAfter=stamp(start),
                    publishedBefore=stamp(end), **({'pageToken':token} if token else {}))
            except APIError as exc:
                row['请求失败'] = True
                report['warnings'].append(str(exc))
                fatal = exc.fatal
                break
            items = response.get('items',[])
            row['读取页数'] += 1
            row['返回条数'] += len(items)
            row['目标是否返回'] |= any(x.get('id',{}).get('videoId') == vid for x in items)
            remaining -= len(items)
            token = response.get('nextPageToken')
            if not token or not items:
                break
            if remaining <= 0:
                row['分页截断'] = True
        report['queries'].append(row)
    returned = any(q['目标是否返回'] for q in report['queries'])
    if returned:
        report['findings'].append('搜索API已返回目标ID；若日期/公开状态及相关性合格且未被官方ID排除，正常监测应保留。')
    else:
        report['findings'].append('API搜索未返回：仅说明本次实际读取的搜索页未出现目标ID，不表示视频不存在。')
        if any(q['分页截断'] for q in report['queries']):
            report['findings'].append('存在分页截断：目标可能位于尚未读取的页，当前不能确认。')
        if any(q['请求失败'] for q in report['queries']) or len(report['queries']) < len(queries):
            report['findings'].append('部分搜索未完成，不能视为已穷尽关键词结果。')
        if not any(q['标题简介字面包含关键词'] for q in report['queries']):
            report['findings'].append('关键词字面不匹配提示：标题/简介未包含原始完整搜索词；YouTube搜索并非字面匹配，不能据此断定未返回原因。')
    report['findings'].append(filter_description(relevance_mode, aliases) + '不设频道数量限制；按ID详情只展示于诊断，不会插入搜索列表或Excel。')
    return finish()

