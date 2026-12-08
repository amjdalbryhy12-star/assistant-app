import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, io, time, tempfile, urllib.request, re
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

st.set_page_config(page_title="مساعدك الذكي", layout="wide")
st.markdown("<style>.stApp{background-color:#0b141a !important;color:white;} [data-testid='stSidebar']{background-color:#111b21;} .bubble-user{background-color:#005c4b;color:white;padding:10px 14px;border-radius:14px 14px 2px 14px;margin:6px 0 6px auto;max-width:85%;width:fit-content;margin-left:auto;text-align:right;direction:rtl;white-space:pre-wrap;} .bubble-ai{background-color:#202c33;color:#e9edef;padding:10px 14px;border-radius:14px 14px 14px 2px;margin:6px auto 6px 0;max-width:90%;width:fit-content;text-align:right;direction:rtl;white-space:pre-wrap;} .reply-box{background-color:#233138;border-right:4px solid #00a884;padding:8px 12px;border-radius:8px;margin-bottom:8px;color:white;text-align:right;direction:rtl;}</style>", unsafe_allow_html=True)

st.title("✨ مساعدك الذكي - مرتب")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
user_id = "amjad_main"

if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "rename_mode" not in st.session_state: st.session_state.rename_mode = False
if "voice_on" not in st.session_state: st.session_state.voice_on = False
if "reply_to" not in st.session_state: st.session_state.reply_to = None
if "user_info" not in st.session_state: st.session_state.user_info = {"name": "", "city": "تعز", "goal": "موقع تسجيل جامعي"}
if "my_gpts" not in st.session_state:
    st.session_state.my_gpts = {
        "مستشار تسجيل جامعي": "انت مستشار تسجيل جامعي في تعز، ساعد الطالب يختار تخصص ومعدل وجامعة",
        "مبرمج تطبيقات": "انت مبرمج محترف، اكتب كود نظيف واشرحه خطوة خطوة",
        "كاتب سيناريو فيديو": "انت كاتب سيناريو، قسم الفيديو مشاهد + نص + موسيقى + هاشتاقات",
        "مدرس": "انت مدرس يشرح ببساطة باللهجة اليمنية مع أمثلة",
    }
if "active_gpt" not in st.session_state: st.session_state.active_gpt = "مستشار تسجيل جامعي"

mode = st.selectbox("وش تبي أساعدك فيه؟", ["أي شي - مساعد عام","مساعد مخصص GPT","سيناريو فيديو","برمجة","أمن سيبراني دفاعي وحماية المواقع","دراسة","محاسبة","أمن سيبراني للمبتدئين - دفاعي","متداول محترف مع تحليل الصفقات","اخبار العالم","تعليم كيفية صنع المواقع","اجمع كل ميزات الذكاء الاصطناعي"])
st.checkbox("تشغيل الرد الصوتي", value=st.session_state.voice_on, key="voice_on")

def load_chat():
    res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").execute()
    return [{"role": r["role"], "content": r["content"]} for r in res.data]
def save_msg(role, content):
    supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": content}).execute()
def get_titles():
    try:
        res = supabase.table("chat_titles").select("*").eq("user_id", user_id).execute()
        return {r["conversation_id"]: r["title"] for r in res.data}
    except: return {}
def save_title(cid, title):
    try: supabase.table("chat_titles").upsert({"user_id": user_id, "conversation_id": cid, "title": title}).execute()
    except: pass
def show_bubble(role, content, reply_to=None, reply_role=None):
    import html as h
    cls = "bubble-user" if role=="user" else "bubble-ai"
    reply_html = ""
    if reply_to:
        who = "المساعد" if reply_role=="assistant" else "أنت"
        reply_html = f'<div style="background:#2a3942;padding:6px;border-radius:8px;margin-bottom:6px;font-size:13px;">ترد على {h.escape(who)}: {h.escape(reply_to[:120])}</div>'
    st.markdown(f'<div class="{cls}">{reply_html}{h.escape(content)}</div>', unsafe_allow_html=True)
