import streamlit as st
from google import genai
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, io, time, tempfile, re, datetime, urllib.parse
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

try:
    from groq import Groq
    groq_client = Groq(api_key=st.secrets.get("GROQ_API_KEY", ""))
except:
    groq_client = None

st.set_page_config(page_title="مساعدك الذكي - الكل في واحد", layout="wide", initial_sidebar_state="expanded")

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
user_id = "amjad_main"

try:
    tz_param = st.query_params.get("tz", None)
    if tz_param:
        st.session_state.tz_offset = float(tz_param)
    else:
        if "tz_offset" not in st.session_state:
            st.session_state.tz_offset = 3
except:
    if "tz_offset" not in st.session_state:
        st.session_state.tz_offset = 3

# --- دوال الذاكرة والمساعدين المحفوظة في Supabase (رقم 1) ---
def load_memory():
    try:
        res = supabase.table("user_memory").select("*").eq("user_id", user_id).execute()
        if res.data:
            d = res.data[0]
            return {"name": d.get("name",""), "city": d.get("city",""), "goal": d.get("goal",""), "smart_notes": d.get("smart_notes","")}
    except: pass
    return {"name": "", "city": "", "goal": "", "smart_notes": ""}

def save_memory(info):
    try:
        supabase.table("user_memory").upsert({"user_id": user_id, "name": info.get("name",""), "city": info.get("city",""), "goal": info.get("goal",""), "smart_notes": info.get("smart_notes","")}).execute()
    except: pass

def load_custom_gpts():
    default_gpts = {
        "مساعد عام": "انت مساعد ذكي، رد بنفس لغة المستخدم، طبيعي وبسيط",
        "كاتب محترف - مثل Claude": "انت كاتب محترف مثل Claude، اكتب نصوص طبيعية وطويلة بدون ما تبين انها ذكاء اصطناعي",
        "مبرمج - مثل Claude Code": "انت مبرمج محترف، اكتب كود نظيف واشرحه خطوة خطوة",
        "مدرس - Study Mode": "انت مدرس، لا تعطي الجواب مباشرة، علم الطالب خطوة خطوة مع اختبارات",
        "مستشار تسجيل جامعي": "انت مستشار تسجيل جامعي، ساعد الطالب يختار تخصص وجامعة",
        "باحث عميق": "انت باحث عميق، سوي تقرير كامل مع مصادر وجداول وخلاصة",
        "مترجم محترف": "انت مترجم محترف، ترجم بدقة وتحافظ على المعنى والنبرة"
    }
    try:
        res = supabase.table("user_gpts").select("*").eq("user_id", user_id).execute()
        if res.data:
            for r in res.data:
                default_gpts[r["name"]] = r["prompt"]
    except: pass
    return default_gpts

def save_custom_gpt(name, prompt):
    try:
        supabase.table("user_gpts").upsert({"user_id": user_id, "name": name, "prompt": prompt}).execute()
    except: pass

if "theme" not in st.session_state: st.session_state.theme = "dark"
if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "user_info" not in st.session_state: st.session_state.user_info = load_memory()
if "my_gpts" not in st.session_state: st.session_state.my_gpts = load_custom_gpts()
if "active_gpt" not in st.session_state: st.session_state.active_gpt = "مساعد عام"
if "notebook_text" not in st.session_state: st.session_state.notebook_text = ""

if st.session_state.theme == "dark":
    bg, sidebar_bg, bubble_ai, text_color = "linear-gradient(180deg,#0f1226 0%,#131a2a 50%,#0b141a 100%)", "#171717", "#1e1f20", "#f1f3f4"
    header_bg = "#0f1226"
else:
    bg, sidebar_bg, bubble_ai, text_color = "#ffffff", "#f0f4f9", "#f0f4f9", "#1f1f1f"
    header_bg = "#ffffff"

