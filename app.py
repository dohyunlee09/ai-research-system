import streamlit as st
import google.generativeai as genai
import sqlite3
import datetime
import pdfplumber
import io
from duckduckgo_search import DDGS 

# ---------------------------------------------------------
# 💾 DB 관리 
# ---------------------------------------------------------
def init_db():
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS research_history
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  session_name TEXT,
                  query TEXT,
                  ans1 TEXT,
                  ans2 TEXT,
                  created_at TEXT)''') 
    conn.commit()
    conn.close()

def save_history(session_name, query, ans1, ans2):
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT INTO research_history (session_name, query, ans1, ans2, created_at) VALUES (?, ?, ?, ?, ?)",
              (session_name, query, ans1, ans2, now_str))
    conn.commit()
    conn.close()

def load_history(session_name):
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute("SELECT query, ans1, ans2 FROM research_history WHERE session_name = ? ORDER BY id ASC", (session_name,))
    data = c.fetchall()
    conn.close()
    return data

def get_all_sessions():
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute("SELECT session_name FROM research_history GROUP BY session_name ORDER BY max(created_at) DESC")
    sessions = [row[0] for row in c.fetchall()]
    conn.close()
    return sessions

# ---------------------------------------------------------
# 📄 고성능 PDF 텍스트 추출 & 웹 검색 함수
# ---------------------------------------------------------
def extract_text_from_pdf(uploaded_file):
    text = ""
    try:
        uploaded_file.seek(0)
        with pdfplumber.open(io.BytesIO(uploaded_file.read())) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
    except Exception as e:
        return f"PDF 읽기 오류: {e}"
    return text

def search_web(query):
    try:
        results = DDGS().text(query, max_results=3) 
        if not results:
            return "검색 결과가 없습니다."
        
        search_text = "[실시간 웹 검색 결과]\n"
        for r in results:
            search_text += f"▪ 제목: {r['title']}\n▪ 링크: {r['href']}\n▪ 내용: {r['body']}\n\n"
        return search_text
    except Exception as e:
        return f"웹 검색 중 오류 발생: {e}"

# ---------------------------------------------------------
# 🖥️ 메인 UI 및 앱 로직
# ---------------------------------------------------------
st.set_page_config(page_title="🛡️ AI 심층 연구 시스템", layout="wide")

init_db()

if "current_session" not in st.session_state:
    st.session_state.current_session = f"새 연구 {datetime.datetime.now().strftime('%m%d_%H%M')}"

# ==========================================
# ⬅️ 사이드바 UI
# ==========================================
st.sidebar.title("📚 연구 기록실")
api_key = st.sidebar.text_input("Gemini API 키 입력:", type="password")

if st.sidebar.button("➕ 새 연구 시작"):
    st.session_state.current_session = f"새 연구 {datetime.datetime.now().strftime('%m%d_%H%M')}"
    st.rerun()

st.sidebar.divider()
st.sidebar.markdown("**[ 기존 연구 목록 ]**")
sessions = get_all_sessions()
for session in sessions:
    if st.sidebar.button(f"📌 {session}", use_container_width=True):
        st.session_state.current_session = session
        st.rerun()

st.sidebar.divider()
st.sidebar.markdown("**📄 현재 연구 기준 문서 (PDF)**")
uploaded_file = st.sidebar.file_uploader("여기에 PDF를 올려주세요.", type=["pdf"])

st.sidebar.divider()
st.sidebar.markdown("**🌐 외부 지식 연동**")
use_web_search = st.sidebar.checkbox("실시간 웹 검색 켜기 (최신 정보 확인용)", value=False)

# ==========================================
#  메인 화면 UI
# ==========================================
st.title("🛡️ AI 심층 교차 검증 시스템")
st.markdown(f"**📂 현재 진행 중인 기록:** `{st.session_state.current_session}`")
st.divider()

history_data = load_history(st.session_state.current_session)

for row in history_data:
    query, ans1, ans2 = row
    
    st.subheader(f"🗣️ 질문: {query}")
    
    # 💡 [핵심 수정] 3:1 비율을 1:1(균등) 비율로 변경하여 심층 검증 칸을 넓고 시원하게 만듦!
    col1, col2 = st.columns([1, 1]) 
    
    with col1:
        st.markdown("### 📝 1차 답변")
        st.markdown(ans1)
        
    with col2:
        st.markdown("### 🛡️ 심층 검증")
        st.markdown(ans2)
    
    st.divider()

# ==========================================
# 하단 고정 채팅 입력창
# ==========================================
if user_query := st.chat_input("업로드한 문서에 대해 질문하세요..."):
    if not api_key:
        st.warning("⚠️ 사이드바에 API 키를 먼저 입력하세요.")
        st.stop()
    
    st.subheader(f"🗣️ 질문: {user_query}")
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-3.6-flash")

        with st.status(f"🧠 분석 및 검증 중...", expanded=True) as status:
            
            context_text = ""
            if uploaded_file is not None:
                st.write(f"📄 '{uploaded_file.name}' 문서 정밀 판독 중...")
                context_text = extract_text_from_pdf(uploaded_file)
            
            web_context = ""
            if use_web_search:
                st.write("🌐 인터넷 최신 정보 검색 중...")
                web_context = search_web(user_query)
            
            st.write("🔄 이전 대화 맥락 연결 중...")
            past_context = ""
            if history_data:
                past_context = "[이전 대화 내역]\n"
                for h_query, h_ans, _ in history_data[-3:]: 
                    past_context += f"사용자: {h_query}\nAI: {h_ans}\n\n"

            st.write("1차 답변 생성 중...")
            gen_prompt = f"""
            {past_context}
            
            [기준 문서 내용]
            {context_text if context_text else "제공된 기준 문서 없음"}
            
            {web_context}
            
            [현재 사용자 질문]: {user_query}
            
            지침:
            1. [기준 문서 내용] 또는 [실시간 웹 검색 결과]가 제공되었다면 이를 바탕으로 정확하게 답변해라.
            2. [이전 대화 내역]이 있다면 맥락을 자연스럽게 이어가라.
            3. 웹 검색 결과를 참고했다면 출처(링크)를 표시해라.
            """
            ans1 = model.generate_content(gen_prompt).text
            
            st.write("2차 심층 검증 중...")
            critic_prompt = f"""
            질문: {user_query}
            1차 답변: {ans1}
            기준 문서 내용 요약: {context_text[:500]}...
            
            위 1차 답변이 제공된 정보나 요구사항에 맞게 올바르게 작성되었는지 팩트체크해라.
            """
            ans2 = model.generate_content(critic_prompt).text
            
            save_history(st.session_state.current_session, user_query, ans1, ans2)
            status.update(label="연구 완료!", state="complete")
            st.rerun()
            
    except Exception as e:
        st.error(f"오류 발생: {e}")