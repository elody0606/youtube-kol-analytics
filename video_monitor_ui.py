"""Video-only UI; caller must pass the shared-password gate first."""
import math
from datetime import datetime, timezone, timedelta
import streamlit as st
from analytics import YouTubeClient
from config import get_api_key
from video_relevance import DEFAULT_VIDEO_KEYWORDS, MODES, CUSTOM_MODE, filter_config, filter_description
from video_presentation import video_table_html
from video_monitor import search_videos, export_videos, quota_estimate


def render():
    st.title('新视频监测')
    st.caption('按视频发现 Reaction、介绍、讨论及转载；不参与KOL评分，不设频道数量或播放量门槛。')
    relevance_mode = st.selectbox('相关性过滤模式', MODES)
    alias_text = st.text_area('目标游戏名称或别名（每行一个）', '', key='video_relevance_aliases') if relevance_mode == CUSTOM_MODE else ''
    aliases = alias_text.splitlines()
    try:
        filter_config(relevance_mode, aliases)
        valid_filter = True
        st.caption(filter_description(relevance_mode, aliases))
    except ValueError as exc:
        valid_filter = False
        st.warning(str(exc))
    st.caption('搜索关键词决定API检索；相关性名称仅用于返回视频的本地过滤，两者互相独立。')
    today = datetime.now(timezone.utc).date()
    with st.form('video_search'):
        start = st.date_input('开始日期（UTC，包含当天）', today-timedelta(days=7))
        end = st.date_input('结束日期（UTC，包含当天）', today)
        text = st.text_area('搜索关键词（每行一个）', DEFAULT_VIDEO_KEYWORDS)
        excluded = st.text_area('排除官方 Channel ID（每行一个，可留空）', '')
        count = st.number_input('每个关键词最多搜索视频数', 1, 500, 50)
        st.caption('每页最多50条；每词最多ceil(上限/50)页。单次最多20词。重复视频合并但保留所有匹配关键词。')
        submit = st.form_submit_button('搜索新视频', type='primary')
    if submit and valid_filter:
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
                    frame, warnings, calls, diagnostics = search_videos(YouTubeClient(key), start, end, queries, int(count), excluded.splitlines(), relevance_mode, aliases)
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
        if run_diagnostic and valid_filter:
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
                            diag_start, diag_end, diag_keywords.splitlines(), int(diag_count), diag_excluded.splitlines(), relevance_mode, aliases)
            except ValueError as exc:
                st.error(str(exc))
        if 'known_video_diagnostic' in st.session_state:
            report = st.session_state['known_video_diagnostic']
            st.caption('上次执行的诊断目标：' + report['videoId'])
            st.caption('诊断执行时模式：' + report.get('相关性模式', MODES[0]) + '；名称：' + '、'.join(report.get('过滤名称', [])))
            if report.get('relevance'):
                st.write('相关性判断：', report['relevance'])
            if report['metadata']:
                st.write(report['metadata'])
            for finding in report['findings']:
                st.info(finding)
            for warning in report['warnings']:
                st.warning(warning)
            st.dataframe(report['queries'], hide_index=True, width='stretch')
            st.write('诊断请求估算：', quota_estimate(report['calls']))
    if valid_filter:
        st.caption('当前模式：' + relevance_mode + '。' + filter_description(relevance_mode, aliases) + 'API搜索并不保证精确或完整，仍建议人工审核。')
    if 'video_monitor_result' in st.session_state:
        frame, warnings, calls, diagnostics, a, b = st.session_state['video_monitor_result']
        st.caption('显示的是上次已执行搜索：UTC %s 至 %s（含首尾日期）；修改条件后需再次点击搜索。' % (a, b))
        for warning in warnings:
            st.warning(warning)
        st.write('实际请求及估算：', quota_estimate(calls))
        st.write('搜索诊断：', {k:v for k,v in diagnostics.items() if k != '相关性过滤明细'})
        if diagnostics.get('相关性过滤明细'):
            with st.expander('相关性过滤明细（不进入结果或Excel）'):
                st.dataframe(diagnostics['相关性过滤明细'], hide_index=True, width='stretch')
        if frame.empty:
            st.info('本次没有可展示的视频。')
        else:
            order = st.selectbox('结果排序', ['最新在前', '播放量最高在前', '最早在前'])
            # Escaped HTML allows per-row channel/title link labels without exposing IDs.
            st.markdown(video_table_html(frame, order), unsafe_allow_html=True)
            st.download_button('导出视频 Excel（当前排序）', export_videos(frame, order), 'Latest_Videos.xlsx',
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    st.caption('配额实际以Google Cloud控制台为准。旧口径预算按搜索100单位/次、读取1单位/次；新Search Queries独立桶可按实际搜索请求数参考。每次点击重新调用API，普通排序和下载不会重复搜索。')


