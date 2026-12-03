import streamlit as st
from groq import Groq
import PyPDF2
import base64
from PIL import Image
import io

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖", layout="wide")
st.title("🤖 المساعد الذكي - PDF + صور")

try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except:
    st.error("⚠️ حط GROQ_API_KEY في Settings > Secrets")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pdf_text" not in st.session_state:
    st.session_state.pdf_text = ""
if "image_data" not in st.session_state:
    st.session_state.image_data = None

if st.button("🗑️ مسح"):
    st.session_state.messages = []
    st.session_state.pdf_text = ""
    st.session_state.image_data = None
    st.rerun()

uploaded_file = st.file_uploader("📄 ارفع PDF أو صورة", type=["pdf", "png", "jpg", "jpeg"])
if uploaded_file is not None:
    if "pdf" in uploaded_file.type:
        pdf_reader = PyPDF2.PdfReader(uploaded_file)
        text = ""
        for page in pdf_reader.pages:
            t = page.extract_text()
            if t:
                text += t + "\n"
        st.session_state.pdf_text = text[:8000]
        st.session_state.image_data = None
        st.success(f"تم رفع PDF: {uploaded_file.name}")
    elif "image" in uploaded_file.type:
        image = Image.open(uploaded_file)
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        st.session_state.image_data = base64.b64encode(buffered.getvalue()).decode()
        st.session_state.pdf_text = ""
        st.success(f"تم رفع الصورة: {uploaded_file.name}")
        st.image(image, caption="الصورة المرفوعة", width=300)

for m in st.session_state.messages:
    if m.get("content"):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

prompt = st.chat_input("اكتب سؤالك هنا...")

if prompt:
    if st.session_state.pdf_text:
        full_prompt = f"هذا محتوى ملف PDF:\n{st.session_state.pdf_text}\n\nالسؤال: {prompt}"
        messages_content = [{"type": "text", "text": full_prompt}]
    elif st.session_state.image_data:
        messages_content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{st.session_state.image_data}"}}
        ]
    else:
        messages_content = [{"type": "text", "text": prompt}]

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("جاري التفكير..."):
            try:
                # موديل الصور مختلف عن موديل النص
                model = "qwen/qwen3.8-27b" if st.session_state.image_data else "openai/gpt-oss-20b"

                history = [
                    {"role": m["role"], "content": str(m["content"])}
                    for m in st.session_state.messages[:-1]
                    if m.get("content")
                ]
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "أنت مساعد مفيد تجيب بالعربي وباختصار. إذا المستخدم رفع ملف أو صورة، جاوب بناءً عليها."},
                        *history,
                        {"role": "user", "content": messages_content}
                    ],
                    temperature=0.7,
                    max_tokens=1000,
                )
                answer = response.choices[0].message.content
                if not answer:
                    answer = "عذراً، حاول مرة أخرى"
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except Exception as e:
                st.error(f"خطأ: {e}")