st.markdown(f"""
<style>
.stApp {{ background: {bg} !important; color: {text_color} !important; }}
[data-testid='stSidebar'] {{ background: {sidebar_bg} !important; }}
.top-header {{ background: linear-gradient(90deg,#4285f4,#9b72cb,#d96570); -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-size: 30px; font-weight: 800; text-align: center; }}
.sub-header {{ text-align: center; color: #888; font-size: 13px; margin-bottom: 5px; }}
.bubble-user {{ background: linear-gradient(135deg,#4285f4,#9b72cb) !important; color: white; padding: 11px 15px; border-radius: 18px 18px 4px 18px; margin: 0; max-width: 100%; display: block; text-align: right; direction: rtl; white-space: pre-wrap; word-break: break-word; overflow-wrap: break-word; user-select: text !important; }}
.bubble-ai {{ background: {bubble_ai} !important; color: {text_color}; padding: 11px 15px; border-radius: 18px 18px 18px 4px; margin: 0; max-width: 100%; display: block; text-align: right; direction: rtl; white-space: pre-wrap; word-break: break-word; overflow-wrap: break-word; border: 1px solid #3c4043; line-height: 1.7; user-select: text !important; }}
.msg-time {{ font-size: 11px; color: #8696a0; margin-top: 3px; padding: 0 6px; }}
div[data-testid="stVerticalBlock"] > div:nth-child(1) {{ position: sticky; top: 0; z-index: 999; background: {header_bg}; padding-top: 5px; padding-bottom: 8px; }}
div[data-testid="stTabs"] {{ position: sticky; top: 0; z-index: 999; background: {header_bg}; padding: 8px 0px; }}
</style>
""", unsafe_allow_html=True)

if "tz" not in st.query_params:
    components.html("""
    <script>
    const offset = -new Date().getTimezoneOffset() / 60;
    const url = new URL(window.parent.location.href);
    url.searchParams.set('tz', offset);
    window.parent.location.href = url.toString();
    </script>
    """, height=0)

st.markdown('<div class="top-header">✨ مساعدك الذكي</div><div class="sub-header">ChatGPT + Claude + Gemini — في تطبيق واحد</div>', unsafe_allow_html=True)

if st.button("🌙 ليلي / ☀️ نهاري", use_container_width=True):
    st.session_state.theme = "light" if st.session_state.theme=="dark" else "dark"; st.rerun()

mode = st.selectbox("وش تبي أساعدك فيه؟", ["أي شي - مساعد عام","مساعد مخصص GPT","برمجة","أمن سيبراني دفاعي وحماية المواقع","دراسة","محاسبة","اخبار العالم","تعليم كيفية صنع المواقع"])

def ask_gemini(contents):
    # القائمة الكاملة مع Fallback
    models = ["gemma-5-27b-it", "gemma-4-27b-it", "gemma-4-9b-it", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon"]
    for m in models:
        for attempt in range(2):
            try:
                return client.models.generate_content(model=m, contents=contents)
            except Exception as e:
                if "503" in str(e) or "UNAVAILABLE" in str(e) or "overloaded" in str(e).lower() or "404" in str(e) or "NOT_FOUND" in str(e) or "429" in str(e) or "quota" in str(e).lower() or "rate" in str(e).lower():
                    time.sleep(2)
                    continue
                raise e
    return None

def ask_multi_model(contents, model_choice="Gemini"):
    if "Groq" in model_choice and groq_client:
        try:
            r = groq_client.chat.completions.create(model="llama-3.3-70b-versatile", messages=[{"role": "system", "content": "انت مساعد ذكي، رد بنفس لغة المستخدم"}, {"role": "user", "content": str(contents)}])
            class FakeResp: text = r.choices[0].message.content
            return FakeResp()
        except Exception as e:
            return None
    return ask_gemini(contents)

def now_str():
    offset = st.session_state.get("tz_offset", 3)
    user_time = datetime.datetime.now() + datetime.timedelta(hours=offset)
    return user_time.strftime("%I:%M %p").replace("AM", "ص").replace("PM", "م")

def load_chat():
    try:
        res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").execute()
        out = []
        for r in res.data:
            out.append({"role": r["role"], "content": r["content"], "time": r.get("time", "") if isinstance(r, dict) else ""})
        return out
    except: return []

def save_msg(role, content, msg_time=""):
    try:
        supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": content, "time": msg_time or now_str()}).execute()
    except: pass

def get_titles():
    try:
        res = supabase.table("chat_titles").select("*").eq("user_id", user_id).execute()
        return {r["conversation_id"]: r["title"] for r in res.data}
    except: return {}

def save_title(cid, title):
    try:
        supabase.table("chat_titles").upsert({"user_id": user_id, "conversation_id": cid, "title": title}).execute()
    except: pass

def show_bubble(role, content, msg_time="", idx=0):
    import html as h
    if not msg_time: msg_time = now_str()
    cls = "bubble-user" if role=="user" else "bubble-ai"
    icon = "" if role=="user" else "🤖 "
    align = "left" if role=="user" else "right"
    st.markdown(f'<div style="margin: 8px 0;"><div class="{cls}">{icon}{h.escape(content)}</div><div class="msg-time" style="text-align: {align};">{msg_time}</div></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 4])
    with c1:
        if st.button("📋", key=f"copy_{idx}", help="نسخ"):
            st.session_state[f"show_copy_{idx}"] = True
    with c2:
        if st.button("🗑️", key=f"del_{idx}", help="حذف"):
            try:
                supabase.table("chats").delete().eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).eq("content", content).execute()
            except: pass
            st.session_state.messages = [m for i, m in enumerate(st.session_state.messages) if i != idx]
            st.rerun()
    if st.session_state.get(f"show_copy_{idx}"):
        st.code(content, language="text")

def build_website(idea):
    r = ask_gemini(f"فكرة: {idea}. اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب. أرجع: ---HTML--- [كود]")
    if r is None: return ""
    txt = r.text; html_code = txt.split("---HTML---",1)[1] if "---HTML---" in txt else txt
    return html_code.replace("```html","").replace("```","").strip()

def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(q, max_results=8))
            return "\n".join([r["title"]+": "+r["body"]+" - "+r["href"] for r in results])
    except: return ""

