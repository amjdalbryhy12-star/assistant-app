import os
import re
import json
import time
import base64
import requests
import PyPDF2
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
import google.generativeai as genai
from groq import Groq
from supabase import create_client, Client

st.set_page_config(page_title="واصل AI", page_icon="💬", layout="wide", initial_sidebar_state="collapsed")

# =================== CSS ===================
st.markdown("""
<style>
.stApp { background: #EFEAE2; direction: rtl; }
header { visibility: hidden; }
.block-container { padding: 0 !important; max-width: 100% !important; }
.main .block-container { padding-bottom: 90px !important; }
.wa-header {
  background: #075E54; color: white; padding: 10px 14px;
  display: flex; align-items: center; gap: 10px;
  position: fixed; top: 0; left: 0; right: 0; z-index: 999;
}
.wa-header img { width: 38px; height: 38px; border-radius: 50%; object-fit: cover; }
.wa-header .name { font-weight: 700; font-size: 16px; }
.wa-header .status { font-size: 12px; opacity: .85; }
.chat-area { padding: 70px 10px 90px 10px; }
.msg-row { display: flex; margin: 6px 0; }
.msg-row.user { justify-content: flex-start; }
.msg-row.ai { justify-content: flex-end; }
.bubble {
  max-width: 78%; padding: 8px 10px; border-radius: 12px;
  font-size: 15px; line-height: 1.6; word-wrap: break-word;
  box-shadow: 0 1px 1px rgba(0,0,0,.15); position: relative;
}
.msg-row.user .bubble { background: #D9FDD3; border-top-left-radius: 0; }
.msg-row.ai .bubble { background: #fff; border-top-right-radius: 0; }
.msg-time { font-size: 10px; color: #888; text-align: left; margin-top: 4px; }
input[type="text"], textarea, select {
    background: white !important;
    color: black !important;
    border: 1px solid #ddd !important;
}
</style>
""", unsafe_allow_html=True)

# =================== المفاتيح ===================
GEMINI_KEY = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
GROQ_KEY = st.secrets.get("GROQ_API_KEY", "") if hasattr(st, "secrets") else ""
SUPABASE_URL = st.secrets.get("SUPABASE_URL", "") if hasattr(st, "secrets") else ""
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "") if hasattr(st, "secrets") else ""

if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)
    gemini_client = genai
else:
    gemini_client = None

groq_client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None
supabase: Client | None = None
if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase = None

# =================== موديلاتك الأصلية - ما تغيرت ===================
gemini_models = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-neon", "gemini-4-carbon"]
groq_models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b", "llama-3.1-8b-instant", "llama-3.3-70b-versatile"]

# =================== دوال مساعدة ===================
def clean_text(t):
    if not isinstance(t, str): return str(t)
    t = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', t)
    return t

def ask_ai(prompt, use_groq=False):
    if use_groq and groq_client:
        for m in groq_models:
            try:
                if isinstance(prompt, list):
                    txt = " ".join([str(x) for x in prompt if isinstance(x, str)])
                else:
                    txt = prompt
                r = groq_client.chat.completions.create(model=m, messages=[{"role": "user", "content": txt}], max_tokens=4000)
                class R: pass
                rr = R(); rr.text = r.choices[0].message.content
                return rr, None
            except Exception as e:
                last = str(e); continue
        return None, last
    if not gemini_client:
        return None, "مافي مفتاح Gemini"
    for m in gemini_models:
        try:
            model = genai.GenerativeModel(m)
            r = model.generate_content(prompt)
            return r, None
        except Exception as e:
            last = str(e); continue
    return None, last

