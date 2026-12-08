import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, io, time, tempfile, re
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

st.set_page_config(page_title="مساعدك الذكي - الكل في واحد", layout="wide", initial_sidebar_state="expanded")

if "theme" not in st.session_state: st.session_state.theme = "dark"
if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "rename_mode" not in st.session_state: st.session_state.rename_mode = False
if "voice_on" not in st.session_state: st.session_state.voice_on = False
if "reply_to" not in st.session_state: st.session_state.reply_to = None
if "user_info" not in st.session_state: st.session_state.user_info = {"name": "", "city": "", "goal": ""}
if "my_gpts" not in st.session_state:
    st.session_state.my_gpts = {
        "مساعد عام": "انت مساعد ذكي مثل Meta AI، رد طبيعي وبسيط بالعربية اليمنية، مثل ما ترد على صديقك",
        "كاتب محترف - مثل Claude": "انت كاتب محترف مثل Claude، اكتب نصوص طبيعية وطويلة بدون ما تبين انها ذكاء اصطناعي",
        "مبرمج - مثل Claude Code": "انت مبرمج محترف، اكتب كود نظيف واشرحه خطوة خطوة",
        "مدرس - Study Mode": "انت مدرس، لا تعطي الجواب مباشرة، علم الطالب خطوة خطوة مع اختبارات",
        "مستشار تسجيل جامعي": "انت مستشار تسجيل جامعي، ساعد الطالب يختار تخصص وجامعة",
        "باحث عميق": "انت باحث عميق، سوي تقرير كامل مع مصادر وجداول وخلاصة",
    }
if "active_gpt" not in st.session_state: st.session_state.active_gpt = "مساعد عام"
if "notebook_text" not in st.session_state: st.session_state.notebook_text = ""

if st.session_state.theme == "dark":
    bg, sidebar_bg, bubble_ai, text_color = "linear-gradient(180deg,#0f1226 0%,#131a2a 50%,#0b141a 100%)", "#171717", "#1e1f20", "#f1f3f4"
else:
    bg, sidebar_bg, bubble_ai, text_color = "#ffffff", "#f0f4f9", "#f0f4f9", "#1f1f1f"