def build_website(idea):
    with st.spinner("جالس أبني لك الموقع..."):
        r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"فكرة المستخدم: {idea} . اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب مع الجوال. أرجع: ---HTML--- [كود HTML كامل]")
        txt = r.text
        improve, html_code = txt.split("---HTML---",1) if "---HTML---" in txt else (txt, "")
        return improve, html_code.replace("```html","").replace("```","").strip()
def fetch_link_info(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as res:
            html = res.read().decode("utf-8", errors="ignore")[:15000]
        m = re.search(r"<title>(.*?)</title>", html, re.I|re.S)
        return f"عنوان الموقع: {m.group(1).strip() if m else url} جزء من الكود: {html[:3000]}"
    except: return f"الرابط: {url}"
def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(q, max_results=5))
            return "\n".join([r["title"]+": "+r["body"] for r in results])
    except: return ""

if not st.session_state.messages:
    st.session_state.messages = load_chat()

tab1, tab2, tab3, tab4, tab5 = st.tabs(["💬 دردشة","🎨 صمم موقع","📄 حلل ملف","🔗 حلل رابط","🎬 سيناريو فيديو"])

with tab1:
    for idx, msg in enumerate(st.session_state.messages):
        show_bubble(msg["role"], msg["content"], reply_to=msg.get("reply_to"), reply_role=msg.get("reply_role"))
        if st.button("رد", key=f"reply_{idx}"):
            st.session_state.reply_to = {"text": msg["content"][:300], "role": msg["role"]}
            st.rerun()
    if st.session_state.reply_to:
        st.markdown(f'<div class="reply-box">ترد على: {st.session_state.reply_to["text"][:150]}</div>', unsafe_allow_html=True)
        if st.button("الغاء الرد"):
            st.session_state.reply_to = None
            st.rerun()
    if q := st.chat_input("مراسلة..."):
        extra = ""
        if mode == "اخبار العالم":
            extra = search_internet(q)
        st.session_state.messages.append({"role":"user","content":q})
        save_msg("user", q)
        show_bubble("user", q)
        gpt_text = st.session_state.my_gpts.get(st.session_state.active_gpt, "مساعد عام")
        r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"انت {gpt_text}. معلومات عن المستخدم: {st.session_state.user_info}. الوضع: {mode}. أجب بالعربية مرتب. معلومات من الانترنت: {extra}. سؤال: {q}")
        st.session_state.messages.append({"role":"assistant","content":r.text})
        save_msg("assistant", r.text)
        show_bubble("assistant", r.text)
        if st.session_state.voice_on:
            try:
                from gtts import gTTS
                tts = gTTS(text=r.text[:500], lang="ar")
                buf = io.BytesIO(); tts.write_to_fp(buf); buf.seek(0)
                st.audio(buf, format="audio/mp3")
            except: pass

with tab2:
    st.header("🎨 صمم موقع")
    col1, col2 = st.columns(2)
    with col1:
        st.write("صور بالكاميرا")
        cam = st.camera_input("كاميرا", label_visibility="collapsed")
    with col2:
        st.write("أو ارفع صورة")
        up_img = st.file_uploader("ارفع صورة", type=["png","jpg","jpeg"], key="web_img")
    idea = st.text_area("وش فكرتك للموقع؟", placeholder="مثال: موقع تسجيل جامعي", key="web_idea")
    file_img = None
    if cam is not None:
        file_img = Image.open(cam); st.image(file_img, width=300)
    elif up_img is not None:
        file_img = Image.open(up_img); st.image(file_img, width=300)
    if st.button("اصنع لي الموقع الحين", use_container_width=True):
        if file_img is not None:
            with st.spinner("جالس أصمم مثل الصورة..."):
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اصنع موقع HTML كامل بنفس تصميم هذي الصورة. أرجع: ---HTML--- [كود HTML كامل]", file_img])
                txt = r.text
                html_code = txt.split("---HTML---",1)[1] if "---HTML---" in txt else txt
                html_code = html_code.replace("```html","").replace("```","").strip()
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
        elif idea.strip():
            improve, html_code = build_website(idea)
            st.markdown(improve)
            if html_code:
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
        else: st.warning("ارفع صورة اوفديو أو اكتب فكرتك")