def search_internet(q):
    try:
        r = requests.get(f"https://duckduckgo.com/html/?q={q}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        txt = re.sub(r'<[^>]+>', ' ', r.text)
        txt = re.sub(r'\s+', ' ', txt)
        return txt[:4000]
    except Exception as e:
        return f"خطأ بحث: {e}"

def build_website(idea):
    prompt = f"""اكتب موقع HTML كامل في ملف واحد، CSS و JS داخل نفس الملف، فكرة الموقع: {idea}
    تصميم عصري جميل، عربي RTL، متجاوب، بدون روابط خارجية. ارجع الكود فقط بين ```html و ```"""
    r, err = ask_ai(prompt)
    if not r: return None, err
    txt = r.text
    m = re.search(r'```html(.*?)```', txt, re.S)
    if m: return m.group(1).strip(), None
    return txt, None

def generate_image_gemini(prompt):
    if not gemini_client: return None, None, "مافي مفتاح"
    try:
        model = genai.GenerativeModel("gemini-nano-banana-3")
        r = model.generate_content(f"Generate image: {prompt}")
        for part in r.candidates[0].content.parts:
            if hasattr(part, 'inline_data') and part.inline_data:
                img = Image.open(__import__('io').BytesIO(part.inline_data.data))
                return img, "gemini", None
        return None, None, "ما طلعت صورة"
    except Exception as e:
        return None, None, str(e)

def generate_video_veo(prompt):
    if not gemini_client: return None, "مافي مفتاح"
    try:
        model = genai.GenerativeModel("gemini-3.0-flash-preview")
        r = model.generate_content(f"اكتب وصف فيديو: {prompt}")
        return None, "الفيديو غير متاح حاليا في هذا الموديل، جرب توليد صورة بدلاً منه. الوصف: " + r.text[:500]
    except Exception as e:
        return None, str(e)

def chat_to_html(msgs):
    h = "<html dir='rtl'><body style='font-family:Arial;background:#EFEAE2;padding:20px'>"
    for m in msgs:
        bg = "#D9FDD3" if m['role'] == 'user' else "#fff"
        h += f"<div style='background:{bg};padding:10px;border-radius:10px;margin:8px;max-width:80%'>{m['content']}</div>"
    h += "</body></html>"
    return h

# =================== Supabase ===================
def save_msg(role, content):
    if not supabase: return
    try:
        supabase.table("messages").insert({"role": role, "content": content}).execute()
    except Exception: pass

def get_history(limit=20):
    if not supabase: return ""
    try:
        res = supabase.table("messages").select("*").order("created_at", desc=True).limit(limit).execute()
        rows = list(reversed(res.data or []))
        return "\n".join([f"{r['role']}: {r['content'][:500]}" for r in rows])
    except Exception: return ""

def save_website_to_db(title, code):
    if not supabase: return
    try: supabase.table("websites").insert({"title": title, "code": code}).execute()
    except Exception: pass

# =================== نظام المحادثات ===================
def get_chats():
    if "chats" not in st.session_state:
        st.session_state.chats = {"محادثة 1": []}
        st.session_state.current_chat = "محادثة 1"
    return st.session_state.chats

def new_chat():
    chats = get_chats()
    n = len(chats) + 1
    name = f"محادثة {n}"
    chats[name] = []
    st.session_state.current_chat = name
    st.session_state.messages = []

# =================== حالة الجلسة ===================
for k, v in {
    "messages": [], "show_upload": None, "reply_to": "", "last_website": "",
    "last_website_title": "", "notebook_text": "", "active_gpt": "عام",
    "my_gpts": {"عام": "انت مساعد ذكي ودود بالعربي"}, "use_groq": False,
    "user_info": {"name": "", "city": "", "goal": ""}, "logged_in": False,
    "wa_input": ""
}.items():
    if k not in st.session_state: st.session_state[k] = v

# =================== تسجيل الدخول الحقيقي - Supabase Auth ===================
if not st.session_state.logged_in:
    st.markdown("<div style='text-align:center;padding:40px 20px'><h1 style='color:#075E54'>💬 واصل AI</h1><p style='color:#555'>مساعدك الذكي</p></div>", unsafe_allow_html=True)
    tab_login, tab_signup = st.tabs(["🔑 دخول", "📝 تسجيل جديد"])
    with tab_login:
        email = st.text_input("📧 إيميلك:", key="login_email")
        password = st.text_input("🔒 كلمة السر:", type="password", key="login_pass")
        if st.button("دخول 🚀", use_container_width=True, key="btn_login"):
            if not supabase:
                st.error("Supabase مو مربوط")
            elif email and password:
                try:
                    res = supabase.auth.sign_in_with_password({"email": email, "password": password})
                    if res.user:
                        st.session_state.user_info = {"name": email, "email": email, "user_id": res.user.id}
                        st.session_state.logged_in = True
                        st.rerun()
                except Exception as e:
                    st.error(f"خطأ في الدخول: {e}")
            else:
                st.warning("اكتب إيميل وكلمة سر")
    with tab_signup:
        email2 = st.text_input("📧 إيميلك الجديد:", key="signup_email")
        password2 = st.text_input("🔒 كلمة سر جديدة:", type="password", key="signup_pass")
        password3 = st.text_input("🔒 أكد كلمة السر:", type="password", key="signup_pass2")
        if st.button("إنشاء حساب ✨", use_container_width=True, key="btn_signup"):
            if not supabase:
                st.error("Supabase مو مربوط")
            elif not email2 or "@" not in email2:
                st.warning("اكتب إيميل صحيح")
            elif len(password2) < 6:
                st.warning("كلمة السر لازم 6 أحرف على الأقل")
            elif password2 != password3:
                st.warning("كلمتين السر مو متطابقة")
            else:
                try:
                    res = supabase.auth.sign_up({"email": email2, "password": password2})
                    if res.user:
                        st.success("تم إنشاء الحساب! الحين سجل دخول من تبويب الدخول")
                    else:
                        st.info("تم إرسال رسالة تأكيد لإيميلك، أكدها وبعدين سجل دخول")
                except Exception as e:
                    st.error(f"خطأ: {e}")
    st.stop()

# =================== هيدر ===================
st.markdown(f"""
<div class="wa-header">
  <img src="https://i.pravatar.cc/100?img=12">
  <div><div class="name">واصل AI 🤖</div><div class="status">متصل الآن • {st.session_state.user_info.get('name','')}</div></div>
</div>
""", unsafe_allow_html=True)

# =================== القائمة الجانبية ===================
get_chats()
with st.sidebar:
    st.markdown(f"👤 {st.session_state.user_info.get('email','')}")
    if st.button("🚪 تسجيل خروج", use_container_width=True):
        try:
            if supabase: supabase.auth.sign_out()
        except Exception: pass
        st.session_state.logged_in = False
        st.session_state.messages = []
        st.rerun()
    st.divider()
    st.markdown("### 💬 محادثاتي")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        new_chat()
        st.rerun()
    st.divider()
    for chat_name in list(st.session_state.chats.keys()):
        col_open, col_del = st.columns([4, 1])
        with col_open:
            if st.button(f"💬 {chat_name}", key=f"open_{chat_name}", use_container_width=True):
                st.session_state.current_chat = chat_name
                st.session_state.messages = st.session_state.chats[chat_name]
                st.rerun()
        with col_del:
            if st.button("🗑️", key=f"del_{chat_name}", use_container_width=True):
                del st.session_state.chats[chat_name]
                if st.session_state.current_chat == chat_name:
                    if len(st.session_state.chats) == 0:
                        st.session_state.chats = {"محادثة 1": []}
                    st.session_state.current_chat = list(st.session_state.chats.keys())[0]
                    st.session_state.messages = st.session_state.chats[st.session_state.current_chat]
                st.rerun()
    st.divider()
    if st.button("🗑️ حذف كل المحادثات", use_container_width=True):
        st.session_state.chats = {"محادثة 1": []}
        st.session_state.current_chat = "محادثة 1"
        st.session_state.messages = []
        st.rerun()

# =================== تبويبات ===================
tabs = st.tabs(["💬 محادثة", "🎨 موقع", "📄 ملف", "🔗 رابط", "🎬 فيديو", "🖼️ صورة", "🔍 بحث", "📚 Notebook", "📊 مستند", "🌐 ترجمة", "🎥 3D"])

with tabs[0]:
    st.markdown('<div class="chat-area">', unsafe_allow_html=True)
    for i, m in enumerate(st.session_state.messages):
        role = "user" if m["role"] == "user" else "ai"
        st.markdown(f'<div class="msg-row {role}"><div class="bubble">{m["content"]}<div class="msg-time">الآن ✓✓</div></div></div>', unsafe_allow_html=True)
        bc1, bc2 = st.columns([1, 1])
        with bc1:
            if st.button("📋 نسخ", key=f"copy_{i}", use_container_width=True):
                st.toast("تم النسخ")
        with bc2:
            if st.button("↩️ رد", key=f"reply_{i}", use_container_width=True):
                st.session_state.reply_to = m["content"]
                st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)
    if st.session_state.get("show_upload") == "gallery":
        up = st.file_uploader("اختر صورة أو ملف", type=["png", "jpg", "jpeg", "pdf", "txt"], key="up_gallery")
        if up is not None:
            if st.button("📤 ارسل", use_container_width=True, key="bar_send_gallery"):
                try:
                    if up.type.startswith("image"):
                        img = Image.open(up)
                        st.image(img, width=200)
                        r, err = ask_ai(["صف هذه الصورة ورد عليها", img])
                    else:
                        txt = up.read().decode("utf-8", errors="ignore")
                        r, err = ask_ai(f"حلل هذا الملف:\n{txt[:4000]}")
                    if r:
                        st.session_state.messages.append({"role": "user", "content": f"📎 {up.name}"})
                        save_msg("user", f"📎 {up.name}")
                        save_msg("assistant", r.text)
                        st.session_state.messages.append({"role": "assistant", "content": r.text})
                        st.session_state.chats[st.session_state.current_chat] = st.session_state.messages
                        st.session_state.show_upload = None
                        st.rerun()
                    else: st.error(err)
                except Exception as e: st.error(str(e))
    if st.session_state.get("show_upload") == "cam":
        cam = st.camera_input("التقط صورة", key="cam_input")
        if cam is not None and st.button("📤 ارسل الصورة", use_container_width=True, key="bar_send_cam"):
            img = Image.open(cam)
            r, err = ask_ai(["صف هذه الصورة", img])
            if r:
                st.session_state.messages.append({"role": "user", "content": "📷 صورة"})
                save_msg("user", "📷 صورة")
                save_msg("assistant", r.text)
                st.session_state.messages.append({"role": "assistant", "content": r.text})
                st.session_state.chats[st.session_state.current_chat] = st.session_state.messages
                st.session_state.show_upload = None
                st.rerun()
            else: st.error(err)
    if st.session_state.get("show_upload") == "voice":
        st.write("🎤 سجل صوتك:")
        voice = st.audio_input("اضغط للتسجيل", key="voice_input")
        if voice is not None:
            st.audio(voice)
            if st.button("📤 ارسل الصوت", use_container_width=True, key="bar_send_voice"):
                with st.spinner("جالس أسمعك..."):
                    try:
                        tmp_voice = f"/tmp/voice_{int(time.time())}.wav"
                        with open(tmp_voice, "wb") as f: f.write(voice.getbuffer())
                        voice_file = gemini_client.files.upload(file=tmp_voice)
                        r, err = ask_ai(["حول هذا الصوت لنص بالعربي، وبعدين رد عليه كمساعد ذكي", voice_file])
                        if r:
                            st.session_state.messages.append({"role": "user", "content": "🎤 [رسالة صوتية]"})
                            save_msg("user", "🎤 [رسالة صوتية]")
                            save_msg("assistant", r.text)
                            st.session_state.messages.append({"role": "assistant", "content": r.text})
                            st.session_state.chats[st.session_state.current_chat] = st.session_state.messages
                            st.session_state.show_upload = None
                            st.rerun()
                        else: st.error(f"❌ {err}")
                    except Exception as e: st.error(f"خطأ: {e}")
    col_write, col_attach, col_cam, col_mic, col_send = st.columns([6, 1, 1, 1, 1])
    with col_write:
        prompt = st.text_input("مراسلة", placeholder="مراسلة...", key="wa_input", label_visibility="collapsed")
    with col_attach:
        if st.button("📎", use_container_width=True, key="wa_attach"):
            st.session_state.show_upload = "gallery"; st.rerun()
    with col_cam:
        if st.button("📷", use_container_width=True, key="wa_cam"):
            st.session_state.show_upload = "cam"; st.rerun()
    with col_mic:
        if st.button("🎤", use_container_width=True, key="wa_mic"):
            st.session_state.show_upload = "voice"; st.rerun()
    with col_send:
        send_wa = st.button("➤", use_container_width=True, key="wa_send")
    if send_wa and prompt and prompt.strip() != "":
        reply_context = ""
        if st.session_state.get("reply_to"):
            reply_context = f"\nالمستخدم يرد على هذه الرسالة: {st.session_state.reply_to}\n"
            st.session_state.reply_to = ""
        hist = get_history()
        st.session_state.messages.append({"role": "user", "content": clean_text(prompt)})
        st.session_state.chats[st.session_state.current_chat] = st.session_state.messages
        save_msg("user", prompt)
        with st.spinner("جالس أفكر..."):
            gpt_prompt = st.session_state.my_gpts.get(st.session_state.active_gpt, "")
            mem = st.session_state.user_info
            full = f"انت: {gpt_prompt}\nمعلومات: {mem.get('name','')} من {mem.get('city','')} هدفه {mem.get('goal','')}\nالتاريخ:\n{hist}\n{reply_context}\nالمستخدم: {clean_text(prompt)[:4000]}\nرد بنفس لغة المستخدم:"
            r, err = ask_ai(full, use_groq=st.session_state.use_groq)
            if r:
                save_msg("assistant", r.text)
                st.session_state.messages.append({"role": "assistant", "content": r.text})
                st.session_state.chats[st.session_state.current_chat] = st.session_state.messages
                st.session_state.wa_input = ""
                st.rerun()
            else: st.error(f"❌ {err}")

