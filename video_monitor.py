"""Date-scoped video discovery, deliberately independent of KOL scoring."""
from datetime import datetime, time, timedelta, timezone
from io import BytesIO

import pandas as pd
from analytics import APIError, date, number
from video_relevance import relevance, filter_config, CITY_MODE

COLUMNS = ['视频ID', '标题', '视频链接', '频道ID', '频道名称', '频道链接', '发布时间 UTC',
           '播放量', '点赞数', '评论数', '匹配关键词']


def utc_bounds(start_day, end_day):
    if start_day > end_day:
        raise ValueError('开始日期不能晚于结束日期。')
    if end_day == end_day.max:
        raise ValueError('结束日期超出支持范围。')
    # User dates include both calendar days. Internal range is [start, next midnight).
    return (datetime.combine(start_day, time.min, tzinfo=timezone.utc),
            datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=timezone.utc))


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def search_videos(client, start_day, end_day, keywords, per_keyword=50, excluded_ids=(), relevance_mode=CITY_MODE, aliases=()):
    config = filter_config(relevance_mode, aliases)
    aliases = config['过滤名称']
    start, end = utc_bounds(start_day, end_day)
    if not 1 <= per_keyword <= 500:
        raise ValueError('每关键词结果上限必须为1至500。')
    queries, seen_queries = [], set()
    for keyword in keywords:
        keyword = keyword.strip()
        normalized = ' '.join(keyword.casefold().split())
        if normalized and normalized not in seen_queries:
            seen_queries.add(normalized)
            queries.append(keyword)
    if not queries:
        raise ValueError('至少输入一个搜索关键词。')
    if len(queries) > 20:
        raise ValueError('单次最多20个关键词，请分批搜索。')
    excluded = {x.strip() for x in excluded_ids if x.strip()}
    matches, details, attempted, warnings = {}, {}, set(), []
    initial = dict(client.calls)
    now = datetime.now(timezone.utc)
    fatal = False
    diagnostics = {'搜索返回条数': 0, '重复视频条数': 0, '官方ID排除': 0,
                   '时间或可见性排除': 0, '详情不可用': 0, '相关性过滤': 0, '相关性过滤明细': [], **config}
    for keyword in queries:
        if fatal:
            break
        token, remaining, visited = None, per_keyword, set()
        while remaining > 0:
            if token in visited:
                warnings.append('API重复分页标记，已停止该关键词：' + keyword)
                break
            visited.add(token)
            size = min(50, remaining)
            try:
                response = client.get('search', part='snippet', type='video', q=keyword,
                    publishedAfter=stamp(start), publishedBefore=stamp(end), order='date', maxResults=size,
                    **({'pageToken': token} if token else {}))
            except APIError as exc:
                warnings.append(str(exc) + '；已保留此前成功获取的视频。')
                fatal = exc.fatal
                break
            items = response.get('items', [])
            diagnostics['搜索返回条数'] += len(items)
            for item in items:
                vid = item.get('id', {}).get('videoId')
                if not vid:
                    continue
                if vid in matches:
                    diagnostics['重复视频条数'] += 1
                matches.setdefault(vid, set()).add(keyword)
            ids = list(dict.fromkeys(item.get('id', {}).get('videoId') for item in items
                                    if item.get('id', {}).get('videoId') not in attempted))
            ids = [vid for vid in ids if vid]
            for offset in range(0, len(ids), 50):
                batch = ids[offset:offset+50]
                try:
                    videos = client.get('videos', part='snippet,statistics,status', id=','.join(batch))
                except APIError as exc:
                    warnings.append(str(exc) + '；该批详情未获取，之前结果仍保留。')
                    fatal = exc.fatal
                    if fatal:
                        break
                    continue
                attempted.update(batch)
                returned = videos.get('items', [])
                diagnostics['详情不可用'] += len(set(batch) - {v['id'] for v in returned})
                for video in returned:
                    snippet = video['snippet']
                    if snippet['channelId'] in excluded:
                        diagnostics['官方ID排除'] += 1
                        continue
                    published = date(snippet['publishedAt'])
                    if (not start <= published < end or published > now or
                        video.get('status', {}).get('privacyStatus') != 'public'):
                        diagnostics['时间或可见性排除'] += 1
                        continue
                    judgment = relevance(snippet, relevance_mode, aliases)
                    if not judgment['相关']:
                        diagnostics['相关性过滤'] += 1
                        diagnostics['相关性过滤明细'].append({'视频ID': video['id'],
                            '标题': snippet.get('title'), '频道名称': snippet.get('channelTitle'),
                            '原因': judgment['原因'], '命中字段': judgment['命中字段']})
                        continue
                    stats = video.get('statistics', {})
                    details[video['id']] = {'视频ID': video['id'], '标题': snippet['title'],
                        '视频链接': 'https://www.youtube.com/watch?v=' + video['id'],
                        '频道ID': snippet['channelId'], '频道名称': snippet.get('channelTitle', ''),
                        '频道链接': 'https://www.youtube.com/channel/' + snippet['channelId'],
                        '发布时间 UTC': stamp(published), '播放量': number(stats, 'viewCount'),
                        '点赞数': number(stats, 'likeCount'), '评论数': number(stats, 'commentCount')}
            if fatal:
                break
            remaining -= len(items)
            token = response.get('nextPageToken')
            if not token or not items:
                break
            if remaining <= 0:
                warnings.append('关键词结果达到设置上限，仍可能有未读取视频：' + keyword)
    for vid, row in details.items():
        row['匹配关键词'] = ' | '.join(sorted(matches[vid]))
    frame = pd.DataFrame(details.values(), columns=COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(['发布时间 UTC', '视频ID'], ascending=[False, True]).reset_index(drop=True)
    calls = {k: v-initial.get(k, 0) for k, v in client.calls.items() if v > initial.get(k, 0)}
    return frame, warnings, calls, diagnostics


def quota_estimate(calls):
    search = calls.get('search', 0)
    other = sum(v for k, v in calls.items() if k != 'search')
    return {'搜索请求数（含重试）': search, '其他读取请求数': other,
            '旧配额口径保守预算单位': search*100+other}


def export_videos(frame, order='最新在前'):
    from video_presentation import presentation_frame
    ordered = presentation_frame(frame, order, include_id=True)
    ordered['发布时间（UTC）'] = pd.to_datetime(ordered['发布时间（UTC）'], utc=True).dt.tz_localize(None)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter', datetime_format='yyyy-mm-dd hh:mm', engine_kwargs={'options': {
            'strings_to_formulas': False, 'strings_to_urls': False}}) as writer:
        ordered.to_excel(writer, sheet_name='Latest Videos', index=False, na_rep='N/A')
        sheet = writer.sheets['Latest Videos']
        sheet.freeze_panes(1, 2)
        sheet.autofilter(0, 0, len(ordered), len(ordered.columns)-1)
        sheet.set_column(0, len(ordered.columns)-1, 24)
        sheet.set_column(1, 1, 16, writer.book.add_format({'num_format':'#,##0'}))
        sheet.set_column(3, 3, 55)
        link_format = writer.book.add_format({'font_color':'blue', 'underline':1})
        for label, url_column in [('频道名称','频道链接'), ('视频标题','视频链接'), ('视频链接','视频链接'), ('频道链接','频道链接')]:
            col = ordered.columns.get_loc(label)
            for row_index, (_, row) in enumerate(ordered.iterrows(), 1):
                url = row[url_column]
                if isinstance(url, str) and url.startswith('https://www.youtube.com/'):
                    sheet.write_url(row_index, col, url, link_format, str(row[label]))
    return output.getvalue()