st.markdown(f"""
<style>
.stApp {{ background: {bg} !important; color: {text_color} !important; }}
[data-testid='stSidebar'] {{ background: {sidebar_bg} !important; }}
.top-header {{ background: linear-gradient(90deg,#4285f4,#9b72cb,#d96570); -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-size: 32px; font-weight: 800; text-align: center; }}
.sub-header {{ text-align: center; color: #888; font-size: 14px; margin-bottom: 16px; }}
.bubble-user {{ background: linear-gradient(135deg,#4285f4,#9b72cb) !important; color: white; padding: 12px 16px; border-radius: 20px 20px 4px 20px; margin: 8px 0 8px auto; max-width: 80%; width: fit-content; margin-left: auto; text-align: right; direction: rtl; white-space: pre-wrap; }}
.bubble-ai {{ background: {bubble_ai} !important; color: {text_color}; padding: 12px 16px; border-radius: 20px 20px 20px 4px; margin: 8px auto 8px 0; max-width: 88%; width: fit-content; text-align: right; direction: rtl; white-space: pre-wrap; border: 1px solid #3c4043; line-height: 1.7; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 8px; background: #1e1f20; padding: 6px; border-radius: 16px; }}
.stTabs [data-baseweb="tab"] {{ color: #bdc1c6; border-radius: 12px; font-weight: 600; }}
.stTabs [aria-selected="true"] {{ background: white !important; color: black !important; }}
.stButton button {{ border-radius: 14px !important; font-weight: 700 !important; }}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="top-header">✨ مساعدك الذكي</div><div class="sub-header">ChatGPT + Claude + Gemini — في تطبيق واحد</div>', unsafe_allow_html=True)

c_theme, c1, c2, c3, c4 = st.columns([1,1,1,1,1])
with c_theme:
    if st.button("🌙 ليلي / ☀️ نهاري", use_container_width=True):
        st.session_state.theme = "light" if st.session_state.theme=="dark" else "dark"; st.rerun()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
user_id = "amjad_main"

mode = st.selectbox("وش تبي أساعدك فيه؟", ["أي شي - مساعد عام","مساعد مخصص GPT","برمجة","أمن سيبراني دفاعي وحماية المواقع","دراسة","محاسبة","اخبار العالم","تعليم كيفية صنع المواقع","اجمع كل ميزات الذكاء الاصطناعي"])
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
def show_bubble(role, content):
    import html as h
    cls = "bubble-user" if role=="user" else "bubble-ai"
    icon = "" if role=="user" else "🤖 "
    st.markdown(f'<div class="{cls}">{icon}{h.escape(content)}</div>', unsafe_allow_html=True)
def build_website(idea):
    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"فكرة: {idea}. اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب. أرجع: ---HTML--- [كود]")
    txt = r.text; html_code = txt.split("---HTML---",1)[1] if "---HTML---" in txt else txt
    return html_code.replace("```html","").replace("```","").strip()
def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(q, max_results=8))
            return "\n".join([r["title"]+": "+r["body"]+" - "+r["href"] for r in results])
    except: return ""

if not st.session_state.messages: st.session_state.messages = load_chat()

col1, col2, col3, col4 = st.columns(4)
with col1:
    if st.button("💻 اكتب لي موقع", use_container_width=True): st.session_state.messages.append({"role":"user","content":"اكتب لي موقع تسجيل جامعي"})
with col2:
    if st.button("📚 اشرح لي درس", use_container_width=True): st.session_state.messages.append({"role":"user","content":"اشرح لي درس"})
with col3:
    if st.button("🖼️ ولد لي صورة", use_container_width=True): st.info("روح تبويب توليد صور")
with col4:
    if st.button("🔍 ابحث بعمق", use_container_width=True): st.info("روح تبويب بحث عميق")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs(["💬 دردشة","🎨 صمم موقع","📄 حلل ملف","🔗 حلل رابط","🎬 سيناريو فيديو","🖼️ توليد صور","🔍 بحث عميق","📚 NotebookLM","📊 جداول ومستندات - Claude"])

with tab1:
    for idx, msg in enumerate(st.session_state.messages):
        show_bubble(msg["role"], msg["content"])
        if st.button("رد", key=f"reply_{idx}"):
            st.session_state.reply_to = {"text": msg["content"][:300], "role": msg["role"]}; st.rerun()
    if st.session_state.reply_to:
        st.info(f"ترد على: {st.session_state.reply_to['text'][:150]}")
        if st.button("الغاء الرد"): st.session_state.reply_to=None; st.rerun()
    if q := st.chat_input("مراسلة..."):
        extra = search_internet(q) if mode=="اخبار العالم" else ""
        st.session_state.messages.append({"role":"user","content":q}); save_msg("user", q)
        gpt_text = st.session_state.my_gpts.get(st.session_state.active_gpt, "مساعد عام")
        r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"انت {gpt_text}. معلومات: {st.session_state.user_info}. الوضع: {mode}. أجب بالعربية مرتب. انترنت: {extra}. سؤال: {q}")
        st.session_state.messages.append({"role":"assistant","content":r.text}); save_msg("assistant", r.text); show_bubble("assistant", r.text)
        if st.session_state.voice_on:
            try:
                from gtts import gTTS
                tts = gTTS(text=r.text[:500], lang="ar"); buf=io.BytesIO(); tts.write_to_fp(buf); buf.seek(0); st.audio(buf, format="audio/mp3")
            except: pass

with tab2:
    st.header("🎨 صمم موقع - Artifact")
    cam = st.camera_input("صور بالكاميرا")
    up_img = st.file_uploader("أو ارفع صورة", type=["png","jpg","jpeg"], key="web_img")
    idea = st.text_area("وش فكرتك؟", placeholder="مثال: موقع تسجيل جامعي", key="web_idea")
    if st.button("اصنع لي الموقع الحين", use_container_width=True):
        file_img = Image.open(cam) if cam is not None else (Image.open(up_img) if up_img is not None else None)
        if file_img is not None:
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اصنع موقع HTML كامل بنفس تصميم هذي الصورة. أرجع: ---HTML--- [كود]", file_img])
            html_code = r.text.split("---HTML---",1)[1].replace("```html","").replace("```","").strip() if "---HTML---" in r.text else r.text
            components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
        elif idea.strip():
            html_code = build_website(idea); components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
        else: st.warning("ارفع صورة أو اكتب فكرتك")

with tab3:
    st.header("📄 حلل ملف")
    uploaded = st.file_uploader("ارفع ملف", type=["pdf","png","jpg","jpeg","txt","mp4","mov","webm","mp3","wav"], key="file_up")
    voice_msg = st.audio_input("أو سجل صوتك")
    if uploaded is not None: st.write("تم رفع: "+uploaded.name)
    if st.button("حلل الملف / الصوت", use_container_width=True):
        with st.spinner("جالس أحلل..."):
            if voice_msg is not None:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp: tmp.write(voice_msg.getvalue()); path=tmp.name
                aud = client.files.upload(file=path)
                while aud.state.name=="PROCESSING": time.sleep(2); aud=client.files.get(name=aud.name)
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["فرغ هذا الصوت نصيا بالعربي", aud]); st.write(r.text)
            elif uploaded is not None:
                if uploaded.name.endswith(".pdf"):
                    reader = PyPDF2.PdfReader(uploaded); text="\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"لخص هذا النص بالعربي:\n{text[:8000]}"); st.write(r.text)
                elif uploaded.type.startswith("image"):
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اشرح هذي الصورة بالعربي", Image.open(uploaded)]); st.write(r.text)
                else:
                    text = uploaded.read().decode("utf-8", errors="ignore")[:8000]
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"لخص هذا النص:\n{text}"); st.write(r.text)
            else: st.warning("ارفع ملف أو سجل صوت أولا")

with tab4:
    st.header("🔗 حلل رابط")
    link_input = st.text_input("الصق الرابط:", placeholder="https://example.com")
    link_q = st.selectbox("وش تبي؟", ["كيف أحمي موقعي - حماية دفاعية", "اشرح لي كيف صمموا هذا الموقع", "صمم لي موقع مثله بالضبط", "اشرح + صمم مثله"])
    if st.button("حلل الرابط الحين", use_container_width=True):
        if link_input.strip():
            info = search_internet(link_input)
            if "صمم" in link_q:
                html_code = build_website(f"صمم موقع مثل: {link_input} معلومات: {info}"); components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="like-link.html", mime="text/html")
            else:
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"اشرح باليمنية كيف صمموا هذا الرابط وكيف أحمي موقعي: {link_input} معلومات: {info}"); st.write(r.text)
        else: st.warning("الصق الرابط أولا")

with tab5:
    st.header("🎬 سيناريو فيديو")
    vp = st.text_area("وش فكرة الفيديو؟", key="video_prompt")
    if st.button("اصنع السيناريو", use_container_width=True):
        if vp.strip():
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"اصنع سيناريو فيديو كامل لفكرة: {vp}. قسمه: العنوان، المشاهد، النص، الموسيقى، الهاشتاقات"); st.write(r.text)
        else: st.warning("اكتب فكرة الفيديو")

with tab6:
    st.header("🖼️ توليد صور - مثل ChatGPT")
    img_prompt = st.text_input("اوصف الصورة:", placeholder="مثال: شاب يمني في تعز وقت الغروب")
    if st.button("ولد الصورة", use_container_width=True):
        if img_prompt.strip():
            with st.spinner("جالس أولد الصورة..."):
                try:
                    r = client.models.generate_content(model="gemini-2.5-flash-image", contents=f"Generate image: {img_prompt}, high quality")
                    for part in r.candidates[0].content.parts:
                        if part.inline_data is not None:
                            img = Image.open(io.BytesIO(part.inline_data.data)); st.image(img); st.success("تم!")
                except Exception as e: st.error(f"جرب مرة ثانية: {e}")
        else: st.warning("اكتب وصف الصورة")

with tab7:
    st.header("🔍 بحث عميق - مثل Gemini")
    deep_q = st.text_input("وش تبي أبحث عنه بعمق؟", placeholder="مثال: أفضل جامعات اليمن للتسجيل 2026")
    if st.button("ابحث بعمق", use_container_width=True):
        if deep_q.strip():
            with st.spinner("جالس أبحث في مصادر كثيرة..."):
                info = search_internet(deep_q)
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"سوي تقرير بحث عميق كامل عن: {deep_q}. استخدم هذي المصادر: {info}. قسمه: مقدمة، مقارنة، جداول، خلاصة، مصادر"); st.write(r.text)
        else: st.warning("اكتب موضوع البحث")

with tab8:
    st.header("📚 NotebookLM - ذاكر من ملفاتك فقط")
    nb_file = st.file_uploader("ارفع ملفك", type=["pdf","txt"], key="nb")
    if nb_file is not None:
        if nb_file.name.endswith(".pdf"):
            reader = PyPDF2.PdfReader(nb_file); st.session_state.notebook_text = "\n".join([p.extract_text() or "" for p in reader.pages[:10]])
        else: st.session_state.notebook_text = nb_file.read().decode("utf-8", errors="ignore")[:10000]
        st.success("تم حفظ ملفك")
    nb_q = st.text_input("اسأل من ملفك:")
    if st.button("اسأل من ملفي"):
        if st.session_state.notebook_text and nb_q.strip():
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"جاوب فقط من هذا النص، ولا تجيب من برا: {st.session_state.notebook_text[:8000]}. سؤال: {nb_q}"); st.write(r.text)
        else: st.warning("ارفع ملف واكتب سؤال")

with tab9:
    st.header("📊 مستندات وجداول - مثل Claude")
    doc_q = st.text_area("وش تبي أسوي لك؟", placeholder="مثال: سوي لي جدول مصاريف شهري + عرض تقديمي لتسجيل جامعي")
    doc_type = st.selectbox("نوع الملف", ["مستند Word", "عرض تقديمي", "جدول Excel", "تقرير PDF"])
    if st.button("اصنع المستند", use_container_width=True):
        if doc_q.strip():
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=f"اصنع {doc_type} كامل عن: {doc_q}. اكتبه بتنسيق واضح مع عناوين وجداول ونقاط")
            st.write(r.text)
            st.download_button("📥 تحميل المستند", r.text, file_name="doc.txt")
        else: st.warning("اكتب وش تبي")

with st.sidebar:
    st.markdown("### 🤖 مساعديني - GPTs / Gems")
    st.session_state.active_gpt = st.selectbox("اختار مساعدك", list(st.session_state.my_gpts.keys()))
    st.info(st.session_state.my_gpts[st.session_state.active_gpt])
    new_gpt_name = st.text_input("اسم مساعد جديد")
    new_gpt_prompt = st.text_area("وش يسوي؟")
    if st.button("➕ اصنع مساعد جديد"):
        if new_gpt_name.strip() and new_gpt_prompt.strip():
            st.session_state.my_gpts[new_gpt_name.strip()] = new_gpt_prompt.strip(); st.success("تم"); st.rerun()
    st.markdown("### 🧠 ذاكرتي عنك - Memory")
    st.session_state.user_info["name"] = st.text_input("اسمك", value=st.session_state.user_info["name"])
    st.session_state.user_info["city"] = st.text_input("مدينتك", value=st.session_state.user_info["city"])
    st.session_state.user_info["goal"] = st.text_input("هدفك", value=st.session_state.user_info["goal"])
    if st.button("📥 تصدير المحادثة"):
        txt = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages])
        st.download_button("تحميل", txt, file_name="chat.txt")
    if st.button("محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = "chat_" + str(uuid.uuid4())[:8]; st.session_state.messages=[]; st.session_state.reply_to=None; st.rerun()
    if st.button("مسح المحادثة", use_container_width=True):
        supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute(); st.session_state.messages=[]; st.rerun()
    st.markdown("### تسمية المحادثة")
    titles = get_titles(); current_title = titles.get(st.session_state.conversation_id, "")
    if st.button("تغيير الاسم", use_container_width=True): st.session_state.rename_mode = True
    if st.session_state.rename_mode:
        new_name = st.text_input("اكتب الاسم الجديد:", value=current_title)
        if st.button("حفظ الاسم", use_container_width=True):
            if new_name.strip(): save_title(st.session_state.conversation_id, new_name.strip()); st.session_state.rename_mode=False; st.rerun()
    st.markdown("### محادثاتي القديمة")
    search_q = st.text_input("ابحث في محادثاتك...")
    try:
        all_chats = supabase.table("chats").select("conversation_id, role, content").eq("user_id", user_id).order("id").execute().data
        seen={}; contents={}
        for c in all_chats:
            cid=c.get("conversation_id") or "chat_1"; contents[cid]=contents.get(cid,"")+" "+c["content"]
            if cid not in seen and c["role"]=="user": seen[cid]=c["content"][:25]
        for cid, first_msg in seen.items():
            display = get_titles().get(cid, first_msg)
            if search_q.strip() and search_q.lower() not in contents[cid].lower(): continue
            if st.button(first_msg, key="chat_"+cid, use_container_width=True):
                st.session_state.conversation_id=cid; st.session_state.messages=load_chat(); st.rerun()
    except: st.write("خطأ")
