import streamlit as st
import uuid
from google import genai
from supabase import create_client

# --- إعداد الصفحة ---
st.set_page_config(page_title="مساعد أمجد", page_icon="🤖")
st.title("🤖 مساعد أمجد")

# --- الاتصال ---
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

user_id = "amjad_main"

# --- المحادثة الحالية ---
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- دوال الحفظ والتحميل ---
def load_chat():
    res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").execute()
    return [{"role": r["role"], "content": r["content"]} for r in res.data]

def save_msg(role, content):
    supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": content}).execute()

def delete_current_chat():
    supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute()

# --- تحميل الرسائل أول مرة ---
if not st.session_state.messages:
    st.session_state.messages = load_chat()

# --- القائمة الجانبية ---
with st.sidebar:
    st.markdown("### 💬 محادثاتي")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = f"chat_{str(uuid.uuid4())[:8]}"
        st.session_state.messages = []
        st.rerun()

    if st.button("🗑️ مسح هذي المحادثة", use_container_width=True):
        delete_current_chat()
        st.session_state.messages = []
        st.rerun()

# --- عرض الرسائل ---
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

# --- إرسال رسالة ---
if prompt := st.chat_input("اكتب رسالتك هنا..."):
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    save_msg("user", prompt)

    with st.chat_message("assistant"):
        with st.spinner("يفكر..."):
            try:
                history = "\n".join([f"{x['role']}: {x['content']}" for x in st.session_state.messages])
                full_prompt = f"أنت مساعد أمجد، ترد باللهجة اليمنية، بأسلوب ودود ومختصر.\n\nالمحادثة:\n{history}\n\nرد على آخر رسالة:"
                response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=full_prompt)
                reply = response.text
            except Exception as e:
                reply = f"صار خطأ، حاول مرة ثانية: {e}"
            st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
    save_msg("assistant", reply)