with tabs[1]:
    st.header("🎨 صمم موقع")
    idea = st.text_input("وش فكرة موقعك؟", key="site_idea")
    if st.button("صمم لي الموقع", use_container_width=True):
        with st.spinner("جالس أصمم..."):
            code, err = build_website(idea)
            if code:
                st.session_state.last_website = code
                st.session_state.last_website_title = idea[:30]
                save_website_to_db(idea[:30], code)
                st.success("تم!")
            else: st.error(err)
    if st.session_state.last_website:
        components.html(st.session_state.last_website, height=600, scrolling=True)

with tabs[2]:
    st.header("📄 حلل ملف")
    f = st.file_uploader("ارفع PDF أو صورة أو نص", type=["pdf", "png", "jpg", "jpeg", "txt"], key="tab3_file")
    q3 = st.text_input("وش تبي أسوي فيه؟", key="tab3_q")
    if f is not None and q3 and st.button("حلل", use_container_width=True):
        with st.spinner("جالس أحلل..."):
            try:
                if f.name.endswith(".pdf"):
                    reader = PyPDF2.PdfReader(f)
                    txt = "\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                    r, err = ask_ai(f"{q3}\nالنص:\n{txt[:4000]}")
                elif f.type.startswith("image"):
                    img = Image.open(f)
                    r, err = ask_ai([clean_text(q3), img])
                else:
                    txt = f.read().decode("utf-8", errors="ignore")
                    r, err = ask_ai(f"{q3}\n{txt[:4000]}")
                if r: st.write(r.text)
                else: st.error(err)
            except Exception as e: st.error(str(e))

