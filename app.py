from datetime import datetime

import streamlit as st
from config import get_api_key
from auth import require_password

from analytics import DEFAULT_KEYWORDS, YouTubeClient, collect, demo, excel_bytes, frames

st.set_page_config(page_title='Cities: Skylines KOL Analytics', page_icon='🏙️', layout='wide')
require_password()
mode = st.sidebar.radio('功能模式', ['KOL Analytics', '新视频监测'])
if mode == '新视频监测':
    from video_monitor_ui import render
    render()
    st.stop()
st.title('🏙️ Cities: Skylines YouTube KOL Analytics')
st.caption('官方 YouTube Data API v3 · 公开数据 · 可解释评分')
with st.sidebar:
    st.header('采集设置')
    keywords_text = st.text_area('搜索关键词（每行一个）', '\n'.join(DEFAULT_KEYWORDS), height=190)
    count = st.slider('每个关键词的搜索视频数量', 1, 100, 20)
    limit = st.slider('最多分析频道数', 1, 200, 30)
    use_demo = st.checkbox('演示模式（虚构数据，不消耗 API 配额）')
    keywords = list(dict.fromkeys(k.strip() for k in keywords_text.splitlines() if k.strip()))
    st.caption('计划最多 %s 次 search.list 调用，另需频道和视频读取请求。实际配额以 Cloud 控制台为准。' %
               (len(keywords) * ((count + 49) // 50)))
    start = st.button('开始采集', type='primary')
if start:
    api_key = get_api_key() if not use_demo else ''
    if not keywords and not use_demo:
        st.error('请至少输入一个关键词。')
    elif not use_demo and not api_key:
        st.error('未配置 API Key。云端请在应用设置的 Secrets 中配置 YOUTUBE_API_KEY；本地请按 README 配置 .env。')
    else:
        if use_demo:
            summary, videos = demo()
            warnings, calls = [], {}
        else:
            client = YouTubeClient(api_key)
            bar = st.progress(0, text='准备采集')
            summary_rows, video_rows, warnings = collect(client, keywords, count, limit,
                lambda value, text: bar.progress(value, text=text))
            summary, videos = frames(summary_rows, video_rows)
            calls = client.calls
            bar.empty()
        st.session_state['result'] = (summary, videos, warnings, calls, use_demo)
if 'result' in st.session_state:
    summary, videos, warnings, calls, is_demo = st.session_state['result']
    if is_demo:
        st.warning('以下均为虚构演示数据，不可用于商业决策。')
    for warning in warnings:
        st.warning(warning)
    st.caption('本次请求次数（包含重试）：' + str(calls))
    if summary.empty:
        st.info('没有可展示的频道，请检查关键词或上述错误。')
    else:
        st.subheader('KOL 排名')
        st.dataframe(summary, width='stretch', hide_index=True)
        with st.expander('视频明细'):
            st.dataframe(videos, width='stretch', hide_index=True)
        st.download_button('下载 Excel 数据', excel_bytes(summary, videos),
                           file_name=('DEMO_' if is_demo else '') + 'KOL_' + datetime.now().strftime('%Y%m%d_%H%M') + '.xlsx',
                           mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
with st.expander('评分与数据口径（建议阅读）'):
    st.markdown('''总分 100：粉丝规模 20、近期播放 35、Cities 内容相关性 35、更新频率 10。

- 粉丝得分 = 20 × min(1, log10(1+订阅数)/6)。隐藏订阅数为空，该项保守计 0。
- 播放得分 = 35 × min(1, log10(1+平均播放量)/5)。
- 相关性得分 = 35 × 最近最多20条视频中标题或简介匹配 Cities: Skylines / 都市天际线的比例。
- 更新得分 = 10 × min(1, 最近30天发布数/8)。
- 平均值分别忽略缺失值；互动率仅用播放、点赞、评论均可用的视频计算：总互动 ÷ 总播放。
- 播放订阅比 = 平均播放量 ÷ 订阅数，订阅数缺失或为0时留空。
- 30天发布量扫描最多500条上传；未完整扫描时是下限。评分同样保守使用下限。
- 相关性是关键词启发式，不代表人工审核；其他城市建设游戏可能相关性得分低。
- 包含 Shorts 与已发布直播回放，不含未来首映；API 可能存在延迟，近期样本少于20时按实际数量计算。
- 不推断观众地区或把频道所在地当成可靠受众数据。评分是筛选参考，不代表合作效果保证。''')