def get_history():
    h = ""
    for m in st.session_state.messages[-30:]:
        who = "المستخدم" if m["role"]=="user" else "المساعد"
        h += f"\n{who}: {m['content']}\n"
    return h

if not st.session_state.messages: st.session_state.messages = load_chat()

# --- السايدبار ---
with st.sidebar:
    st.header("⚙️ الإعدادات")
    # اختيار المساعد
    st.session_state.active_gpt = st.selectbox("اختر المساعد:", list(st.session_state.my_gpts.keys()), index=list(st.session_state.my_gpts.keys()).index(st.session_state.active_gpt) if st.session_state.active_gpt in st.session_state.my_gpts else 0)
    st.caption(st.session_state.my_gpts[st.session_state.active_gpt][:100])

    with st.expander("➕ اصنع مساعد جديد"):
        new_name = st.text_input("اسم المساعد:", key="new_gpt_name")
        new_prompt = st.text_area("تعليمات المساعد:", key="new_gpt_prompt", height=100)
        if st.button("حفظ المساعد", use_container_width=True):
            if new_name.strip() and new_prompt.strip():
                st.session_state.my_gpts[new_name] = new_prompt
                save_custom_gpt(new_name, new_prompt)  # <-- هنا صار ينحفظ في Supabase وما يختفي
                st.session_state.active_gpt = new_name
                st.success("تم حفظ المساعد! ما بيختفي بعد اليوم")
                st.rerun()
            else:
                st.warning("اكتب الاسم والتعليمات")

    st.divider()
    st.subheader("🧠 ذاكرتي")
    info = st.session_state.user_info
    new_name2 = st.text_input("اسمي:", value=info.get("name",""), key="mem_name")
    new_city = st.text_input("مدينتي:", value=info.get("city",""), key="mem_city")
    new_goal = st.text_input("هدفي:", value=info.get("goal",""), key="mem_goal")
    new_notes = st.text_area("ملاحظات ذكية:", value=info.get("smart_notes",""), key="mem_notes", height=80)
    if st.button("حفظ ذاكرتي", use_container_width=True):
        new_info = {"name": new_name2, "city": new_city, "goal": new_goal, "smart_notes": new_notes}
        st.session_state.user_info = new_info
        save_memory(new_info)
        st.success("تم حفظ ذاكرتك")

    st.divider()
    st.subheader("💬 محادثاتي")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = f"chat_{uuid.uuid4().hex[:8]}"
        st.session_state.messages = []
        st.rerun()
    titles = get_titles()
    # جلب كل المحادثات
    try:
        all_chats = supabase.table("chats").select("conversation_id").eq("user_id", user_id).execute()
        conv_ids = sorted(list(set([r["conversation_id"] for r in all_chats.data])), reverse=True)
    except:
        conv_ids = [st.session_state.conversation_id]
    for cid in conv_ids[:20]:
        title = titles.get(cid, cid)
        if st.button(f"💬 {title}", key=f"hist_{cid}", use_container_width=True):
            st.session_state.conversation_id = cid
            st.session_state.messages = load_chat()
            st.rerun()

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10 = st.tabs(["💬 دردشة","🎨 صمم موقع","📄 حلل ملف","🔗 حلل رابط","🎬 سيناريو فيديو","🖼️ توليد صور","🔍 بحث عميق","📚 NotebookLM","📊 مستندات","🌐 ترجمة"])