with tabs[3]:
    st.header("🔗 حلل رابط")
    link = st.text_input("الصق الرابط:", key="link_in")
    if link and st.button("حلل الرابط", use_container_width=True):
        with st.spinner("جالس أبحث..."):
            info = search_internet(link)
            r, err = ask_ai(f"حلل هذا الرابط: {link}\nمعلومات:\n{info}\nاعطني ملخص كامل")
            if r: st.write(r.text)
            else: st.error(err)

with tabs[4]:
    st.header("🎬 سيناريو فيديو")
    topic = st.text_input("موضوع الفيديو:", key="vid_topic")
    if topic and st.button("اكتب السيناريو", use_container_width=True):
        r, err = ask_ai(f"اكتب سيناريو فيديو كامل عن: {topic}، مقدمة + مشاهد + خاتمة + هاشتاقات")
        if r: st.write(r.text)
        else: st.error(err)

with tabs[5]:
    st.header("🖼️ توليد صور")
    p = st.text_input("وصف الصورة:", key="img_prompt")
    if p and st.button("ولّد الصورة", use_container_width=True):
        with st.spinner("جالس أرسم..."):
            img, src, err = generate_image_gemini(p)
            if err: st.error(err)
            elif isinstance(img, str): st.image(img)
            elif img is not None: st.image(img)

