"""Presentation only: never changes discovery records or performs API requests."""
from html import escape
import pandas as pd

FIRST_COLUMNS = ['发布时间（UTC）', '播放量', '频道名称', '视频标题', '视频链接']


def ordered_videos(frame, order='最新在前'):
    if order == '播放量最高在前':
        return frame.sort_values(['播放量', '发布时间 UTC', '视频ID'], ascending=[False, False, True], na_position='last')
    return frame.sort_values(['发布时间 UTC', '视频ID'], ascending=[order == '最早在前', True])


def presentation_frame(frame, order='最新在前', include_id=False):
    result = ordered_videos(frame, order).copy().rename(columns={'发布时间 UTC':'发布时间（UTC）', '标题':'视频标题'})
    tail = [c for c in result.columns if c not in FIRST_COLUMNS and c != '视频ID']
    if include_id:
        tail.append('视频ID')
    return result[FIRST_COLUMNS + tail]


def video_table_html(frame, order='最新在前'):
    display = presentation_frame(frame, order)
    def text(value):
        return 'N/A' if pd.isna(value) else str(value)
    def link(value, url):
        label = escape(text(value))
        if isinstance(url, str) and url.startswith('https://www.youtube.com/'):
            return '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (escape(url, quote=True), label)
        return label
    rows = []
    for _, row in display.iterrows():
        cells = []
        for column in display.columns:
            value = row[column]
            if column == '频道名称':
                cell = link(value, row.get('频道链接'))
            elif column == '视频标题':
                cell = link(value, row.get('视频链接'))
            elif column in ('视频链接', '频道链接'):
                cell = link(value, value)
            elif column == '发布时间（UTC）':
                cell = pd.to_datetime(value, utc=True).strftime('%Y-%m-%d %H:%M') if pd.notna(value) else 'N/A'
            elif column == '播放量':
                cell = format(int(value), ',') if pd.notna(value) else 'N/A'
            else:
                cell = escape(text(value))
            cells.append('<td style="padding:8px;border-bottom:1px solid #8884">'+cell+'</td>')
        rows.append('<tr>'+''.join(cells)+'</tr>')
    headers = ''.join('<th scope="col" style="padding:8px;text-align:left;white-space:nowrap">'+escape(c)+'</th>' for c in display.columns)
    return '<div style="overflow:auto;max-height:600px"><table aria-label="新视频监测结果" style="width:100%;border-collapse:collapse"><thead><tr>'+headers+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
