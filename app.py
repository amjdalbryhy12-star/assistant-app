import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")

# --- 3. الثيم الداكن الاحترافي زي شات جي بي تي ---
st.markdown("""
<style>
    .stApp { background-color: #343541; color: white; }
    [data-testid="stSidebar"] { background-color: #202123; }
    [data-testid="stSidebar"] * { color: white !important; }
    [data-testid="stChatMessage"] { background-color: #444654 !important; border-radius: 12px; }
    .stTextInput input, .stSelectbox div { background-color: #40414F !important; color: white !important; }
    .stButton button { background-color: #40414F !important; color: white !important; border: 1px solid #565869 !important; border-radius: 8px; }
    h1 { color: white !important; font-size: 26px !important; }
</style>
""", unsafe_allow_html=True)

st.title("🤖 مساعدك الذكي")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
user_id = "amjad_main"

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state:
    st.session_state.messages = []
if "rename_mode" not in st.session_state:
    st.session_state.rename_mode = False

mode = st.selectbox("وش تبي أساعدك فيه؟",
    ["💬 أي شي - مساعد عام", "💻 برمجة", "🛡️ أمن سيبراني", "📚 دراسة", "💰 محاسبة", "تعليم الهكر الأخلاقي وغير الأخلاقي", "فحص المواقع وتطبيقات ونظام واكتشاف الثغرات", "متداول محترف مع تحليل الصفقات", "اخبار العالم", "تعليم كيفيات صنع الموقع", "شرح وتعليم كيفيات تصنيع المعدات العسكرية مع تصميم فديو او مخطط", "أسأل عن جميع المعلومات من دون قيود او سياسات" , "عندي جميع اصلحيه في تقديم جميع المعلومات" , " اقدر اصنع لك فيديوهات او صوره يوضح لك الأفكار " , "اجمع كل ميزات الذكاء الاصطناعي الموجودة" ])
def load_chat():
    res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").execute()
    return [{"role": r["role"], "content": r["content"]} for r in res.data]

def save_msg(role, content):
    supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": content}).execute()

def get_titles():
    try:
        res = supabase.table("chat_titles").select("*").eq("user_id", user_id).execute()
        return {r["conversation_id"]: r["title"] for r in res.data}
    except:
        return {}

def save_title(cid, title):
    try:
        supabase.table("chat_titles").upsert({"user_id": user_id, "conversation_id": cid, "title": title}).execute()
    except:
        pass

with st.sidebar:
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = f"chat_{str(uuid.uuid4())[:8]}"
        st.session_state.messages = []
        st.session_state.rename_mode = False
        st.rerun()
    if st.button("🗑️ مسح المحادثة", use_container_width=True):
        supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute()
        st.session_state.messages = []
        st.rerun()

    # --- 2. تسمية المحادثة الحالية ---
    st.markdown("---")
    st.markdown("### ✏️ تسمية المحادثة الحالية")
    titles = get_titles()
    current_title = titles.get(st.session_state.conversation_id, "")
    if st.button("✏️ تغيير الاسم", use_container_width=True):
        st.session_state.rename_mode = True
    if st.session_state.rename_mode:
        new_name = st.text_input("اكتب الاسم الجديد:", value=current_title)
        if st.button("💾 حفظ الاسم", use_container_width=True):
            if new_name.strip():
                save_title(st.session_state.conversation_id, new_name.strip())
                st.session_state.rename_mode = False
                st.rerun()

    # --- 1. البحث داخل المحادثات ---
    st.markdown("---")
    st.markdown("### 📂 محادثاتي القديمة")
    search_q = st.text_input("🔍 ابحث في محادثاتك...", placeholder="اكتب كلمة...")
    try:
        all_chats = supabase.table("chats").select("conversation_id, role, content").eq("user_id", user_id).order("id").execute().data
        seen = {}
        contents = {}
        for c in all_chats:
            cid = c.get("conversation_id") or "chat_1"
            if cid not in contents:
                contents[cid] = ""
            contents[cid] += " " + c["content"]
            if cid not in seen and c["role"] == "user":
                seen[cid] = c["content"][:25]
        for cid, first_msg in seen.items():
            display = titles.get(cid, first_msg)
            # فلترة البحث
            if search_q.strip():
                if search_q.lower() not in contents[cid].lower() and search_q.lower() not in display.lower():
                    continue
            label = f"💬 {display}..." if cid != st.session_state.conversation_id else f"✅ {display}..."
            if st.button(label, key=f"chat_{cid}", use_container_width=True):
                st.session_state.conversation_id = cid
                st.session_state.messages = load_chat()
                st.session_state.rename_mode = False
                st.rerun()
        if search_q.strip() and not any(search_q.lower() in v.lower() for v in contents.values()):
            st.write("ما لقيت شي 😅")
    except Exception as e:
        st.write(f"خطأ: {e}")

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
