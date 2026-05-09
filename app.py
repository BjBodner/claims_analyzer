import streamlit as st
import os
import pandas as pd
from dotenv import load_dotenv
from ops_client import OPSClient
from gemini_client import GeminiClient
import utils
from io import BytesIO
from pathlib import Path

# Paths
DOWNLOADS_DIR = Path("downloads")
DOWNLOADS_DIR.mkdir(exist_ok=True)

# Page Config
st.set_page_config(page_title="Patent Claims Analyzer", page_icon="🔍", layout="wide")

# Styling
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .stButton>button {
        width: 100%;
        border-radius: 5px;
        height: 3em;
        background-color: #007bff;
        color: white;
    }
    .diff-container {
        padding: 20px;
        background-color: white;
        border-radius: 10px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        font-family: monospace;
    }
    </style>
    """, unsafe_allow_html=True)

load_dotenv()

# Sidebar - Settings
with st.sidebar:
    st.title("⚙️ Settings")
    epo_key = st.text_input("EPO Consumer Key", value=os.getenv("EPO_CONSUMER_KEY", ""), type="password")
    epo_secret = st.text_input("EPO Consumer Secret", value=os.getenv("EPO_CONSUMER_SECRET", ""), type="password")
    gemini_key = st.text_input("Gemini API Key", value=os.getenv("GEMINI_API_KEY", ""), type="password")
    
    st.divider()
    st.info("The keys can also be stored in a `.env` file.")

# Initialize Clients
ops = None
ai_client = None
if epo_key and epo_secret:
    ops = OPSClient(epo_key, epo_secret)
if gemini_key:
    ai_client = GeminiClient(gemini_key)

# App Title
st.title("🔍 Patent Claims Analyzer")
st.subheader("Analyze family members and track claim evolutions with AI.")

# Tabs
tab1, tab2, tab3 = st.tabs(["📂 Fetch & Download", "⚖️ Compare", "🧠 AI Analysis"])

# Session State Initialization
if "family_members" not in st.session_state:
    st.session_state.family_members = []
if "claims_cache" not in st.session_state:
    st.session_state.claims_cache = {}
if "working_claim" not in st.session_state:
    st.session_state.working_claim = ""

# --- Tab 1: Fetch & Download ---
with tab1:
    col1, col2 = st.columns([3, 1])
    with col1:
        pct_input = st.text_input("Enter PCT / Application Number", placeholder="e.g., WO2023123456 or EP3456789")
    with col2:
        st.write(" ") # Padding
        if st.button("Search Family"):
            if not ops:
                st.error("Please provide EPO credentials in settings.")
            elif pct_input:
                with st.spinner("Searching family..."):
                    try:
                        # Clear cache for new search
                        st.session_state.claims_cache = {}
                        st.session_state.family_members = ops.search_family(pct_input)
                        if not st.session_state.family_members:
                            st.warning("No family members found.")
                    except Exception as e:
                        st.error(f"Error: {e}")
            else:
                st.warning("Please enter a number.")

    if st.session_state.family_members:
        st.write(f"### Found {len(st.session_state.family_members)} Family Members")
        df = pd.DataFrame(st.session_state.family_members)
        st.table(df)
        
        selected_members = st.multiselect("Select members to fetch claims for:", 
                                         options=[m['id'] for m in st.session_state.family_members])
        
        if st.button("Fetch Selected Claims"):
            if not ops:
                st.error("EPO credentials missing.")
            else:
                # Create parent directory
                parent_dir = DOWNLOADS_DIR / pct_input.replace("/", "").replace(" ", "")
                parent_dir.mkdir(exist_ok=True)
                
                for member_id in selected_members:
                    with st.spinner(f"Processing {member_id}..."):
                        # Fetch if not in cache
                        if member_id not in st.session_state.claims_cache:
                            claims = ops.get_claims(member_id)
                            final_claims = ""
                            if 'en' in claims:
                                final_claims = claims['en']
                            elif claims:
                                lang = list(claims.keys())[0]
                                original_text = claims[lang]
                                if ai_client:
                                    st.info(f"Translating {member_id} from {lang} using Gemini...")
                                    final_claims = ai_client.translate_claims(original_text, lang)
                                    st.session_state.claims_cache[f"{member_id}_original"] = original_text
                                    
                                    # Save original version to disk
                                    original_path = parent_dir / f"{member_id}_original_{lang}.md"
                                    utils.save_as_markdown(str(original_path), original_text)
                                else:
                                    final_claims = original_text
                            
                            if final_claims:
                                st.session_state.claims_cache[member_id] = final_claims
                        
                        # ALWAYS save to disk if we have the content
                        if member_id in st.session_state.claims_cache:
                            content = st.session_state.claims_cache[member_id]
                            file_path = parent_dir / f"{member_id}.md"
                            utils.save_as_markdown(str(file_path), content)
                            
                st.success(f"Claims fetched and saved to `{parent_dir}/` directory.")

        # Download Section
        if st.session_state.claims_cache:
            st.divider()
            st.write("### 📥 Downloads")
            for mid, text in st.session_state.claims_cache.items():
                if "_original" in mid: continue
                st.download_button(f"Download {mid}.md", text, file_name=f"{mid}.md", key=f"dl_{mid}")

# --- Tab 2: Compare ---
with tab2:
    st.write("### Compare Versions")
    
    col_a, col_b = st.columns(2)
    with col_a:
        member_a = st.selectbox("Select Version A:", 
                               options=["Working Claim"] + list(st.session_state.claims_cache.keys()))
    with col_b:
        member_b = st.selectbox("Select Version B:", 
                               options=list(st.session_state.claims_cache.keys()))

    # Input for Working Claim
    if member_a == "Working Claim":
        uploaded_file = st.file_uploader("Upload Working Claim (.md)", type=["md"])
        if uploaded_file:
            st.session_state.working_claim = uploaded_file.read().decode("utf-8")
        st.session_state.working_claim = st.text_area("Or paste working claim here:", 
                                                   value=st.session_state.working_claim, height=200)

    if st.button("Generate Comparison"):
        text_a = st.session_state.working_claim if member_a == "Working Claim" else st.session_state.claims_cache.get(member_a, "")
        text_b = st.session_state.claims_cache.get(member_b, "")
        
        if text_a and text_b:
            diff_mode = st.radio("Diff Mode:", ["Side-by-Side", "Inline"], horizontal=True)
            
            if diff_mode == "Inline":
                diff_html = utils.generate_inline_diff(text_a, text_b)
                st.markdown(f'<div class="diff-container">{diff_html}</div>', unsafe_allow_html=True)
            else:
                left, right = utils.generate_side_by_side_diff(text_a, text_b)
                c1, c2 = st.columns(2)
                with c1:
                    st.write(f"**{member_a}**")
                    st.markdown(f'<div class="diff-container">{left}</div>', unsafe_allow_html=True)
                with c2:
                    st.write(f"**{member_b}**")
                    st.markdown(f'<div class="diff-container">{right}</div>', unsafe_allow_html=True)
        else:
            st.error("Please ensure both versions have content.")

# --- Tab 3: AI Analysis ---
with tab3:
    st.write("### 🧠 AI Interpretation")
    st.info("Claude will analyze the changes and explain the legal implications.")
    
    if st.button("Analyze Differences"):
        if not ai_client:
            st.error("Gemini API Key missing.")
        else:
            # Get current selected versions from Tab 2 logic or select new ones
            text_a = st.session_state.working_claim if member_a == "Working Claim" else st.session_state.claims_cache.get(member_a, "")
            text_b = st.session_state.claims_cache.get(member_b, "")
            
            if text_a and text_b:
                with st.spinner("Gemini is thinking..."):
                    analysis = ai_client.analyze_claim_changes(text_a, text_b)
                    st.markdown("---")
                    st.markdown(analysis)
            else:
                st.warning("Please select two versions in the Compare tab first.")
