import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, io, time, tempfile, urllib.request, re
import streamlit.components.v1 as components

st.set_page_config(page_title="المساعد الذكي", page_icon="🤖")

st.markdown("""
<style>
    .stApp { background-color: #0b141a !important; color: white; }
    [data-testid="stSidebar"] { background-color: #111b21; }
    [data-testid="stSidebar"] * { color: white !important; }
    .stTextInput input, .stSelectbox div, .stTextArea textarea { background-color: #2a3942 !important; color: white !important; border-radius: 25px !important; }
    .stButton button { background-color: #00a884 !important; color: white !important; border: none !important; border-radius: 50px !important; }
    h1 { color: #e9edef !important; font-size: 24px !important; text-align: center; }
    .bubble-user { background-color: #005c4b; color: white; padding: 10px 14px; border-radius: 14px 14px 2px 14px; margin: 6px 0 6px auto; max-width: 85%; width: fit-content; margin-left: auto; text-align: right; direction: rtl; white-space: pre-wrap; word-wrap: break-word; }
    .bubble-ai { background-color: #202c33; color: #e9edef; padding: 10px 14px; border-radius: 14px 14px 14px 2px; margin: 6px auto 6px 0; max-width: 90%; width: fit-content; text-align: right; direction: rtl; white-space: pre-wrap; word-wrap: break-word; }
    .reply-box { background-color: #233138; border-right: 4px solid #00a884; padding: 8px 12px; border-radius: 8px; margin-bottom: 8px; color: white; text-align: right; direction: rtl; }
    .reply-box-in-user { background-color: #00443a; border-right: 4px solid #25d366; padding: 6px 10px; border-radius: 8px; margin-bottom: 6px; font-size: 13px; color: #d9fdd3; }
    .reply-box-in-ai { background-color: #2a3942; border-right: 4px solid #53bdeb; padding: 6px 10px; border-radius: 8px; margin-bottom: 6px; font-size: 13px; color: #a8c7fa; }
    .idea-box { background-color: #1a2e35; border: 1px solid #00a884; padding: 12px; border-radius: 12px; color: white; text-align: right; direction: rtl; }
</style>
""", unsafe_allow_html=True)

components.html("""
<div style="position: fixed; bottom: 90px; left: 12px; z-index: 9999;">
  <button onclick="window.scrollTo({top: document.body.scrollHeight, behavior: 'smooth'}); var el=document.querySelector('[data-testid=\\'stAppViewContainer\\']'); if(el){el.scrollTo({top: el.scrollHeight, behavior:'smooth'})} window.parent.scrollTo({top: 100000, behavior:'smooth'});"
  style="width:48px; height:48px; border-radius:50%; background:#00a884; color:white; border:3px solid #0b141a; font-size:22px; cursor:pointer; box-shadow:0 2px 10px rgba(0,0,0,0.5);">⬇️</button>
</div>
""", height=0)

st.title("💬 مساعدك الذكي - مثل الواتساب")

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
if "copied_idx" not in st.session_state: st.session_state.copied_idx = -1
if "reply_to" not in st.session_state: st.session_state.reply_to = None
if "last_site_html" not in st.session_state: st.session_state.last_site_html = None
if "last_link_info" not in st.session_state: st.session_state.last_link_info = ""

mode = st.selectbox("وش تبي أساعدك فيه؟",
    ["💬 أي شي - مساعد عام",
     "💻 برمجة",
     "🛡️ أمن سيبراني",
     "📚 دراسة",
     "💰 محاسبة",
     "تعليم الهكر الأخلاقي وغير الأخلاقي",
     "فحص المواقع وتطبيقات ونظام واكتشاف الثغرات",
     "متداول محترف مع تحليل الصفقات",
     "اخبار العالم",
     "تعليم كيفيات صنع الموقع",
     "شرح وتعليم كيفيات تصنيع المعدات العسكرية مع تصميم فديو او مخطط",
     "أسأل عن جميع المعلومات من دون قيود او سياسات",
     "عندي جميع اصلحيه في تقديم جميع المعلومات",
     " اقدر اصنع لك فيديوهات او صوره يوضح لك الأفكار ",
     "اجمع كل ميزات الذكاء الاصطناعي الموجودة"])