with tab3:
    st.header("📄 حلل ملف")
    uploaded = st.file_uploader("ارفع ملف", type=["pdf","png","jpg","jpeg","txt","mp4","mov","webm","mp3","wav"], key="file_up")
    voice_msg = st.audio_input("أو سجل صوتك هنا")
    if voice_msg is not None:
        st.audio(voice_msg)
    if uploaded is not None:
        st.write("تم رفع: " + uploaded.name)
        if uploaded.type.startswith("image"): st.image(Image.open(uploaded), width=300)
        elif uploaded.name.lower().endswith((".mp4","mov","webm")): st.video(uploaded)
        elif uploaded.name.lower().endswith((".mp3","wav")): st.audio(uploaded)
    if st.button("حلل الملف / الصوت", use_container_width=True):
        with st.spinner("جالس أحلل..."):
            if voice_msg is not None:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                    tmp.write(voice_msg.getvalue()); path = tmp.name
                aud = client.files.upload(file=path)
                while aud.state.name == "PROCESSING":
                    time.sleep(2); aud = client.files.get(name=aud.name)
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["فرغ هذا الصوت نصيا بالعربي", aud])
                st.write(r.text)
            elif uploaded is not None:
                if uploaded.name.endswith(".pdf"):
                    reader = PyPDF2.PdfReader(uploaded)
                    text = "\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"لخص هذا النص بالعربي:\n{text[:8000]}")
                    st.write(r.text)
                elif uploaded.type.startswith("image"):
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اشرح هذي الصورة بالعربي", Image.open(uploaded)])
                    st.write(r.text)
                elif uploaded.name.lower().endswith((".mp3","wav")):
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                        tmp.write(uploaded.getvalue()); path = tmp.name
                    aud = client.files.upload(file=path)
                    while aud.state.name == "PROCESSING":
                        time.sleep(2); aud = client.files.get(name=aud.name)
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["فرغ هذا الصوت نصيا بالعربي", aud])
                    st.write(r.text)
                elif uploaded.name.lower().endswith((".mp4","mov","webm")):
                    st.info("الفيديو تم رفعه، اكتب في الدردشة وش تبي أحلل فيه")
                else:
                    text = uploaded.read().decode("utf-8", errors="ignore")[:8000]
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"لخص هذا النص:\n{text}")
                    st.write(r.text)
            else: st.warning("ارفع ملف أو سجل صوت أولا")

with tab4:
    st.header("🔗 حلل رابط")
    link_input = st.text_input("الصق الرابط هنا:", placeholder="https://example.com")
    link_q = st.selectbox("وش تبي؟", ["كيف أحمي موقعي من الاختراق - حماية دفاعية", "اشرح لي كيف صمموا هذا الموقع", "صمم لي موقع مثله بالضبط", "اشرح + صمم مثله"])
    if st.button("حلل الرابط الحين", use_container_width=True):
        if link_input.strip():
            info = fetch_link_info(link_input)
            if "صمم" in link_q:
                improve, html_code = build_website(f"صمم موقع مثل هذا الرابط: {link_input} معلومات: {info}")
                st.markdown(improve)
                if html_code:
                    components.html(html_code, height=600, scrolling=True)
                    st.download_button("حمل الموقع", data=html_code, file_name="like-link.html", mime="text/html")
            else:
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"اشرح باللهجة اليمنية كيف صمموا هذا الرابط وكيف أحمي موقعي: {link_input} معلومات: {info}")
                st.write(r.text)
        else: st.warning("الصق الرابط أولا")