with tabs[6]:
    st.header("🔍 بحث عميق")
    q = st.text_input("وش تبي أبحث عنه؟", key="deep_q")
    if q and st.button("ابحث بعمق", use_container_width=True):
        with st.spinner("جالس أبحث..."):
            info = search_internet(q)
            r, err = ask_ai(f"سوي تقرير عميق عن: {q}\nمعلومات:\n{info}\nتقرير كامل منظم")
            if r: st.write(r.text)
            else: st.error(err)

with tabs[7]:
    st.header("📚 NotebookLM")
    st.session_state.notebook_text = st.text_area("الصق النص هنا:", value=st.session_state.notebook_text, height=200, key="nb_text")
    qn = st.text_input("اسأل عن النص:", key="nb_q")
    if qn and st.button("اسأل", use_container_width=True):
        r, err = ask_ai(f"النص:\n{st.session_state.notebook_text[:4000]}\nالسؤال: {qn}")
        if r: st.write(r.text)
        else: st.error(err)

with tabs[8]:
    st.header("📊 مستندات")
    doc = st.text_area("النص:", key="doc_text")
    if doc and st.button("حمله", use_container_width=True):
        st.download_button("📄 تحميل", data=chat_to_html([{"role": "user", "content": doc}]), file_name="doc.html", mime="text/html")

with tabs[9]:
    st.header("🌐 ترجمة")
    t = st.text_area("النص للترجمة:", key="trans_text")
    lang = st.selectbox("إلى:", ["الانجليزية", "العربية", "الفرنسية", "التركية"], key="trans_lang")
    if t and st.button("ترجم", use_container_width=True):
        r, err = ask_ai(f"ترجم هذا النص إلى {lang}:\n{t}")
        if r: st.write(r.text)
        else: st.error(err)

with tabs[10]:
    st.header("🎥 فيديو 3D")
    vp = st.text_input("وصف الفيديو:", key="veo_prompt")
    if vp and st.button("ولّد الفيديو", use_container_width=True):
        with st.spinner("جالس أولد الفيديو..."):
            data, err = generate_video_veo(vp)
            if err:
                st.error(err)
            elif data:
                st.video(data)
