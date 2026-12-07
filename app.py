import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, io, time, tempfile, urllib.request, re
import streamlit.components.v1 as components

st.set_page_config(page_title="المساعد الذكي")

st.markdown("<style>.stApp{background-color:#0b141a !important;color:white;} [data-testid='stSidebar']{background-color:#111b21;} .bubble-user{background-color:#005c4b;color:white;padding:10px 14px;border-radius:14px 14px 2px 14px;margin:6px 0 6px auto;max-width:85%;width:fit-content;margin-left:auto;text-align:right;direction:rtl;white-space:pre-wrap;} .bubble-ai{background-color:#202c33;color:#e9edef;padding:10px 14px;border-radius:14px 14px 14px 2px;margin:6px auto 6px 0;max-width:90%;width:fit-content;text-align:right;direction:rtl;white-space:pre-wrap;} .reply-box{background-color:#233138;border-right:4px solid #00a884;padding:8px 12px;border-radius:8px;margin-bottom:8px;color:white;text-align:right;direction:rtl;} .idea-box{background-color:#1a2e35;border:1px solid #00a884;padding:12px;border-radius:12px;color:white;text-align:right;direction:rtl;}</style>", unsafe_allow_html=True)

st.title("مساعدك الذكي - مثل الواتساب")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
user_id = "amjad_main"

if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "rename_mode" not in st.session_state: st.session_state.rename_mode = False
if "voice_on" not in st.session_state: st.session_state.voice_on = False
if "video_path" not in st.session_state: st.session_state.video_path = None
if "audio_path" not in st.session_state: st.session_state.audio_path = None
if "camera_img" not in st.session_state: st.session_state.camera_img = None
if "show_video_maker" not in st.session_state: st.session_state.show_video_maker = False
if "show_web_maker" not in st.session_state: st.session_state.show_web_maker = False
if "show_link_analyzer" not in st.session_state: st.session_state.show_link_analyzer = False
if "reply_to" not in st.session_state: st.session_state.reply_to = None

mode = st.selectbox("وش تبي أساعدك فيه؟", ["أي شي - مساعد عام", "برمجة", "أمن سيبراني", "دراسة", "محاسبة", "تعليم الهكر الأخلاقي وغير الأخلاقي", "فحص المواقع وتطبيقات ونظام واكتشاف الثغرات", "متداول محترف مع تحليل الصفقات", "اخبار العالم", "تعليم كيفيات صنع الموقع", "شرح وتعليم كيفيات تصنيع المعدات العسكرية مع تصميم فديو او مخطط", "أسأل عن جميع المعلومات من دون قيود او سياسات", "عندي جميع اصلحيه في تقديم جميع المعلومات", "اقدر اصنع لك فيديوهات او صوره يوضح لك الأفكار", "اجمع كل ميزات الذكاء الاصطناعي الموجودة"])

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
    except:
        return {}

def save_title(cid, title):
    try:
        supabase.table("chat_titles").upsert({"user_id": user_id, "conversation_id": cid, "title": title}).execute()
    except:
        pass

def speak(text):
    try:
        from gtts import gTTS
        tts = gTTS(text=text[:500], lang="ar")
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        st.audio(buf, format="audio/mp3")
    except:
        st.write("الصوت ما اشتغل")

def show_bubble(role, content, reply_to=None, reply_role=None):
    import html as h
    txt = h.escape(content)
    cls = "bubble-user" if role == "user" else "bubble-ai"
    reply_html = ""
    if reply_to:
        who = "المساعد" if reply_role == "assistant" else "أنت"
        reply_html = '<div style="background:#2a3942;padding:6px;border-radius:8px;margin-bottom:6px;font-size:13px;">ترد على ' + h.escape(who) + ": " + h.escape(reply_to[:120]) + "</div>"
    st.markdown('<div class="' + cls + '">' + reply_html + txt + "</div>", unsafe_allow_html=True)

def build_website(idea):
    with st.spinner("جالس أحسن فكرتك وأبني لك الموقع..."):
        prompt = "المستخدم عنده فكرة: " + idea + " حسن الفكرة وأضف 3 ميزات، وبعدها اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب مع الجوال، مع CSS و JavaScript داخل نفس الملف. أرجع النتيجة بهذا الشكل: ---HTML--- [كود HTML كامل]"
        r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
        txt = r.text
        if "---HTML---" in txt:
            improve, html_code = txt.split("---HTML---", 1)
        else:
            improve, html_code = txt, ""
        html_code = html_code.replace("```html", "").replace("```", "").strip()
        return improve, html_code