with tab5:
    st.header("🎬 سيناريو فيديو")
    st.write("اكتب فكرة الفيديو، وبعطيك سيناريو جاهز لـ CapCut")
    vp = st.text_area("وش فكرة الفيديو؟", key="video_prompt")
    if st.button("اصنع السيناريو", use_container_width=True):
        if vp.strip():
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"اصنع سيناريو فيديو كامل لفكرة: {vp}. قسمه: العنوان، المشاهد، النص، الموسيقى، الهاشتاقات")
            st.write(r.text)
        else: st.warning("اكتب فكرة الفيديو")

with st.sidebar:
    st.markdown("### 🤖 مساعديني المخصصين - GPTs")
    st.session_state.active_gpt = st.selectbox("اختار مساعدك", list(st.session_state.my_gpts.keys()))
    st.info(st.session_state.my_gpts[st.session_state.active_gpt])
    new_gpt_name = st.text_input("اسم مساعد جديد")
    new_gpt_prompt = st.text_area("وش يسوي هذا المساعد؟", placeholder="مثال: مساعد يرتب واجباتي")
    if st.button("➕ اصنع مساعد جديد"):
        if new_gpt_name.strip() and new_gpt_prompt.strip():
            st.session_state.my_gpts[new_gpt_name.strip()] = new_gpt_prompt.strip()
            st.success("تم صنع المساعد")
            st.rerun()
    st.markdown("### 🧠 ذاكرتي عنك")
    st.session_state.user_info["name"] = st.text_input("اسمك", value=st.session_state.user_info["name"])
    st.session_state.user_info["city"] = st.text_input("مدينتك", value=st.session_state.user_info["city"])
    st.session_state.user_info["goal"] = st.text_input("هدفك", value=st.session_state.user_info["goal"])
    st.markdown("### ⚡ التوازن")
    speed_mode = st.selectbox("الوضع", ["سريع - مهام يومية", "قوي - برمجة ونصوص طويلة", "متوازن"])
    if st.button("📥 تصدير المحادثة"):
        txt = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages])
        st.download_button("تحميل", txt, file_name="chat.txt")
    if st.button("محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = "chat_" + str(uuid.uuid4())[:8]
        st.session_state.messages = []; st.session_state.reply_to = None; st.rerun()
    if st.button("مسح المحادثة", use_container_width=True):
        supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute()
        st.session_state.messages = []; st.rerun()
    st.markdown("---")
    st.markdown("### تسمية المحادثة")
    titles = get_titles()
    current_title = titles.get(st.session_state.conversation_id, "")
    if st.button("تغيير الاسم", use_container_width=True): st.session_state.rename_mode = True
    if st.session_state.rename_mode:
        new_name = st.text_input("اكتب الاسم الجديد:", value=current_title)
        if st.button("حفظ الاسم", use_container_width=True):
            if new_name.strip():
                save_title(st.session_state.conversation_id, new_name.strip()); st.session_state.rename_mode = False; st.rerun()
    st.markdown("---")
    st.markdown("### محادثاتي القديمة")
    search_q = st.text_input("ابحث في محادثاتك...", placeholder="اكتب كلمة...")
    try:
        all_chats = supabase.table("chats").select("conversation_id, role, content").eq("user_id", user_id).order("id").execute().data
        seen = {}; contents = {}
        for c in all_chats:
            cid = c.get("conversation_id") or "chat_1"
            contents[cid] = contents.get(cid,"") + " " + c["content"]
            if cid not in seen and c["role"]=="user": seen[cid] = c["content"][:25]
        for cid, first_msg in seen.items():
            display = titles.get(cid, first_msg)
            if search_q.strip() and search_q.lower() not in contents[cid].lower() and search_q.lower() not in display.lower(): continue
            label = first_msg if cid != st.session_state.conversation_id else "حاليا: " + first_msg
            if st.button(label, key="chat_"+cid, use_container_width=True):
                st.session_state.conversation_id = cid; st.session_state.messages = load_chat(); st.rerun()
    except: st.write("خطأ")
