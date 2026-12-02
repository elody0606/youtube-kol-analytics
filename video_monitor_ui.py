"""Video-only UI; caller must pass the shared-password gate first."""
import math
from datetime import datetime, timezone, timedelta
import streamlit as st
from analytics import YouTubeClient
from config import get_api_key
from video_monitor import search_videos, export_videos, quota_estimate


def render():
    st.title('新视频监测')
    st.caption('按视频发现 Reaction、介绍、讨论及转载；不参与KOL评分，不设频道数量或播放量门槛。')
    today = datetime.now(timezone.utc).date()
    with st.form('video_search'):
        start = st.date_input('开始日期（UTC，包含当天）', today-timedelta(days=7))
        end = st.date_input('结束日期（UTC，包含当天）', today)
        text = st.text_area('搜索关键词（每行一个）', 'City Masterplan\n城市蓝图')
        excluded = st.text_area('排除官方 Channel ID（每行一个，可留空）', '')
        count = st.number_input('每个关键词最多搜索视频数', 1, 500, 50)
        st.caption('每页最多50条；每词最多ceil(上限/50)页。单次最多20词。重复视频合并但保留所有匹配关键词。')
        submit = st.form_submit_button('搜索新视频', type='primary')
    if submit:
        queries = [x.strip() for x in text.splitlines() if x.strip()]
        if start > end:
            st.error('开始日期不能晚于结束日期。')
        elif not queries or len(queries) > 20:
            st.error('请输入1至20个关键词。')
        else:
            key = get_api_key()
            if not key:
                st.error('请在Secrets或本地.env配置YOUTUBE_API_KEY。')
            else:
                st.info('本次最多计划搜索 %s 页（不含重试）；每页需要搜索请求，详情批量读取另计。' % (len(queries)*math.ceil(count/50)))
                with st.spinner('搜索中…'):
                    frame, warnings, calls, diagnostics = search_videos(YouTubeClient(key), start, end, queries, int(count), excluded.splitlines())
                st.session_state['video_monitor_result'] = (frame, warnings, calls, diagnostics, start, end)
    with st.expander('已知视频 URL / ID 搜索诊断'):
        st.caption('独立诊断会调用详情API及限定页数的搜索API，消耗配额；不会向正常搜索结果或Excel补入已知视频。')
        with st.form('known_video_diagnostic_form'):
            known = st.text_input('已知视频URL或ID')
            diag_start = st.date_input('诊断开始日期（UTC）', start)
            diag_end = st.date_input('诊断结束日期（UTC，含当天）', end)
            diag_keywords = st.text_area('诊断关键词（每行一个）', text)
            diag_excluded = st.text_area('诊断排除频道ID（每行一个）', excluded)
            diag_count = st.number_input('诊断每关键词搜索上限', 1, 500, int(count))
            run_diagnostic = st.form_submit_button('执行已知视频诊断（消耗API配额）')
        if run_diagnostic:
            from video_diagnostics import diagnose_video, parse_video_id
            try:
                parse_video_id(known)
                if diag_start > diag_end:
                    raise ValueError('开始日期不能晚于结束日期。')
                key = get_api_key()
                if not key:
                    st.error('请配置YOUTUBE_API_KEY。')
                else:
                    with st.spinner('独立诊断中…'):
                        st.session_state['known_video_diagnostic'] = diagnose_video(YouTubeClient(key), known,
                            diag_start, diag_end, diag_keywords.splitlines(), int(diag_count), diag_excluded.splitlines())
            except ValueError as exc:
                st.error(str(exc))
        if 'known_video_diagnostic' in st.session_state:
            report = st.session_state['known_video_diagnostic']
            st.caption('上次执行的诊断目标：' + report['videoId'])
            if report['metadata']:
                st.write(report['metadata'])
            for finding in report['findings']:
                st.info(finding)
            for warning in report['warnings']:
                st.warning(warning)
            st.dataframe(report['queries'], hide_index=True, width='stretch')
            st.write('诊断请求估算：', quota_estimate(report['calls']))
    st.caption('API搜索可能包含无关内容；为避免漏掉Reaction/转载，本模式不额外要求标题出现game或完整游戏名。请人工审核。未限制国家/语言，不代表全网完整结果。')
    if 'video_monitor_result' in st.session_state:
        frame, warnings, calls, diagnostics, a, b = st.session_state['video_monitor_result']
        st.caption('显示的是上次已执行搜索：UTC %s 至 %s（含首尾日期）；修改条件后需再次点击搜索。' % (a, b))
        for warning in warnings:
            st.warning(warning)
        st.write('实际请求及估算：', quota_estimate(calls))
        st.write('搜索诊断：', diagnostics)
        if frame.empty:
            st.info('本次没有可展示的视频。')
        else:
            order = st.selectbox('发布时间排序', ['最新在前', '最早在前'])
            display = frame.sort_values(['发布时间 UTC', '视频ID'], ascending=[order == '最早在前', True])
            st.dataframe(display, hide_index=True, width='stretch', column_config={
                '视频链接': st.column_config.LinkColumn(), '频道链接': st.column_config.LinkColumn()})
            st.download_button('导出视频 Excel（最新在前）', export_videos(frame), 'Latest_Videos.xlsx',
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    st.caption('配额实际以Google Cloud控制台为准。旧口径预算按搜索100单位/次、读取1单位/次；新Search Queries独立桶可按实际搜索请求数参考。每次点击重新调用API，普通排序和下载不会重复搜索。')