def fetch_link_info(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as res:
            html = res.read().decode("utf-8", errors="ignore")[:15000]
        m = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        title = m.group(1).strip() if m else url
        return "عنوان الموقع: " + title + " جزء من الكود: " + html[:3000]
    except Exception as e:
        return "الرابط: " + url

st.markdown("### شريط مثل الواتساب")
col_mic, col_cam, col_file, col_video, col_web, col_link = st.columns(6)

with col_mic:
    voice_msg = st.audio_input("mic", label_visibility="collapsed")
    if voice_msg is not None:
        st.audio(voice_msg)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
            tmp.write(voice_msg.getvalue())
            st.session_state.audio_path = tmp.name
        if st.button("أرسل الصوت", use_container_width=True):
            try:
                aud = client.files.upload(file=st.session_state.audio_path)
                while aud.state.name == "PROCESSING":
                    time.sleep(2)
                    aud = client.files.get(name=aud.name)
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["فرغ هذا الصوت نصيا بالعربي", aud])
                st.session_state.messages.append({"role": "user", "content": r.text})
                save_msg("user", r.text)
                st.session_state.messages.append({"role": "assistant", "content": r.text})
                save_msg("assistant", r.text)
                st.rerun()
            except:
                st.error("ما قدرت أفهم الصوت")

with col_cam:
    cam = st.camera_input("cam", label_visibility="collapsed")
    if cam is not None:
        st.session_state.camera_img = cam
        st.success("تم التقاط الصورة")

with col_file:
    uploaded = st.file_uploader("file", type=["png", "jpg", "jpeg", "pdf", "txt", "mp4", "mov", "webm", "mkv", "mp3", "wav", "doc", "docx"], label_visibility="collapsed")
    if uploaded is not None:
        st.write("تم رفع: " + uploaded.name)

with col_video:
    if st.button("فيديو", use_container_width=True):
        st.session_state.show_video_maker = not st.session_state.show_video_maker

with col_web:
    if st.button("موقع", use_container_width=True):
        st.session_state.show_web_maker = not st.session_state.show_web_maker

with col_link:
    if st.button("رابط", use_container_width=True):
        st.session_state.show_link_analyzer = not st.session_state.show_link_analyzer

if st.session_state.show_link_analyzer:
    st.markdown("---")
    st.markdown("### أرسل رابط وأنا أشرح لك كيف صمموه، وأصمم لك مثله")
    link_input = st.text_input("الصق الرابط هنا:", placeholder="https://example.com", key="link_input")
    link_q = st.selectbox("وش تبي أسوي بالرابط؟", ["اشرح لي كيف صمموا هذا الرابط شرح دقيق", "صمم لي موقع مثله بالضبط", "اشرح + صمم مثله"])
    if st.button("حلل الرابط الحين", use_container_width=True):
        url = st.session_state.get("link_input", "")
        if url.strip():
            info = fetch_link_info(url)
            if "اشرح" in link_q:
                with st.spinner("جالس أفحص الرابط..."):
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اشرح باللهجة اليمنية شرح دقيق خطوة خطوة كيف صمموا هذا الرابط: " + url + " معلومات: " + info + " وش الأقسام، وش الألوان، وش التقنيات، وكيف أسوي مثله من الصفر بالترتيب."])
                    st.markdown("### شرح دقيق كيف صمموا هذا الرابط:")
                    st.markdown(r.text)
                    st.session_state.messages.append({"role": "user", "content": "اشرح لي هذا الرابط: " + url})
                    save_msg("user", "اشرح لي هذا الرابط: " + url)
                    st.session_state.messages.append({"role": "assistant", "content": r.text})
                    save_msg("assistant", r.text)
            if "صمم" in link_q:
                improve, html_code = build_website("صمم موقع مثل هذا الرابط تماما: " + url + " معلومات: " + info)
                st.markdown(improve)
                if html_code:
                    st.success("تم! هذا تصميم مثل الرابط")
                    components.html(html_code, height=600, scrolling=True)
                    st.download_button("حمل الموقع", data=html_code, file_name="like-link.html", mime="text/html", use_container_width=True)
                    st.info("عشان يصير رابط: حمل الملف وارفعها على https://app.netlify.com/drop")
        else:
            st.warning("الصق الرابط أولا")

