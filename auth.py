"""Small shared-password gate. No credentials are logged or persisted."""
import hmac
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


def require_password():
    try:
        expected = st.secrets.get('APP_PASSWORD', '')
    except (StreamlitSecretNotFoundError, FileNotFoundError):
        expected = ''
    if not isinstance(expected, str) or not expected.strip():
        st.session_state.pop('authenticated', None)
        st.session_state.pop('_access_password', None)
        st.error('访问密码尚未配置，请应用维护者在 Streamlit Secrets 中设置 APP_PASSWORD。')
        st.stop()
    if st.session_state.get('authenticated') is True:
        return

    def verify():
        entered = st.session_state.pop('_access_password', '')
        valid = hmac.compare_digest(entered.encode('utf-8'), expected.encode('utf-8'))
        st.session_state['authenticated'] = valid
        st.session_state['_password_error'] = not valid

    st.title('访问验证')
    st.caption('请输入共享访问密码以进入 KOL Analytics。')
    with st.form('access_gate'):
        st.text_input('访问密码', type='password', key='_access_password')
        st.form_submit_button('进入应用', on_click=verify)
    if st.session_state.get('_password_error'):
        st.error('密码不正确，请检查后再试。')
    st.stop()