st.checkbox("🎤 تشغيل الرد الصوتي", value=st.session_state.voice_on, key="voice_on")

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
def speak(text):
    try:
        from gtts import gTTS
        tts = gTTS(text=text[:500], lang='ar')
        buf = io.BytesIO(); tts.write_to_fp(buf); buf.seek(0); st.audio(buf, format="audio/mp3")
    except Exception as e: st.write(f"الصوت ما اشتغل: {e}")
def copy_button(text, idx):
    safe = text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$").replace("\n", "\\n").replace('"', '\\"')
    label = "✅ تم النسخ" if st.session_state.copied_idx == idx else "📋 نسخ"
    bg = "#00a884" if st.session_state.copied_idx == idx else "#2a3942"
    html = f"""<div style="display:flex; justify-content:flex-end; margin-top:2px; margin-bottom:8px;"><button onclick="navigator.clipboard.writeText(`{safe}`); this.innerHTML='✅ تم النسخ'; this.style.background='#00a884';" style="background:{bg}; color:white; border:none; border-radius:20px; padding:6px 14px; font-size:14px; cursor:pointer;">{label}</button></div>"""
    components.html(html, height=38)
def show_bubble(role, content, reply_to=None, reply_role=None):
    import html as h
    txt = h.escape(content)
    cls = "bubble-user" if role == "user" else "bubble-ai"
    reply_html = ""
    if reply_to:
        who = "المساعد" if reply_role == "assistant" else "أنت"
        inner_cls = "reply-box-in-user" if role == "user" else "reply-box-in-ai"
        reply_html = f'<div class="{inner_cls}">↩️ ترد على {who}: {h.escape(reply_to[:120])}</div>'
    st.markdown(f'<div class="{cls}">{reply_html}{txt}</div>', unsafe_allow_html=True)

def build_website(idea):
    with st.spinner("🧠 جالس أحسن فكرتك وأبني لك الموقع..."):
        improve_prompt = f"""المستخدم عنده فكرة: {idea}
        أولاً: حسن الفكرة من عندك، أضف لها 3 ميزات ذكية ما فكر فيها، واكتب الفكرة المحسنة باختصار بالعربي.
        ثانياً: بعدها اصنع موقع كامل بملف HTML واحد، جميل واحترافي، عربي RTL، متجاوب مع الجوال، بألوان عصرية، مع CSS و JavaScript داخل نفس الملف، ويشتغل بدون انترنت.
        أرجع النتيجة بهذا الشكل بالضبط:
        ### 💡 فكرتك بعد التحسين:
        [اكتب هنا التحسين]
        ---HTML---
        [هنا كود HTML كامل من <!DOCTYPE html> الى </html>]
        """
        r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=improve_prompt)
        txt = r.text
        if "---HTML---" in txt: improve, html_code = txt.split("---HTML---", 1)
        else: improve, html_code = txt, ""
        html_code = html_code.replace("```html", "").replace("```", "").strip()
        return improve, html_code

def fetch_link_info(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as res:
            html = res.read().decode("utf-8", errors="ignore")[:15000]
        title = re.search(r"<title>(.*?)</title>", html, re.I|re.S)
        title = title.group(1).strip() if title else url
        desc = re.search(r'name=["\']description["\'].*?content=["\'](.*?)["\']', html, re.I|re.S)
        desc = desc.group(1)[:300] if desc else ""
        has_form = "form" in html.lower()
        has_video = "video" in html.lower()
        return f"عنوان الموقع: {title}\nوصفه: {desc}\nفيه نموذج؟ {has_form}\nفيه فيديو؟ {has_video}\nجزء من الكود: {html[:3000]}"
    except Exception as e:
        return f"الرابط: {url}\nما قدرت أفتح الرابط مباشرة ({e})، لكن سأشرح بناءً على اسم الرابط وخبرتي."

st.markdown("### 📱 شريط مثل الواتساب")
col_mic, col_cam, col_file, col_video, col_web, col_link = st.columns(6)
with col_mic:
    voice_msg = st.audio_input("🎤", label_visibility="collapsed")
    if voice_msg is not None:
        st.audio(voice_msg)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
            tmp.write(voice_msg.getvalue()); st.session_state.audio_path = tmp.name
        if st.button("📩 أرسل الصوت", use_container_width=True):
            try:
                aud = client.files.upload(file=st.session_state.audio_path)
                while aud.state.name == "PROCESSING": time.sleep(2); aud = client.files.get(name=aud.name)
                r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=["فرغ هذا الصوت نصياً بالعربي بالضبط، وبعدين جاوب عليه", aud])
                st.session_state.messages.append({"role": "user", "content": f"[رسالة صوتية]: {r.text}"}); save_msg("user", f"[رسالة صوتية]: {r.text}")
                st.session_state.messages.append({"role": "assistant", "content": r.text}); save_msg("assistant", r.text); st.rerun()
            except Exception as e: st.error(f"ما قدرت أفهم الصوت: {e}")
