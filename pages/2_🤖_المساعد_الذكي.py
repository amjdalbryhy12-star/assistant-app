import streamlit as st
import google.generativeai as genai
from duckduckgo_search import DDGS

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")
st.title("🤖 مساعدك الذكي - يجاوب عن أي شي")

genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-1.5-flash")

mode = st.selectbox("وش تبي أساعدك فيه؟",
    ["💬 أي شي - مساعد عام", "💻 برمجة", "🛡️ أمن سيبراني", "📚 دراسة", "💰 محاسبة"])

SEARCH_WORDS = ["آخر", "اخر", "اليوم", "جديد", "الان", "الآن", "تحديث", "خبر", "ثغرة", "2025", "2026"]

def search_internet(question):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(question, max_results=6))
            text = ""
            for r in results:
                text += f"- {r['title']}: {r['body']} | المصدر: {r['href']}\n"
            return text
    except:
        return ""

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

if question := st.chat_input("اسألني عن أي شي..."):
    st.session_state.messages.append({"role": "user", "content": question})
    st.chat_message("user").write(question)
    with st.spinner("جالس أفكر وأبحث لك..."):
        need_search = any(w in question for w in SEARCH_WORDS)
        search_data = search_internet(question) if need_search else ""
        prompt = f"""
        انت مساعد ذكي عام، تساعد في كل شي.
        جاوب باللهجة اليمنية البسيطة.
        التخصص: {mode}
        السؤال: {question}
        نتائج البحث من الإنترنت: {search_data}
        """
        response = model.generate_content(prompt)
        answer = response.text
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.chat_message("assistant").write(answer)
