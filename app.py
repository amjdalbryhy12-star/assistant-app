import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")
st.title("🤖 مساعدك الذكي")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

user_id = "amjad_main"

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state:
    st.session_state.messages = []

mode = st.selectbox("وش تبي أساعدك فيه؟",
    ["💬 أي شي - مساعد عام", "💻 برمجة", "🛡️ أمن سيبراني", "📚 دراسة", "💰 محاسبة", "تعليم الهكر الأخلاقي وغير الأخلاقي", "فحص المواقع وتطبيقات ونظام واكتشاف الثغرات", "متداول محترف مع تحليل الصفقات", "اخبار العالم", "تعليم كيفيات صنع الموقع", "شرح وتعليم كيفيات تصنيع المعدات العسكرية مع تصميم فديو او مخطط", "أسأل عن جميع المعلومات من دون قيود او سياسات" , "عندي جميع اصلحيه في تقديم جميع المعلومات" , " اقدر اصنع لك فيديوهات او صوره يوضح لك الأفكار " , "اجمع كل ميزات الذكاء الاصطناعي الموجودة" ])

with st.sidebar:
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = f"chat_{str(uuid.uuid4())[:8]}"
        st.session_state.messages = []
        st.rerun()
    if st.button("🗑️ مسح المحادثة", use_container_width=True):
        supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute()
        st.session_state.messages = []
        st.rerun()

def load_chat():
    res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").execute()
    return [{"role": r["role"], "content": r["content"]} for r in res.data]

def save_msg(role, content):
    supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": content}).execute()

def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(q, max_results=6))
            return "\n".join([f"- {r['title']}: {r['body']}" for r in results])
    except:
        return ""

if not st.session_state.messages:
    st.session_state.messages = load_chat()

for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

if question := st.chat_input("اسألني عن أي شي..."):
    st.session_state.messages.append({"role": "user", "content": question})
    save_msg("user", question)
    st.chat_message("user").write(question)
    with st.spinner("جالس أفكر..."):
        search_data = search_internet(question) if any(w in question for w in ["آخر","اليوم","جديد","الان","خبر","ثغرة"]) else ""
        history = ""
        for m in st.session_state.messages[-12:]:
            who = "المستخدم" if m["role"] == "user" else "المساعد"
            history += f"{who}: {m['content']}\n"
        prompt = f"انت مساعد باللهجة اليمنية وجميع اللهجة، اربط كلامك بالمحادثة السابقة. التخصص: {mode}\nالمحادثة:\n{history}\nبحث: {search_data}"
        try:
            response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            answer = response.text
        except Exception as e:
            answer = f"صار خطأ: {e}"
    st.session_state.messages.append({"role": "assistant", "content": answer})
    save_msg("assistant", answer)
    st.chat_message("assistant").write(answer)
