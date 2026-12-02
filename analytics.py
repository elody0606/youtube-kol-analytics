"""YouTube public metadata collection and transparent ranking."""
import math
import re
import time
from datetime import datetime, timezone, timedelta
from io import BytesIO

import pandas as pd
import requests

DEFAULT_KEYWORDS = ['Cities Skylines', 'Cities Skylines 2', 'Cities Skylines gameplay',
                    'City building games', 'City planner plays', 'Transport Fever 2']
PATTERN = re.compile(r'cities\s*:?\s*skylines|都市[：:]?天际线|都市[：:]?天際線', re.I)


class APIError(Exception):
    def __init__(self, message, fatal=False):
        super().__init__(message)
        self.fatal = fatal


class YouTubeClient:
    def __init__(self, key):
        self.key = key
        self.session = requests.Session()
        self.calls = {}

    def get(self, endpoint, **params):
        for attempt in range(3):
            self.calls[endpoint] = self.calls.get(endpoint, 0) + 1
            try:
                response = self.session.get('https://www.googleapis.com/youtube/v3/' + endpoint,
                                            params=dict(params, key=self.key), timeout=(10, 45))
            except requests.RequestException:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise APIError('网络连接失败，请检查网络后重试。') from None
            if response.status_code == 200:
                return response.json()
            try:
                error = response.json().get('error', {})
                reason = error.get('errors', [{}])[0].get('reason', '')
            except (ValueError, IndexError):
                reason = ''
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
            fatal = response.status_code in (400, 401, 403, 429)
            message = ('配额或速率限制已触发，请在 Google Cloud 配额页检查。'
                       if reason in ('quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded')
                       or response.status_code == 429 else
                       'API 请求失败（HTTP %s，%s）。请检查 API Key、API 启用状态和密钥限制。'
                       % (response.status_code, reason or '未知原因'))
            raise APIError(message, fatal=fatal)


def number(stats, key):
    value = stats.get(key)
    return int(value) if value is not None else None