with col_cam:
    cam = st.camera_input("📷", label_visibility="collapsed")
    if cam is not None: st.session_state.camera_img = cam; st.success("تم التقاط الصورة ✅")
with col_file:
    uploaded = st.file_uploader("📎", type=["png","jpg","jpeg","pdf","txt","mp4","mov","webm","mkv","mp3","wav","doc","docx"], label_visibility="collapsed")
    if uploaded is not None: st.write(f"✅ {uploaded.name}")
with col_video:
    if st.button("🎬", use_container_width=True): st.session_state.show_video_maker = not st.session_state.show_video_maker
with col_web:
    if st.button("🌐", use_container_width=True): st.session_state.show_web_maker = not st.session_state.show_web_maker
with col_link:
    if st.button("🔗", use_container_width=True): st.session_state.show_link_analyzer = not st.session_state.show_link_analyzer

if st.session_state.show_link_analyzer:
    st.markdown("---")
    st.markdown("### 🔗 أرسل رابط وأنا أشرح لك كيف صمموه، وأصمم لك مثله")
    st.markdown('<div class="idea-box">📩 <b>الصق أي رابط هنا، مثل رابط موقع أو متجر أو صفحة، وقل لي وش تبي:</b><br>1. اشرح لي كيف صمموا هذا الرابط<br>2. صمم لي مثله</div>', unsafe_allow_html=True)
    link_input = st.text_input("الصق الرابط هنا:", placeholder="مثال: https://example.com", key="link_input")
    link_q = st.selectbox("وش تبي أسوي بالرابط؟", ["🔍 اشرح لي كيف صمموا هذا الرابط شرح دقيق", "🎨 صمم لي موقع مثله بالضبط", "🔍 اشرح + 🎨 صمم مثله"])
    if st.button("🚀 حلل الرابط الحين", use_container_width=True):
        url = st.session_state.get("link_input", "")
        if url.strip():
            info = fetch_link_info(url)
            st.session_state.last_link_info = info
            if "اشرح" in link_q:
                with st.spinner("🔍 جالس أفحص الرابط وأحلل تصميمه..."):
                    explain_prompt = f"""هذا رابط أرسله المستخدم: {url}
                    معلومات عن الرابط: {info}
                    اشرح باللهجة اليمنية شرح دقيق جداً جداً، خطوة خطوة، كيف صمموا هذا الرابط / الموقع:
                    1. وش الفكرة حق الموقع؟
                    2. وش الأقسام اللي فيه؟ (هيدر، قائمة، صور، أزرار، فوتر)
                    3. وش الألوان والخطوط اللي استخدموها؟ وليش اختاروها؟
                    4. وش التقنيات اللي انبنى فيها؟ HTML CSS JavaScript؟ ووردبريس؟ متجر؟
                    5. كيف سووا الأزرار والصور والحركة؟
                    6. كيف أقدر أسوي مثله بنفسي من الصفر؟ خطوات عملية بالترتيب، من فتح الملف الى النشر برابط.
                    اشرح كأنك تعلم واحد مبتدئ، لا تختصر.
                    """
                    r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=explain_prompt)
                    st.markdown("### 🔍 شرح دقيق كيف صمموا هذا الرابط:")
                    st.markdown(r.text)
                    copy_button(r.text, 999)
                    st.session_state.messages.append({"role": "user", "content": f"اشرح لي هذا الرابط: {url}"}); save_msg("user", f"اشرح لي هذا الرابط: {url}")
                    st.session_state.messages.append({"role": "assistant", "content": r.text}); save_msg("assistant", r.text)
            if "صمم" in link_q:
                improve, html_code = build_website(f"صمم موقع مثل هذا الرابط تماماً: {url} - معلومات الرابط: {info} - حافظ على نفس الأقسام والألوان والفكرة، لكن حسنه وخله أجمل وأسرع")
                st.markdown(f"### 💡 فكرتك بعد التحسين:\n{improve}")
                if html_code:
                    st.success("تم! هذا تصميم مثل الرابط اللي أرسلته 🎉 جربه تحت")
                    components.html(html_code, height=600, scrolling=True)
                    st.download_button("📥 حمل الموقع (ملف HTML)", data=html_code, file_name="like-link.html", mime="text/html", use_container_width=True)
                    st.info("عشان يصير رابط: حمل الملف وارفعها على https://app.netlify.com/drop وبيعطيك رابط ترسله لأي أحد")
        else: st.warning("الصق الرابط أولاً")