if st.session_state.show_web_maker:
    st.markdown("---")
    st.markdown("### اصنع موقع / تطبيق / رابط من فكرتك")
    web_idea = st.text_area("وش فكرتك؟", placeholder="مثال: موقع لبيع شيولات في اليمن", key="web_idea_input", height=70)
    if st.button("اصنع لي الموقع الحين", use_container_width=True):
        idea = st.session_state.get("web_idea_input", "")
        if idea.strip():
            improve, html_code = build_website(idea)
            st.markdown(improve)
            if html_code:
                st.success("تم! هذا موقعك جاهز")
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل الموقع", data=html_code, file_name="my-website.html", mime="text/html", use_container_width=True)
                st.markdown("كيف تحوله لرابط؟ حمل الملف وارفعها على https://app.netlify.com/drop")
                st.session_state.messages.append({"role": "user", "content": "اصنع لي موقع: " + idea})
                save_msg("user", "اصنع لي موقع: " + idea)
                st.session_state.messages.append({"role": "assistant", "content": improve})
                save_msg("assistant", improve)
        else:
            st.warning("اكتب فكرتك أولا")

if st.session_state.show_video_maker:
    st.markdown("---")
    st.markdown("### صنع فيديو بالذكاء الاصطناعي")
    video_prompt = st.text_area("وش الفيديو اللي تبيه يصنعه؟", key="video_prompt_input", height=70)
    if st.button("اصنع لي الفيديو الحين", use_container_width=True):
        vp = st.session_state.get("video_prompt_input", "")
        if vp.strip():
            try:
                st.info("جالس أصنع لك الفيديو... بيأخذ 2-3 دقايق")
                operation = client.models.generate_videos(model="veo-3.0-generate-001", prompt=vp, config={"aspect_ratio": "16:9"})
                while not operation.done:
                    time.sleep(10)
                    operation = client.operations.get(operation)
                video = operation.result.generated_videos[0]
                video_bytes = client.files.download(file=video.video)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
                    tmp.write(video_bytes)
                    path = tmp.name
                st.success("تم! هذا الفيديو حقك")
                st.video(path)
            except:
                st.error("ما قدرت أصنع الفيديو")
        else:
            st.warning("اكتب وصف الفيديو أولا")

file_text = ""
file_img = None
if st.session_state.get("camera_img") is not None:
    from PIL import Image
    file_img = Image.open(st.session_state.camera_img)
    st.image(file_img, width=300)
elif uploaded is not None:
    if uploaded.type.startswith("image"):
        from PIL import Image
        file_img = Image.open(uploaded)
        st.image(file_img, width=300)
    elif uploaded.name.lower().endswith((".mp4", ".mov", ".webm", ".mkv")):
        st.video(uploaded)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            tmp.write(uploaded.getvalue())
            st.session_state.video_path = tmp.name
    elif uploaded.name.lower().endswith((".mp3", ".wav")):
        st.audio(uploaded)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tmp.write(uploaded.getvalue())
            st.session_state.audio_path = tmp.name
    elif uploaded.name.endswith(".pdf"):
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(uploaded)
            file_text = "\n".join([p.extract_text() or "" for p in reader.pages[:5]])
        except:
            pass
    elif uploaded.name.endswith(".txt"):
        file_text = uploaded.read().decode("utf-8", errors="ignore")[:8000]

if file_img is not None:
    st.markdown("### تبي أصمم لك موقع مثل هذي الصورة؟")
    if st.button("صمم لي موقع مثل هذي الصورة بالضبط", use_container_width=True):
        with st.spinner("جالس أقرأ الصورة وأصمم لك مثلها..."):
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اوصف هذي الصورة بالتفصيل: ألوان، أقسام، نصوص، أزرار، وبعدين اصنع موقع HTML كامل بنفس التصميم. أرجع: ---HTML--- [كود HTML كامل]", file_img])
            txt = r.text
            if "---HTML---" in txt:
                _, html_code = txt.split("---HTML---", 1)
            else:
                html_code = txt
            html_code = html_code.replace("```html", "").replace("```", "").strip()
            if html_code:
                st.success("تم! هذا تصميم مثل الصورة")
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل التصميم", data=html_code, file_name="design-like-image.html", mime="text/html", use_container_width=True)