def date(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def collect(client, keywords, search_count, max_channels, progress=lambda *args: None):
    ids, warnings = {}, []
    channels, details = [], []
    now = datetime.now(timezone.utc)
    try:
        for keyword in keywords:
            token, remaining = None, search_count
            while remaining:
                result = client.get('search', part='snippet', q=keyword, type='video',
                                    maxResults=min(50, remaining), **({'pageToken': token} if token else {}))
                for item in result.get('items', []):
                    cid = item['snippet']['channelId']
                    if cid in ids or len(ids) < max_channels:
                        ids.setdefault(cid, set()).add(keyword)
                remaining -= min(50, remaining)
                token = result.get('nextPageToken')
                if not token or len(ids) >= max_channels:
                    break
            progress(0, '正在搜索：' + keyword)
            if len(ids) >= max_channels:
                warnings.append('已达到频道上限，后续关键词未搜索；结果受搜索顺序影响。')
                break
        id_list = list(ids)
        for offset in range(0, len(id_list), 50):
            result = client.get('channels', part='snippet,statistics,contentDetails',
                                id=','.join(id_list[offset:offset + 50]))
            channels.extend(result.get('items', []))
        summaries = []
        for index, channel in enumerate(channels):
            cid, snippet, stats = channel['id'], channel['snippet'], channel.get('statistics', {})
            rows, seen, complete, failure = [], set(), False, None
            token = None
            playlist = channel.get('contentDetails', {}).get('relatedPlaylists', {}).get('uploads')
            try:
                if not playlist:
                    raise APIError('未提供上传播放列表')
                # Scan up to 500 uploads to count 30-day activity, retaining only 20 in export.
                for page in range(10):
                    result = client.get('playlistItems', part='contentDetails', playlistId=playlist,
                                        maxResults=50, **({'pageToken': token} if token else {}))
                    video_ids = [x['contentDetails']['videoId'] for x in result.get('items', [])]
                    if video_ids:
                        videos = client.get('videos', part='snippet,statistics,status', id=','.join(video_ids))
                        for video in videos.get('items', []):
                            if video['id'] in seen or video.get('status', {}).get('privacyStatus') != 'public':
                                continue
                            seen.add(video['id'])
                            s, v = video['snippet'], video.get('statistics', {})
                            published = s['publishedAt']
                            if date(published) > now:  # upcoming premieres are not published videos
                                continue
                            rows.append({'频道 ID': cid, '频道名称': snippet['title'], '视频 ID': video['id'],
                                         '视频 URL': 'https://www.youtube.com/watch?v=' + video['id'],
                                         '标题': s['title'], '发布时间 UTC': published,
                                         '播放量': number(v, 'viewCount'), '点赞数': number(v, 'likeCount'),
                                         '评论数': number(v, 'commentCount'),
                                         'Cities 相关': bool(PATTERN.search(s['title'] + ' ' + s.get('description', '')))})
                    token = result.get('nextPageToken')
                    old = any(date(r['发布时间 UTC']) < now - timedelta(days=30) for r in rows)
                    if not token or (len(rows) >= 20 and old):
                        complete = True
                        break
            except APIError as exc:
                failure = str(exc)
                if exc.fatal:
                    raise
                warnings.append(snippet['title'] + '：' + failure)
            rows.sort(key=lambda r: r['发布时间 UTC'], reverse=True)
            recent = rows[:20]
            details.extend(recent)
            summary = analyze(channel, recent, rows, now, complete and failure is None)
            summary['匹配搜索词'] = ', '.join(sorted(ids[cid]))
            summary['采集状态'] = failure or ('完成' if complete else '扫描达到500条上限')
            summaries.append(summary)
            progress((index + 1) / max(1, len(channels)), '已分析：' + snippet['title'])
    except APIError as exc:
        warnings.append(str(exc) + ' 已保留此前完成的频道。')
    # summaries may not have been initialized if discovery failed.
    return locals().get('summaries', []), details, warnings


def analyze(channel, recent, scanned, now, complete):
    stats, snippet = channel.get('statistics', {}), channel['snippet']
    subscribers = None if stats.get('hiddenSubscriberCount') else number(stats, 'subscriberCount')
    def avg(key):
        values = [r[key] for r in recent if r[key] is not None]
        return sum(values) / len(values) if values else None
    views = avg('播放量')
    paired = [r for r in recent if all(r[k] is not None for k in ('播放量', '点赞数', '评论数'))]
    denominator = sum(r['播放量'] for r in paired)
    engagement = sum(r['点赞数'] + r['评论数'] for r in paired) / denominator if denominator else None
    count = sum(now - timedelta(days=30) <= date(r['发布时间 UTC']) <= now for r in scanned)
    relevance = sum(r['Cities 相关'] for r in recent) / len(recent) if recent else None
    fan_score = 20 * min(1, math.log10(1 + (subscribers or 0)) / 6)
    view_score = 35 * min(1, math.log10(1 + (views or 0)) / 5)
    related_score = 35 * (relevance or 0)
    frequency_score = 10 * min(1, count / 8)
    return {'频道名称': snippet['title'], '频道 ID': channel['id'],
            '频道 URL': 'https://www.youtube.com/channel/' + channel['id'],
            '订阅人数': subscribers, '频道总视频数量': number(stats, 'videoCount'),
            '频道总播放量': number(stats, 'viewCount'), '频道简介': snippet.get('description', ''),
            '频道创建时间 UTC': snippet.get('publishedAt'), '采集时间 UTC': now.isoformat(),
            '近期样本数': len(recent), '平均播放量': views, '平均点赞数': avg('点赞数'),
            '平均评论数': avg('评论数'), '基于播放量的互动率': engagement,
            '互动率有效样本数': len(paired), '最近30天发布数量': count,
            '30天数量是否完整': complete, 'Cities 内容占比': relevance,
            '播放订阅比': views / subscribers if views is not None and subscribers else None,
            '粉丝得分 /20': round(fan_score, 2), '播放得分 /35': round(view_score, 2),
            '相关性得分 /35': round(related_score, 2), '更新得分 /10': round(frequency_score, 2),
            '推荐评分 /100': round(fan_score + view_score + related_score + frequency_score, 2)}


def frames(summaries, details):
    summary = pd.DataFrame(summaries)
    if not summary.empty:
        summary = summary.sort_values('推荐评分 /100', ascending=False).reset_index(drop=True)
    return summary, pd.DataFrame(details)


def excel_bytes(summary, videos):
    output = BytesIO()
    # API strings must remain literal text, never Excel formulas or automatic links.
    with pd.ExcelWriter(output, engine='xlsxwriter', engine_kwargs={
            'options': {'strings_to_formulas': False, 'strings_to_urls': False}}) as writer:
        for name, frame in [('KOL Summary', summary), ('Video Details', videos)]:
            frame.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes(1, 2)
            sheet.set_default_row(22)
            for index, column in enumerate(frame.columns):
                fmt = writer.book.add_format({'num_format': '0.00%'}) if column in (
                    '基于播放量的互动率', 'Cities 内容占比') else None
                sheet.set_column(index, index, 24 if column not in ('标题', '频道简介') else 50, fmt)
            if len(frame.columns):
                sheet.autofilter(0, 0, len(frame), len(frame.columns) - 1)
    return output.getvalue()


def demo():
    now = datetime.now(timezone.utc)
    summaries, details = [], []
    for i in range(3):
        channel = {'id': 'DEMO_' + str(i), 'snippet': {'title': '演示频道 ' + str(i + 1),
                   'description': '虚构数据，仅供测试', 'publishedAt': '2020-01-01T00:00:00Z'},
                   'statistics': {'subscriberCount': str(10000 * (i + 1)), 'videoCount': '100', 'viewCount': '1000000'}}
        rows = [{'频道 ID': channel['id'], '频道名称': channel['snippet']['title'],
                 '视频 ID': 'demo_%s_%s' % (i, j), '标题': 'Cities Skylines 演示视频',
                 '发布时间 UTC': (now - timedelta(days=j * 3)).isoformat(),
                 '播放量': (i + 1) * 1000 + j * 50, '点赞数': 100, '评论数': 10,
                 'Cities 相关': j % (i + 2) == 0} for j in range(20)]
        summaries.append(analyze(channel, rows, rows, now, True))
        details.extend(rows)
    return frames(summaries, details)
