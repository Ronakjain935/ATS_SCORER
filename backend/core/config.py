import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Suppress unauthenticated HF Hub advisory warning if no token is provided
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
try:
    from huggingface_hub.utils import logging as hf_logging
    hf_logging.set_verbosity_error()
except Exception:
    pass

#api metadata
APP_TITLE='ATS RESUME ANALYZER API'
APP_VERSION='1.0.0'
APP_DESCRIPTION='analyse resumes against job  description using nlp+ml'
ALLOWED_ORIGINS=[
    "http://localhost:5173", # vite dev server(react)
    "http://localhost:3000", # create React app fallback
    "http://127.0.0.1:5173",
    "http://localhost:8501", # Streamlit local
    "http://127.0.0.1:8501",
    "https://atsscorer-rqq4g8jbt84njfoqwpdgfx.streamlit.app",
]
# file 
MAX_FILE_SIZE_MB=5
MAX_FILE_SIZE_BYTES=MAX_FILE_SIZE_MB * 1024 * 1024

# SUPPORTED MIME TYPES AND THEIR SHORT NAMES
SUPPORTED_MIME_TYPES={
    'application/pdf':'pdf',
    'application/msword':'doc',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document':"docx",
}
SUPPORTED_EXTENSIONS={'.pdf','.doc','.docx'}
SUPPOERTED_EXTENSIONS=SUPPORTED_EXTENSIONS
SPACY_MODEL_PRIMARY="en_core_web_md" # better accuracy
SPACY_MODEL_SECONDARY="en_core_web_sm"
SENTENCE_TRANSFORMER_MODEL=os.getenv("SENTENCE_TRANSFORMER_MODEL","all-MiniLM-l6-v2")
# SCORE COMPONENTS WEIGHTS -THIS IS BUSSINESS LOGIC CREATED AS CONFIG
SCORE_WEIGHTS={
    "formating":20,"keywords":25,"content":25,
    "skill_validation":15,"ats_compatibility":15,
}
JD_KEYWORD_WEIGHT=0.6
JD_SEMANTIC_WEIGHT=0.4

GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
HF_TOKEN = os.getenv('HF_TOKEN', '')

DEFAULT_SUPABASE_URL = "https://rukvjquzujuehnihaivi.supabase.co"
DEFAULT_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_u-f-YLrNpvKML7-_pFF-aw_0aGtFWGG"

SUPABASE_URL = (
    os.getenv('SUPABASE_URL', '')
    or os.getenv('NEXT_PUBLIC_SUPABASE_URL', '')
    or DEFAULT_SUPABASE_URL
)
SUPABASE_KEY = (
    os.getenv('SUPABASE_KEY', '')
    or os.getenv('SUPABASE_ANON_KEY', '')
    or os.getenv('SUPABASE_PUBLISHABLE_KEY', '')
    or os.getenv('NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY', '')
    or os.getenv('NEXT_PUBLIC_SUPABASE_ANON_KEY', '')
    or DEFAULT_SUPABASE_PUBLISHABLE_KEY
)
SUPABASE_JWT_SECRET = os.getenv('SUPABASE_JWT_SECRET', '')