with tab1:
    for i, msg in enumerate(st.session_state.messages):
        show_bubble(msg["role"], msg["content"], msg.get("time", ""), idx=i)

    # --- مربع الإرسال + حفظ العنوان التلقائي ---
    prompt = st.chat_input("اكتب رسالتك هنا...")
    if prompt:
        save_msg("user", prompt)
        st.session_state.messages.append({"role": "user", "content": prompt, "time": now_str()})
        with st.spinner("جالس أفكر..."):
            gpt_prompt = st.session_state.my_gpts.get(st.session_state.active_gpt, "")
            mem = st.session_state.user_info
            full_prompt = f"انت: {gpt_prompt}\nمعلومات عن المستخدم: اسمه {mem.get('name','')}، من {mem.get('city','')}، هدفه {mem.get('goal','')}، ملاحظات: {mem.get('smart_notes','')}\nالمحادثة السابقة:\n{get_history()}\nالمستخدم: {prompt}\nرد بنفس لغة المستخدم:"
            r = ask_gemini(full_prompt)
            if r:
                ans = r.text
                save_msg("assistant", ans)
                st.session_state.messages.append({"role": "assistant", "content": ans, "time": now_str()})
                # --- حفظ العنوان تلقائيا بعد أول رسالة فقط ---
                if len(st.session_state.messages) <= 2:
                    try:
                        t = ask_gemini(f"لخص هذي المحادثة في 3 كلمات فقط بدون علامات: {prompt}")
                        if t and t.text:
                            save_title(st.session_state.conversation_id, t.text.strip()[:40])
                    except: pass
                st.rerun()
            else:
                st.warning("⚠️ السيرفر مضغوط الحين، جرب بعد دقيقة")

with tab2:
    st.header("🎨 صمم موقع - Artifact")
    cam = st.camera_input("صور بالكاميرا")
    up_img = st.file_uploader("أو ارفع صورة", type=["png","jpg","jpeg"], key="web_img")
    idea = st.text_area("وش فكرتك؟", placeholder="مثال: موقع تسجيل جامعي", key="web_idea")
    if st.button("اصنع لي الموقع الحين", use_container_width=True, key="btn_web"):
        file_img = Image.open(cam) if cam is not None else (Image.open(up_img) if up_img is not None else None)
        if file_img is not None:
            r = ask_gemini(["اصنع موقع HTML كامل بنفس تصميم هذي الصورة. أرجع: ---HTML--- [كود]", file_img])
            if r:
                html_code = r.text.split("---HTML---",1)[1].replace("```html","").replace("```","").strip() if "---HTML---" in r.text else r.text
                components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
            else: st.warning("السيرفر مضغوط، جرب بعد دقيقة")
        elif idea.strip():
            html_code = build_website(idea)
            if html_code:
                components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
            else: st.warning("السيرفر مضغوط، جرب بعد دقيقة")
        else: st.warning("ارفع صورة أو اكتب فكرتك")

with tab3:
    st.header("📄 حلل ملف")
    uploaded = st.file_uploader("ارفع ملف", type=["pdf","png","jpg","jpeg","txt","mp4","mov","webm","mp3","wav"], key="file_up")
    voice_msg = st.audio_input("أو سجل صوتك")
    if uploaded is not None: st.write("تم رفع: "+uploaded.name)
    if st.button("حلل الملف / الصوت", use_container_width=True, key="btn_file"):
        with st.spinner("جالس أحلل..."):
            if voice_msg is not None:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp: tmp.write(voice_msg.getvalue()); path=tmp.name
                aud = client.files.upload(file=path)
                while aud.state.name=="PROCESSING": time.sleep(2); aud=client.files.get(name=aud.name)
                r = ask_gemini(["فرغ هذا الصوت نصيا بالعربي", aud]); st.write(r.text if r else "السيرفر مضغوط، جرب بعد دقيقة")
            elif uploaded is not None:
                if uploaded.name.endswith(".pdf"):
                    reader = PyPDF2.PdfReader(uploaded); text="\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                    r = ask_gemini(f"لخص هذا النص بالعربي، مع تذكر المحادثة:\n{get_history()}\nالنص:\n{text[:8000]}"); st.write(r.text if r else "السيرفر مضغوط")
                elif uploaded.type.startswith("image"):
                    r = ask_gemini(["اشرح هذي الصورة بالعربي", Image.open(uploaded)]); st.write(r.text if r else "السيرفر مضغوط")
                else:
                    text = uploaded.read().decode("utf-8", errors="ignore")[:8000]
                    r = ask_gemini(f"لخص هذا النص:\n{text}"); st.write(r.text if r else "السيرفر مضغوط")
            else: st.warning("ارفع ملف أو سجل صوت أولا")