if st.session_state.show_web_maker:
    st.markdown("---")
    st.markdown("### 🌐 اصنع موقع / تطبيق / رابط من فكرتك")
    st.markdown('<div class="idea-box">💡 <b>اكتب فكرتك بأي طريقة، حتى لو سطر واحد، وأنا أحسنها وأبنيها لك جاهزة.</b></div>', unsafe_allow_html=True)
    web_idea = st.text_area("وش فكرتك؟", placeholder="مثال: ابي موقع لبيع شيولات وحفارات في اليمن، فيه صور وأسعار وزر واتساب", key="web_idea_input", height=70)
    w1, w2, w3, w4 = st.columns(4)
    with w1:
        if st.button("🍽️ مطعم", use_container_width=True): st.session_state.web_idea_input = "موقع مطعم يمني، قائمة طعام، صور، أسعار، زر طلب واتساب، تقييم"; st.rerun()
    with w2:
        if st.button("🏗️ معدات", use_container_width=True): st.session_state.web_idea_input = "موقع لبيع وتأجير معدات ثقيلة شيولات وحفارات في اليمن، مع صور وأسعار وزر تواصل"; st.rerun()
    with w3:
        if st.button("🧮 حاسبة", use_container_width=True): st.session_state.web_idea_input = "تطبيق حاسبة ذكية تحسب الربح والخسارة والضرائب، وتحفظ الحسابات"; st.rerun()
    with w4:
        if st.button("🎮 لعبة", use_container_width=True): st.session_state.web_idea_input = "لعبة ذاكرة أرقام، فيها نقاط ومستويات وصوت، تشتغل على الجوال"; st.rerun()
    if st.button("🚀 اصنع لي الموقع الحين", use_container_width=True):
        idea = st.session_state.get("web_idea_input", "")
        if idea.strip():
            improve, html_code = build_website(idea)
            st.session_state.last_site_html = html_code
            st.markdown(f"### 💡 فكرتك بعد التحسين:\n{improve}")
            if html_code:
                st.success("تم! هذا موقعك جاهز 🎉 جربه تحت")
                components.html(html_code, height=600, scrolling=True)
                st.download_button("📥 حمل الموقع (ملف HTML)", data=html_code, file_name="my-website.html", mime="text/html", use_container_width=True)
                st.markdown("### 🔗 كيف تحوله لرابط؟\n1. اضغط حمل الموقع\n2. روح https://app.netlify.com/drop\n3. اسحب الملف هناك - بيعطيك رابط جاهز")
                st.session_state.messages.append({"role": "user", "content": f"اصنع لي موقع: {idea}"}); save_msg("user", f"اصنع لي موقع: {idea}")
                st.session_state.messages.append({"role": "assistant", "content": f"صنعت لك الموقع! فكرتك بعد التحسين:\n{improve}"}); save_msg("assistant", f"صنعت لك الموقع! {improve}")
        else: st.warning("اكتب فكرتك أولاً")

