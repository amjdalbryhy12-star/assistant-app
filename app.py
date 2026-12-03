import streamlit as st
import groq
from PyPDF2 import PdfReader
import base64
from PIL import Image
import io
import docx
import pandas as pd

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")
st.title("🤖 المساعد الذكي - PDF + صور + Word + Excel")

try:
    client = groq.Groq(api_key=st.secrets["GROQ_API_KEY"])
except:
    st.error("حط GROQ_API_KEY في الاعدادات > الاسرار")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pdf_text" not in st.session_state:
    st.session_state.pdf_text = ""
if "image_data" not in st.session_state:
    st.session_state.image_data = None

if st.button("🔄 بحث جديد"):
    st.session_state.messages = []
    st.session_state.pdf_text = ""
    st.session_state.image_data = None
    st.rerun()

uploaded_file = st.file_uploader("ارفع ملف PDF او صورة او Word او Excel", type=["pdf", "png", "jpg", "jpeg", "docx", "xlsx"])
if uploaded_file is not None:
    if "pdf" in uploaded_file.type:
        reader = PdfReader(uploaded_file)
        st.session_state.pdf_text = "".join([p.extract_text() or "" for p in reader.pages])
        st.success("تم قراءة PDF")
    elif "docx" in uploaded_file.name:
        doc = docx.Document(uploaded_file)
        st.session_state.pdf_text = "\n".join([p.text for p in doc.paragraphs])
        st.success("تم قراءة ملف Word")
    elif "xlsx" in uploaded_file.name:
        df = pd.read_excel(uploaded_file)
        st.session_state.pdf_text = df.to_string()
        st.success("تم قراءة ملف Excel")
    else:
        st.session_state.image_data = base64.b64encode(uploaded_file.getvalue()).decode()
        st.success("تم رفع الصورة")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("اكتب سؤالك هنا...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    messages = [{"role": "system", "content": "انت مساعد ذكي تتكلم بالعربي. جاوب بشكل نظيف بدون كود."}]
    if st.session_state.pdf_text:
        messages.append({"role": "user", "content": f"نص الملف:\n{st.session_state.pdf_text[:8000]}\n\nسؤال المستخدم: {prompt}"})
    elif st.session_state.image_data:
        messages.append({"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{st.session_state.image_data}"}}]})
    else:
        messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        resp = client.chat.completions.create(model="llama-3.3-70b-versatile", messages=messages)
        answer = resp.choices[0].message.content
        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