with tab4:
    st.header("🔗 حلل رابط")
    link_input = st.text_input("الصق الرابط:", placeholder="https://example.com")
    link_q = st.selectbox("وش تبي؟", ["كيف أحمي موقعي - حماية دفاعية", "اشرح لي كيف صمموا هذا الموقع", "صمم لي موقع مثله بالضبط", "اشرح + صمم مثله"])
    if st.button("حلل الرابط الحين", use_container_width=True, key="btn_link"):
        if link_input.strip():
            info = search_internet(link_input)
            if "صمم" in link_q:
                html_code = build_website(f"صمم موقع مثل: {link_input} معلومات: {info}"); components.html(html_code, height=600, scrolling=True); st.download_button("حمل الموقع", data=html_code, file_name="like-link.html", mime="text/html")
            else:
                r = ask_gemini(f"اشرح بالعربية البسيطة كيف صمموا هذا الرابط وكيف أحمي موقعي: {link_input} معلومات: {info}"); st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("الصق الرابط أولا")

with tab5:
    st.header("🎬 سيناريو فيديو")
    vp = st.text_area("وش فكرة الفيديو؟", key="video_prompt")
    if st.button("اصنع السيناريو", use_container_width=True, key="btn_video"):
        if vp.strip():
            r = ask_gemini(f"اصنع سيناريو فيديو كامل لفكرة: {vp}. قسمه: العنوان، المشاهد، النص، الموسيقى، الهاشتاقات"); st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("اكتب فكرة الفيديو")

with tab6:
    st.header("🖼️ توليد صور - مثل ChatGPT")
    img_prompt = st.text_input("اوصف الصورة:", placeholder="مثال: شاب في مدينة وقت الغروب")
    if st.button("ولد الصورة", use_container_width=True, key="btn_img"):
        if img_prompt.strip():
            with st.spinner("جالس أولد الصورة..."):
                encoded = urllib.parse.quote(img_prompt)
                img_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
                st.image(img_url, caption=img_prompt); st.success("تم!")
        else: st.warning("اكتب وصف الصورة")

with tab7:
    st.header("🔍 بحث عميق - مثل Gemini")
     deep_q = st.text_input("وش تبي أبحث عنه بعمق؟", placeholder="مثال: أفضل الجامعات للتسجيل 2026")
    if st.button("ابحث بعمق", use_container_width=True, key="btn_deep"):
        if deep_q.strip():
            with st.spinner("جالس أبحث في مصادر كثيرة..."):
                info = search_internet(deep_q)
                r = ask_gemini(f"سوي تقرير بحث عميق كامل عن: {deep_q}. استخدم هذي المصادر: {info}. قسمه: مقدمة، مقارنة، جداول، خلاصة، مصادر"); st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("اكتب موضوع البحث")
with tab8:
    st.header("📚 NotebookLM - ذاكر من ملفاتك فقط")
    nb_file = st.file_uploader("ارفع ملفك", type=["pdf","txt"], key="nb")
    if nb_file is not None:
        if nb_file.name.endswith(".pdf"):
            reader = PyPDF2.PdfReader(nb_file)
            st.session_state.notebook_text = "\n".join([p.extract_text() or "" for p in reader.pages])
        else:
            st.session_state.notebook_text = nb_file.read().decode("utf-8", errors="ignore")
        st.success(f"تم تحميل {len(st.session_state.notebook_text)} حرف")
    nb_q = st.text_input("اسأل عن ملفك فقط:", key="nb_q")
    if st.button("اسأل Notebook", use_container_width=True, key="btn_nb"):
        if st.session_state.notebook_text and nb_q.strip():
            r = ask_gemini(f"جاوب فقط من هذا النص، لا تستخدم معلومات خارجية:\nالنص:\n{st.session_state.notebook_text[:12000]}\nالسؤال: {nb_q}")
            st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("ارفع ملف واكتب سؤال")
with tab9:
    st.header("📊 مستندات - ملخص سريع")
    doc_text = st.text_area("الصق النص هنا:", height=200, key="doc_text")
    if st.button("لخص المستند", use_container_width=True, key="btn_doc"):
        if doc_text.strip():
            r = ask_gemini(f"لخص هذا المستند في نقاط واضحة بالعربي:\n{doc_text[:10000]}")
            st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("الصق النص أولا")

with tab10:
    st.header("🌐 ترجمة")
    tr_text = st.text_area("النص للترجمة:", key="tr_text")
    tr_lang = st.selectbox("إلى:", ["الإنجليزية", "العربية", "الفرنسية", "الإسبانية", "التركية"])
    if st.button("ترجم", use_container_width=True, key="btn_tr"):
        if tr_text.strip():
            r = ask_gemini(f"ترجم هذا النص إلى {tr_lang} بدقة وحافظ على المعنى والنبرة:\n{tr_text}")
            st.write(r.text if r else "السيرفر مضغوط")
        else: st.warning("اكتب النص أولا")    
