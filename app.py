import streamlit as st
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch

st.set_page_config(page_title="Super Assistant Free", layout="wide")

@st.cache_resource
def load_model():
    # نموذج خفيف يشتغل على CPU مجاني
    model_name = "microsoft/Phi-3.5-mini-instruct"
    
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=torch.float32,  # CPU ما يدعم float16
        device_map="cpu",
        low_cpu_mem_usage=True
    )
    
    pipe = pipeline(
        "text-generation",
        model=model,
        tokenizer=tokenizer,
        max_new_tokens=512,
        temperature=0.7,
        do_sample=True
    )
    return pipe

st.title("🤖 Super Assistant - النسخة المجانية")
st.info("شغال على CPU Basic مجاني - نموذج Phi-3.5 Mini")

pipe = load_model()

prompt = st.text_area("اكتب سؤالك:", height=150)

if st.button("إرسال"):
    if prompt:
        with st.spinner("جاري التفكير..."):
            result = pipe(prompt)
            st.write(result[0]['generated_text'])
    else:
        st.warning("اكتب سؤال أول")

st.sidebar.markdown("### معلومات")
st.sidebar.write("النموذج: Phi-3.5-mini-instruct")
st.sidebar.write("الحجم: 3.8GB")
st.sidebar.write("العتاد: CPU Basic مجاني")