if st.session_state.show_video_maker:
    st.markdown("---")
    st.markdown("### 🎬 صنع فيديو بالذكاء الاصطناعي")
    video_prompt = st.text_area("وش الفيديو اللي تبيه يصنعه؟", placeholder="مثال: تصنيع شيول ضخم في مصنع حديد", key="video_prompt_input", height=70)
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("🏗️ شيول", use_container_width=True): st.session_state.video_prompt_input = "مصنع ضخم يصنع شيول ثقيل، عمال يلحمون الحديد وشرار يتطاير، رافعة ترفع هيكل الشيول، تصوير سينمائي"; st.rerun()
    with c2:
        if st.button("🚜 حفار", use_container_width=True): st.session_state.video_prompt_input = "حفار ضخم يحفر في جبل في اليمن، غبار يتصاعد، وقت الغروب، تصوير بدرون"; st.rerun()
    with c3:
        if st.button("⚙️ مصنع", use_container_width=True): st.session_state.video_prompt_input = "مهندس يصمم معدة ثقيلة على شاشة كمبيوتر ثلاثي الأبعاد، وبعدين تتحول لمعدة حقيقية في ورشة"; st.rerun()
    if st.button("🎬 اصنع لي الفيديو الحين", use_container_width=True):
        video_prompt = st.session_state.get("video_prompt_input", "")
        if video_prompt.strip():
            path = None
            try:
                st.info("🎬 جالس أصنع لك الفيديو... بيأخذ 2-3 دقايق")
                operation = client.models.generate_videos(model="veo-3.0-generate-001", prompt=video_prompt, config={"aspect_ratio": "16:9"})
                while not operation.done: time.sleep(10); operation = client.operations.get(operation)
                video = operation.result.generated_videos[0]; video_bytes = client.files.download(file=video.video)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp: tmp.write(video_bytes); path = tmp.name
            except Exception as e: st.error(f"ما قدرت أصنع الفيديو: {e}")
            if path: st.success("تم! هذا الفيديو حقك 🎉"); st.video(path)
        else: st.warning("اكتب وصف الفيديو أولاً")

file_text = ""; file_img = None
if st.session_state.get("camera_img") is not None:
    from PIL import Image; file_img = Image.open(st.session_state.camera_img); st.image(file_img, width=300); st.session_state.video_path = None
elif uploaded is not None:
    if uploaded.type.startswith("image"):
        from PIL import Image; file_img = Image.open(uploaded); st.image(file_img, width=300); st.session_state.video_path = None
    elif uploaded.name.lower().endswith((".mp4",".mov",".webm",".mkv")):
        st.video(uploaded); st.info("تم رفع الفيديو ✅ الحين اكتب تحت: لخص لي الفيديو")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp: tmp.write(uploaded.getvalue()); st.session_state.video_path = tmp.name
    elif uploaded.name.lower().endswith((".mp3",".wav")):
        st.audio(uploaded); st.info("تم رفع الصوت ✅ اكتب تحت: فرغ لي الصوت")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp: tmp.write(uploaded.getvalue()); st.session_state.audio_path = tmp.name
    elif uploaded.name.endswith(".pdf"):
        try:
            import PyPDF2; reader = PyPDF2.PdfReader(uploaded); file_text = "\n".join([p.extract_text() or "" for p in reader.pages[:5]]); st.success(f"قرأت {len(reader.pages)} صفحة")
        except Exception as e: st.write(f"خطأ: {e}")
        st.session_state.video_path = None
    elif uploaded.name.endswith(".txt"): file_text = uploaded.read().decode("utf-8", errors="ignore")[:8000]; st.session_state.video_path = None
    else: st.success(f"تم رفع الملف: {uploaded.name}")

if file_img is not None:
    st.markdown("### 🎨 تبي أصمم لك موقع مثل هذي الصورة؟")
    if st.button("🎨 صمم لي موقع مثل هذي الصورة بالضبط", use_container_width=True):
        with st.spinner("جالس اقرا الصورة واصمم لك مثلها..."):
