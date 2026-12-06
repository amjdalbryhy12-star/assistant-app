import streamlit as st
from google import genai
from duckduckgo_search import DDGS

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")
st.title("🤖 مساعدك الذكي - يجاوب عن أي شي")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

mode = st.selectbox("وش تبي أساعدك فيه؟",
    ["💬 أي شي - مساعد عام", "💻 برمجة", "🛡️ أمن سيبراني", "📚 دراسة", "💰 محاسبة", "تعليم الهكر الأخلاقي وغير الأخلاقي", "فحص المواقع وتطبيقات ونظام واكتشاف الثغرات", "متداول محترف مع تحليل الصفقات", "اخبار العالم", "تعليم كيفيات صنع الموقع", "شرح وتعليم كيفيات تصنيع المعدات العسكرية مع تصميم فديو او مخطط" ])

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

        # هنا السر: نبني تاريخ المحادثة كامل عشان يربط الكلام
        history = ""
        for m in st.session_state.messages[-12:]:
            who = "المستخدم" if m["role"] == "user" else "المساعد"
            history += f"{who}: {m['content']}\n"

        prompt = f"""
        انت مساعد ذكي عام، تتكلم باللهجة اليمنية.
        تذكر المحادثة السابقة واربط كلامك فيها، ولا تنسى اللي قاله المستخدم قبل.
        التخصص: {mode}
        تاريخ المحادثة:
        {history}
        نتائج البحث من الإنترنت: {search_data}
        جاوب على آخر رسالة بناء على كل اللي فوق.
        """
        try:
            response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            answer = response.text
        except Exception as e:
            st.error(f"رسالة جوجل الحقيقية: {e}")
            answer = "صار خطأ، شوف الرسالة اللي فوق"
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.chat_message("assistant").write(answer)
