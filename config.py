"""Cloud Secrets first, then environment/local .env; never log credentials."""
import os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError


def get_api_key():
    try:
        value = st.secrets.get('YOUTUBE_API_KEY', '')
    except (StreamlitSecretNotFoundError, FileNotFoundError):
        value = ''
    if isinstance(value, str) and value.strip() and value.strip() != 'replace_with_your_api_key':
        return value.strip()
    load_dotenv(Path(__file__).parent / '.env', override=False)
    value = os.getenv('YOUTUBE_API_KEY', '').strip()
    return '' if value == 'replace_with_your_api_key' else value