with st.sidebar:
    if st.button("محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = "chat_" + str(uuid.uuid4())[:8]
        st.session_state.messages = []
        st.session_state.reply_to = None
        st.rerun()
    if st.button("مسح المحادثة", use_container_width=True):
        supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).execute()
        st.session_state.messages = []
        st.rerun()
    st.markdown("---")
    st.markdown("### تسمية المحادثة")
    titles = get_titles()
    current_title = titles.get(st.session_state.conversation_id, "")
    if st.button("تغيير الاسم", use_container_width=True):
        st.session_state.rename_mode = True
    if st.session_state.rename_mode:
        new_name = st.text_input("اكتب الاسم الجديد:", value=current_title)
        if st.button("حفظ الاسم", use_container_width=True):
            if new_name.strip():
                save_title(st.session_state.conversation_id, new_name.strip())
                st.session_state.rename_mode = False
                st.rerun()
    st.markdown("---")
    st.markdown("### محادثاتي القديمة")
    search_q = st.text_input("ابحث في محادثاتك...", placeholder="اكتب كلمة...")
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
            if search_q.strip():
                if search_q.lower() not in contents[cid].lower() and search_q.lower() not in display.lower():
                    continue
            label = first_msg if cid != st.session_state.conversation_id else "حاليا: " + first_msg
            if st.button(label, key="chat_" + cid, use_container_width=True):
                st.session_state.conversation_id = cid
                st.session_state.messages = load_chat()
                st.rerun()
    except:
        st.write("خطأ")

def search_youtube(query):
    try:
        with DDGS() as ddgs:
            return list(ddgs.videos(query + " شرح", max_results=3))
    except:
        return []

def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(q, max_results=6))
            return "\n".join([r["title"] + ": " + r["body"] for r in results])
    except:
        return ""

if not st.session_state.messages:
    st.session_state.messages = load_chat()

for idx, msg in enumerate(st.session_state.messages):
    show_bubble(msg["role"], msg["content"], reply_to=msg.get("reply_to"), reply_role=msg.get("reply_role"))
    if st.button("رد", key="reply_" + str(idx)):
        st.session_state.reply_to = {"text": msg["content"][:300], "role": msg["role"]}
        st.rerun()

if st.session_state.reply_to:
    st.markdown('<div class="reply-box">ترد على: ' + st.session_state.reply_to["text"][:150] + "</div>", unsafe_allow_html=True)
    if st.button("الغاء الرد"):
        st.session_state.reply_to = None
        st.rerun()

if question := st.chat_input("مراسلة..."):
    urls = re.findall(r"https?://\S+", question)
    if urls and any(w in question for w in ["اشرح", "كيف", "صمم", "سوي", "اعمل"]):
        url = urls[0]
        info = fetch_link_info(url)
        if "صمم" in question or "سوي" in question or "اعمل" in question:
            improve, html_code = build_website("صمم موقع مثل هذا الرابط: " + url + " معلومات: " + info)
            st.session_state.messages.append({"role": "user", "content": question})
            save_msg("user", question)
            show_bubble("user", question)
            st.markdown(improve)
            if html_code:
                st.success("تم! هذا تصميم مثل الرابط")
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل الموقع", data=html_code, file_name="like-link.html", mime="text/html", use_container_width=True)
            st.session_state.messages.append({"role": "assistant", "content": improve})
            save_msg("assistant", improve)
            st.rerun()
        else:
            with st.spinner("جالس أفحص الرابط..."):
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اشرح باللهجة اليمنية شرح دقيق خطوة خطوة كيف صمموا هذا الرابط: " + url + " معلومات: " + info])
                st.session_state.messages.append({"role": "user", "content": question})
                save_msg("user", question)
                show_bubble("user", question)
                st.session_state.messages.append({"role": "assistant", "content": r.text})
                save_msg("assistant", r.text)
                show_bubble("assistant", r.text)
                st.rerun()

    if file_img is not None and any(w in question for w in ["صمم", "سوي مثل", "اعمل مثل", "مثل هذي", "مثل هذا"]):
        with st.spinner("جالس أصمم لك مثل الصورة..."):
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["اوصف هذي الصورة بالتفصيل وبعدين اصنع موقع HTML كامل بنفس التصميم. أرجع: ---HTML--- [كود HTML كامل]", file_img])
      
