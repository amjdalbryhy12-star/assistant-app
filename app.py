import streamlit as st
from groq import Groq

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")
st.title("🤖 المساعد الذكي")

# 1. حماية الـ API Key
try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except:
    st.error("⚠️ حط GROQ_API_KEY في Settings > Secrets")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

# زر مسح المحادثة
if st.button("🗑️ مسح المحادثة"):
    st.session_state.messages = []
    st.rerun()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("اكتب سؤالك هنا...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            # 2. system prompt عشان يرد بالعربي
            messages = [
                {"role": "system", "content": "أنت مساعد مفيد تجيب بالعربي وباختصار"},
                *st.session_state.messages
            ]
            # 3. stream عشان يطلع كلمة كلمة
            stream = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=messages,
                temperature=0.7,
                max_tokens=1000,
                stream=True,
            )
            answer = st.write_stream(stream)
            st.session_state.messages.append({"role": "assistant", "content": answer})
        except Exception as e:
            st.error(f"خطأ: {e}")
