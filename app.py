import streamlit as st

st.set_page_config(page_title="أكاديمية الأمن السيبراني", layout="centered")

st.markdown('<h2 style="text-align:right; font-size:28px;">أكاديمية الأمن السيبراني 🛡️</h2>', unsafe_allow_html=True)
st.markdown('<p style="text-align:right; font-size:18px;">مستوى عالمي</p>', unsafe_allow_html=True)
st.success("✅ أهلاً فيك يا بطل المستقبل")

st.markdown("### 📚 الدروس")
st.markdown("**الدرس 1: ما هو التصيد؟**")
st.markdown("التصيد هو رسالة كاذبة تحاول تسرق بياناتك. لا تضغط على أي رابط غريب.")

st.markdown("### 🧪 اختبر نفسك")
ans1 = st.radio("وصلتك رسالة: فزت بجائزة! وش تسوي؟", ["أضغط الرابط بسرعة", "ما أضغط وأبلغ عنها", "أرسلها لأصحابي"])

if st.button("تحقق من إجابتي"):
    if "ما أضغط" in ans1:
        st.success("صح عليك! +10 نقاط 🔥")
    else:
        st.error("غلط! لا تضغط أبداً")
