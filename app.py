import streamlit as st
from google import genai
from google.genai import types
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, time, datetime, urllib.parse, io, html, re
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

st.set_page_config(page_title="مساعدك الذكي", layout="wide", initial_sidebar_state="expanded")

# ============ مفاتيح ============
try:
    gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
except:
    gemini_client = None
try:
    from groq import Groq
    groq_client = Groq(api_key=st.secrets["GROQ_API_KEY"]) if st.secrets.get("GROQ_API_KEY") else None
except:
    groq_client = None

supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

# ============ تسجيل دخول ============
if "auth_user" not in st.session_state:
    st.session_state.auth_user = None
if st.session_state.auth_user is None:
    st.markdown("<h1 style='text-align:center'>🔒 مساعدك الذكي - تسجيل دخول آمن</h1>", unsafe_allow_html=True)
    tab_login, tab_signup = st.tabs(["دخول", "حساب جديد"])
    with tab_login:
        email = st.text_input("ايميلك:", key="login_email")
        password = st.text_input("كلمة المرور:", type="password", key="login_pass")
        if st.button("دخول", use_container_width=True):
            if not email or not password:
                st.warning("اكتب الايميل وكلمة المرور")
            else:
                try:
                    res = supabase.auth.sign_in_with_password({"email": email.strip(), "password": password})
                    if res.user:
                        st.session_state.auth_user = res.user
                        st.session_state.user_id = str(res.user.id)
                        st.success("تم الدخول ✅")
                        st.rerun()
                except:
                    st.error("ايميل او كلمة مرور غلط")
    with tab_signup:
        email2 = st.text_input("ايميلك:", key="signup_email")
        pass2 = st.text_input("كلمة مرور قوية (8+):", type="password", key="signup_pass")
        if st.button("انشئ حساب", use_container_width=True):
            if len(pass2) < 8:
                st.warning("كلمة المرور لازم 8 حروف على الأقل")
            elif email2 and pass2:
                try:
                    res = supabase.auth.sign_up({"email": email2.strip(), "password": pass2})
                    st.success("تم انشاء الحساب! الحين ادخل من تاب الدخول")
                except Exception as e:
                    st.error(f"خطأ: {e}")
    st.stop()

user_id = st.session_state.user_id
auth_user = st.session_state.auth_user

# ============ حماية ============
if "rate_times" not in st.session_state:
    st.session_state.rate_times = []
def check_rate_limit(limit=20, window=60):
    now = time.time()
    st.session_state.rate_times = [t for t in st.session_state.rate_times if now - t < window]
    if len(st.session_state.rate_times) >= limit:
        return False
    st.session_state.rate_times.append(now)
    return True

def clean_text(text):
    if not isinstance(text, str):
        return ""
    text = re.sub(r'<script.*?</script>', '', text, flags=re.IGNORECASE|re.DOTALL)
    text = re.sub(r'<iframe.*?</iframe>', '', text, flags=re.IGNORECASE|re.DOTALL)
    text = re.sub(r'on\w+\s*=', '', text, flags=re.IGNORECASE)
    return text[:10000]
def safe_display(text):
    return html.escape(text)

def validate_file(uploaded):
    if uploaded is None:
        return False, "مافيه ملف"
    if uploaded.size > 10 * 1024 * 1024:
        return False, "الملف كبير جدا - الحد 10MB"
    allowed = ["pdf", "png", "jpg", "jpeg", "txt"]
    ext = uploaded.name.split(".")[-1].lower()
    if ext not in allowed:
        return False, f"نوع الملف {ext} ممنوع"
    return True, "ok"

# ============ ذكاء ============
def ask_ai(contents, use_groq=False):
    if not check_rate_limit():
        return None, "وصلت للحد - انتظر دقيقة ⏳"
    is_image = isinstance(contents, list)
    if is_image: use_groq = False
    last_groq_err = ""
    last_gemini_err = ""
    if use_groq and groq_client and not is_image:
        groq_models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b", "llama-3.1-8b-instant", "llama-3.3-70b-versatile"]
        for gm in groq_models:
            try:
                txt = contents if isinstance(contents, str) else str(contents)
                r = groq_client.chat.completions.create(model=gm, messages=[{"role": "system", "content": "انت مساعد ذكي، رد بنفس لغة المستخدم"}, {"role": "user", "content": clean_text(txt)[:4000]}], temperature=0.7, max_tokens=2000)
                class F: pass
                f = F(); f.text = r.choices[0].message.content
                return f, None
            except Exception as e:
                last_groq_err = str(e)
                continue
    if gemini_client:
        gemini_models = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-neon", "gemini-4-carbon"]
        for m in gemini_models:
            try:
                resp = gemini_client.models.generate_content(model=m, contents=contents)
                return resp, None
            except Exception as e:
                last_gemini_err = str(e)
                continue
    return None, f"Groq: {last_groq_err} | Gemini: {last_gemini_err}"

def generate_image_gemini(prompt):
    if not check_rate_limit(limit=5, window=60):
        return None, None, "وصلت لحد الصور - انتظر دقيقة"
    prompt = clean_text(prompt)
    if gemini_client:
        try:
            resp = gemini_client.models.generate_content(model="gemini-nano-banana-3", contents=f"Generate an image: {prompt}, high quality", config=types.GenerateContentConfig(response_modalities=['TEXT', 'IMAGE']))
            for part in resp.candidates[0].content.parts:
                if part.inline_data is not None:
                    return Image.open(io.BytesIO(part.inline_data.data)), "gemini", None
        except: pass
    try:
        encoded = urllib.parse.quote(prompt, safe='')
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
        return url, "pollinations", None
    except Exception as e:
        return None, None, str(e)

def generate_video_veo(prompt):
    if not check_rate_limit(limit=3, window=300):
        return None, "وصلت لحد الفيديو - انتظر 5 دقائق"
    try:
        op = gemini_client.models.generate_videos(
            model="veo-3.1-generate-preview",
            prompt=f"3D animated cinematic video, Pixar style, {clean_text(prompt)}, ultra realistic, dramatic lighting, smooth camera movement, 4K",
            config={"aspect_ratio": "16:9"}
        )
        while not op.done:
            time.sleep(10)
            op = gemini_client.operations.get(op)
        if op.response:
            video = op.response.generated_videos[0].video
            data = gemini_client.files.download(file=video)
            return data, None
        return None, "ما تولد الفيديو"
    except Exception as e:
        return None, str(e)

# ============ دوال مساعدة ============
def chat_to_html(messages):
    h = "<html dir='rtl'><head><meta charset='utf-8'><style>body{font-family:Arial;direction:rtl;text-align:right;padding:20px} .user{background:#4285f4;color:white;padding:10px;border-radius:10px;margin:10px 0} .ai{background:#f0f0f0;padding:10px;border-radius:10px;margin:10px 0}</style></head><body><h1>محادثتي</h1>"
    for m in messages:
        cls = "user" if m["role"] == "user" else "ai"
        who = "أنت" if m["role"] == "user" else "المساعد"
        content = html.escape(m["content"]).replace("\n", "<br>")
        h += f"<div class='{cls}'><b>{who}:</b><br>{content}</div>"
    h += "</body></html>"
    return h

def save_website_to_db(title, html_code):
    try:
        supabase.table("my_websites").insert({"user_id": user_id, "title": title, "html_code": html_code[:20000]}).execute()
    except: pass

def load_websites():
    try:
        res = supabase.table("my_websites").select("*").eq("user_id", user_id).order("created_at", desc=True).limit(20).execute()
        return res.data or []
    except: return []

def now_str():
    return datetime.datetime.utcnow().strftime("%I:%M %p")

def load_memory():
    try:
        res = supabase.table("user_memory").select("*").eq("user_id", user_id).execute()
        if res.data:
            d = res.data[0]
            return {"name": d.get("name", ""), "city": d.get("city", ""), "goal": d.get("goal", ""), "smart_notes": d.get("smart_notes", "")}
    except: pass
    return {"name": "", "city": "", "goal": "", "smart_notes": ""}

def save_memory(info):
    try:
        supabase.table("user_memory").upsert({"user_id": user_id, "name": info.get("name", ""), "city": info.get("city", ""), "goal": info.get("goal", ""), "smart_notes": info.get("smart_notes", "")}).execute()
    except: pass

def load_custom_gpts():
    d = {"مساعد عام": "انت مساعد ذكي، رد بنفس لغة المستخدم", "كاتب محترف": "انت كاتب محترف، اكتب نصوص طبيعية", "مبرمج": "انت مبرمج محترف، اكتب كود نظيف", "مدرس": "انت مدرس، علم خطوة خطوة", "مستشار جامعي": "انت مستشار تسجيل جامعي", "باحث عميق": "انت باحث عميق، سوي تقرير كامل", "مترجم": "انت مترجم محترف"}
    try:
        res = supabase.table("user_gpts").select("*").eq("user_id", user_id).execute()
        for r in res.data:
            d[r["name"]] = r["prompt"]
    except: pass
    return d

def save_custom_gpt(name, prompt):
    try:
        supabase.table("user_gpts").delete().eq("user_id", user_id).eq("name", name).execute()
        supabase.table("user_gpts").insert({"user_id": user_id, "name": name, "prompt": prompt}).execute()
    except: pass

if "theme" not in st.session_state: st.session_state.theme = "dark"
if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "user_info" not in st.session_state: st.session_state.user_info = load_memory()
if "my_gpts" not in st.session_state: st.session_state.my_gpts = load_custom_gpts()
if "active_gpt" not in st.session_state: st.session_state.active_gpt = "مساعد عام"
if "notebook_text" not in st.session_state: st.session_state.notebook_text = ""
if "use_groq" not in st.session_state: st.session_state.use_groq = False
if "last_website" not in st.session_state: st.session_state.last_website = ""
if "last_website_title" not in st.session_state: st.session_state.last_website_title = ""
if "reply_to" not in st.session_state: st.session_state.reply_to = ""

bg = "linear-gradient(180deg,#0f1226 0%,#131a2a 50%,#0b141a 100%)" if st.session_state.theme == "dark" else "#ffffff"
st.markdown(f"<style>.stApp{{background:{bg} !important}} .top-header{{background:linear-gradient(90deg,#4285f4,#9b72cb,#d96570);-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:30px;font-weight:800;text-align:center}}</style>", unsafe_allow_html=True)
st.markdown('<div class="top-header">✨ مساعدك الذكي</div>', unsafe_allow_html=True)
st.session_state.use_groq = st.toggle("⚡ Groq السريع", value=st.session_state.use_groq)

def load_chat():
    try:
        res = supabase.table("chats").select("*").eq("user_id", user_id).eq("conversation_id", st.session_state.conversation_id).order("id").limit(100).execute()
        return [{"role": r["role"], "content": r["content"]} for r in res.data]
    except: return []
def save_msg(role, content):
    try:
        supabase.table("chats").insert({"user_id": user_id, "conversation_id": st.session_state.conversation_id, "role": role, "content": clean_text(content), "time": now_str()}).execute()
    except: pass
def get_history():
    h = ""
    for m in st.session_state.messages[-20:]:
        who = "المستخدم" if m["role"] == "user" else "المساعد"
        h += f"\n{who}: {clean_text(m['content'])}\n"
    return h
def search_internet(q):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(clean_text(q), max_results=8))
            return "\n".join([r["title"] + ": " + r["body"] for r in results])
    except: return ""
def build_website(idea):
    r, err = ask_ai(f"فكرة: {clean_text(idea)}. اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب. أرجع: ---HTML--- [كود]")
    if r is None: return "", err
    txt = r.text
    html_code = txt.split("---HTML---", 1)[1] if "---HTML---" in txt else txt
    return html_code.replace("```html", "").replace("```", "").strip(), None

if not st.session_state.messages:
    st.session_state.messages = load_chat()

# ============ القائمة الجانبية ============
with st.sidebar:
    st.markdown("### 👤 حسابي")
    st.write(f"📧 {auth_user.email}")
    st.caption("حسابك محمي ✅")
    if st.button("🚪 تسجيل خروج", use_container_width=True):
        try: supabase.auth.sign_out()
        except: pass
        st.session_state.auth_user = None
        st.session_state.messages = []
        st.rerun()
    if st.button("🌙 ليلي / ☀️ نهاري", use_container_width=True):
        st.session_state.theme = "light" if st.session_state.theme == "dark" else "dark"
        st.rerun()
    st.divider()
    st.header("⚙️ الإعدادات")
    st.session_state.active_gpt = st.selectbox("اختر المساعد:", list(st.session_state.my_gpts.keys()))
    with st.expander("➕ اصنع مساعد جديد"):
        nn = st.text_input("اسم المساعد:", key="new_gpt_name")
        np = st.text_area("تعليمات:", key="new_gpt_prompt")
        if st.button("حفظ المساعد"):
            if nn.strip() and np.strip():
                st.session_state.my_gpts[nn] = np
                save_custom_gpt(nn, np)
                st.session_state.active_gpt = nn
                st.success("تم!")
                st.rerun()
    st.divider()
    st.subheader("🧠 ذاكرتي")
    info = st.session_state.user_info
    n2 = st.text_input("اسمي:", value=info.get("name", ""))
    c2 = st.text_input("مدينتي:", value=info.get("city", ""))
    g2 = st.text_input("هدفي:", value=info.get("goal", ""))
    notes = st.text_area("ملاحظات:", value=info.get("smart_notes", ""))
    if st.button("حفظ ذاكرتي"):
        st.session_state.user_info = {"name": n2, "city": c2, "goal": g2, "smart_notes": notes}
        save_memory(st.session_state.user_info)
        st.success("تم")
    st.divider()
    st.subheader("💬 محادثاتي")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id = f"chat_{uuid.uuid4().hex[:8]}"
        st.session_state.messages = []
        st.rerun()
    if st.session_state.messages:
        html_chat = chat_to_html(st.session_state.messages)
        st.download_button("📄 حمل المحادثة", data=html_chat, file_name=f"chat_{st.session_state.conversation_id}.html", mime="text/html", use_container_width=True)
    st.divider()
    st.subheader("🌐 مواقعي المحفوظة")
    sites = load_websites()
    if sites:
        for s in sites[:10]:
            title = s.get("title", "موقع")[:30]
            if st.button(f"🌐 {title}", key=f"site_{s.get('id', title)}_{str(s.get('created_at',''))[:10]}", use_container_width=True):
                st.session_state.last_website = s.get("html_code", "")
                st.session_state.last_website_title = title
                st.rerun()
    else:
        st.caption("لسه ما حفظت أي موقع")

# ============ 11 تاب ============
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10, tab11 = st.tabs(["💬 دردشة", "🎨 صمم موقع", "📄 حلل ملف", "🔗 حلل رابط", "🎬 سيناريو فيديو", "🖼️ توليد صور", "🔍 بحث عميق", "📚 NotebookLM", "📊 مستندات", "🌐 ترجمة", "🎥 فيديو 3D"])

with tab1:
    if st.session_state.get("reply_to"):
        st.info(f"↩️ بترد على: {st.session_state.reply_to[:100]}...")
        if st.button("❌ الغاء الرد"):
            st.session_state.reply_to = ""
            st.rerun()
    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            safe_copy = msg["content"].replace("`", "").replace("\\", "").replace("'", "").replace('"', "").replace("\n", " ")[:4000]
            col1, col2, col3 = st.columns([1, 1, 8])
            with col1:
                components.html(f"""<button onclick="navigator.clipboard.writeText(`{safe_copy}`); this.innerText='✅ تم'; setTimeout(()=>{{this.innerText='📋 نسخ'}},1500)" style="background:#2a2f45;color:white;border:1px solid #444;border-radius:20px;padding:4px 10px;font-size:12px;cursor:pointer;">📋 نسخ</button>""", height=32)
            with col2:
                if st.button("↩️ رد", key=f"reply_{idx}_{msg['role']}"):
                    st.session_state.reply_to = msg["content"][:500]
                    st.rerun()
            st.divider()
    st.write("📎 ارفع من الاستوديو:")
    choice = st.radio("من وين تبي؟", ["🖼️🎬 من الاستوديو (صورة أو فيديو)", "📷 من الكاميرا"], horizontal=True, key="media_choice")

    up = None
    if choice == "📷 من الكاميرا":
        up = st.camera_input("التقط صورة", key="cam_input")
        up_q = st.text_input("وش تبي أسوي فيها؟", placeholder="مثال: اشرح لي وش فيها", key="cam_q")
    else:
        # زر يفتح الاستوديو - فيه صور وفيديو
        components.html("""
            <input type="file" id="gal" accept="image/*,video/*" style="display:none">
            <button onclick="document.getElementById('gal').click()" style="width:100%;padding:12px;background:#4285f4;color:white;border:none;border-radius:10px;font-size:16px;">🖼️🎬 اضغط هنا - الاستوديو (صورة أو فيديو)</button>
            <p style="text-align:center;color:#aaa;font-size:13px;">بيفتح لك الاستوديو، فيه الصور والفيديو مع بعض</p>
        """, height=80)
        st.info("لما يفتح لك الاختيار، اضغط على (الصور / المعرض / Gallery) - بتلاقي فيها الصور والفيديو")
        up = st.file_uploader("اختر من الاستوديو:", type=["png", "jpg", "jpeg", "webp", "mp4", "mov"], key="chat_upload2", label_visibility="collapsed")
        up_q = st.text_input("وش تبي أسوي فيها؟", placeholder="مثال: اشرح لي وش فيها", key="chat_upload_q2")

    if up is not None:
        if up.type.startswith("image"):
            st.image(up, width=300)
        elif up.type.startswith("video"):
            st.video(up)
        if st.button("📤 ارسلها للمساعد", use_container_width=True, key="btn_send_media2"):
            q = up_q.strip() if up_q.strip() else "اشرح لي وش في هذي الصورة / الفيديو بالتفصيل بالعربي"
            with st.spinner("جالس أشوف..."):
                try:
                    if up.type.startswith("image"):
                        img = Image.open(up)
                        r, err = ask_ai([clean_text(q), img])
                    else:
                        tmp_path = f"/tmp/{up.name}"
                        with open(tmp_path, "wb") as f:
                            f.write(up.getbuffer())
                        vid_file = gemini_client.files.upload(file=tmp_path)
                        r, err = ask_ai([clean_text(q), vid_file])
                    if r:
                        st.session_state.messages.append({"role": "user", "content": f"📎 [رفع] {q}"})
                        save_msg("user", f"📎 [رفع] {q}")
                        save_msg("assistant", r.text)
                        st.session_state.messages.append({"role": "assistant", "content": r.text})
                        st.rerun()
                    else:
                        st.error(f"❌ {err}")
                except Exception as e:
                    st.error(f"خطأ: {e}")
    prompt = st.chat_input("اكتب رسالتك هنا...")
    if prompt:
        reply_context = ""
        if st.session_state.get("reply_to"):
            reply_context = f"\nالمستخدم يرد على هذه الرسالة: {st.session_state.reply_to}\n"
            st.session_state.reply_to = ""
        hist = get_history()
        st.session_state.messages.append({"role": "user", "content": clean_text(prompt)})
        save_msg("user", prompt)
        with st.spinner("جالس أفكر..."):
            gpt_prompt = st.session_state.my_gpts.get(st.session_state.active_gpt, "")
            mem = st.session_state.user_info
            full = f"انت: {gpt_prompt}\nمعلومات: {mem.get('name','')} من {mem.get('city','')} هدفه {mem.get('goal','')}\nالتاريخ:\n{hist}\n{reply_context}\nالمستخدم: {clean_text(prompt)[:4000]}\nرد بنفس لغة المستخدم:"
            r, err = ask_ai(full, use_groq=st.session_state.use_groq)
            if r:
                save_msg("assistant", r.text)
                st.session_state.messages.append({"role": "assistant", "content": r.text})
                st.rerun()
            else:
                st.error(f"❌ {err}")

with tab2:
    st.header("🎨 صمم موقع")
    if st.session_state.last_website:
        st.success(f"عرض: {st.session_state.last_website_title}")
        components.html(st.session_state.last_website, height=600, scrolling=True)
        st.download_button("حمل هذا الموقع", data=st.session_state.last_website, file_name="website.html", mime="text/html")
        if st.button("عرض موقع جديد"):
            st.session_state.last_website = ""
            st.rerun()
    idea = st.text_area("وش فكرتك؟", placeholder="مثال: موقع تسجيل جامعي", key="web_idea")
    if st.button("اصنع لي الموقع الحين", use_container_width=True, key="btn_web"):
        if idea.strip():
            html_code, err = build_website(idea)
            if html_code:
                st.session_state.last_website = html_code
                st.session_state.last_website_title = idea[:30]
                save_website_to_db(idea[:50], html_code)
                components.html(html_code, height=600, scrolling=True)
                st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
                st.success("تم حفظ الموقع ✅")
            else:
                st.error(f"❌ {err}")

with tab3:
    st.header("📄 حلل ملف")
    uploaded = st.file_uploader("ارفع ملف (حد 10MB)", type=["pdf", "png", "jpg", "jpeg", "txt"], key="file_up")
    if st.button("حلل الملف", use_container_width=True, key="btn_file"):
        if uploaded is not None:
            ok, msg = validate_file(uploaded)
            if not ok:
                st.error(f"❌ {msg}")
            else:
                with st.spinner("جالس أحلل..."):
                    if uploaded.name.endswith(".pdf"):
                        reader = PyPDF2.PdfReader(uploaded)
                        text = "\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                        r, err = ask_ai(f"لخص هذا النص بالعربي:\n{clean_text(text)[:8000]}")
                        st.write(r.text if r else f"خطأ: {err}")
                    elif uploaded.type.startswith("image"):
                        r, err = ask_ai(["اشرح هذي الصورة بالعربي", Image.open(uploaded)])
                        st.write(r.text if r else f"خطأ: {err}")
                    else:
                        text = uploaded.read().decode("utf-8", errors="ignore")[:8000]
                        r, err = ask_ai(f"لخص هذا النص:\n{clean_text(text)}")
                        st.write(r.text if r else f"خطأ: {err}")

with tab4:
    st.header("🔗 حلل رابط")
    link_input = st.text_input("الصق الرابط:")
    link_q = st.selectbox("وش تبي؟", ["كيف أحمي موقعي", "اشرح لي كيف صمموا هذا الموقع", "صمم لي موقع مثله بالضبط"])
    if st.button("حلل الرابط الحين", use_container_width=True, key="btn_link"):
        if link_input.strip():
            if not link_input.startswith("http"):
                st.error("الرابط لازم يبدأ بـ http")
            else:
                info = search_internet(link_input)
                if "صمم" in link_q:
                    html_code, err = build_website(f"صمم موقع مثل: {link_input} معلومات: {info}")
                    if html_code:
                        save_website_to_db(f"مثل {link_input[:30]}", html_code)
                        components.html(html_code, height=600, scrolling=True)
                    else:
                        st.error(f"خطأ: {err}")
                else:
                    r, err = ask_ai(f"اشرح كيف صمموا هذا الرابط وكيف أحمي موقعي: {clean_text(link_input)} معلومات: {info}")
                    st.write(r.text if r else f"خطأ: {err}")

with tab5:
    st.header("🎬 سيناريو فيديو")
    vp = st.text_area("وش فكرة الفيديو؟", key="video_prompt")
    if st.button("اصنع السيناريو", use_container_width=True, key="btn_video"):
        if vp.strip():
            r, err = ask_ai(f"اصنع سيناريو فيديو كامل لفكرة: {clean_text(vp)}")
            st.write(r.text if r else f"خطأ: {err}")

with tab6:
    st.header("🖼️ توليد صور - Gemini حقيقي")
    img_prompt = st.text_input("اوصف الصورة:", placeholder="مثال: شاب في مدينة وقت الغروب")
    if st.button("ولد الصورة بـ Gemini", use_container_width=True, key="btn_img"):
        if img_prompt.strip():
            with st.spinner("جالس أولد الصورة..."):
                result, source, err = generate_image_gemini(img_prompt)
                if result is not None:
                    if source == "gemini":
                        st.image(result, caption=img_prompt)
                        st.success("تم بـ Gemini ✅")
                        buf = io.BytesIO()
                        result.save(buf, format="PNG")
                        st.download_button("حمل الصورة", data=buf.getvalue(), file_name="image.png", mime="image/png")
                    else:
                        st.image(result, caption=f"{img_prompt} - Pollinations")
                        st.info("Gemini كان مضغوط، استخدمت البديل")
                else:
                    st.error(f"خطأ: {err}")

with tab7:
    st.header("🔍 بحث عميق")
    deep_q = st.text_input("وش تبي أبحث عنه بعمق؟")
    if st.button("ابحث بعمق", use_container_width=True, key="btn_deep"):
        if deep_q.strip():
            info = search_internet(deep_q)
            r, err = ask_ai(f"سوي تقرير بحث عميق عن: {clean_text(deep_q)}. المصادر: {info}")
            st.write(r.text if r else f"خطأ: {err}")

with tab8:
    st.header("📚 NotebookLM")
    nb_file = st.file_uploader("ارفع ملفك", type=["pdf", "txt"], key="nb")
    if nb_file is not None:
        ok, msg = validate_file(nb_file)
        if not ok:
            st.error(msg)
        else:
            if nb_file.name.endswith(".pdf"):
                reader = PyPDF2.PdfReader(nb_file)
                st.session_state.notebook_text = "\n".join([p.extract_text() or "" for p in reader.pages])
            else:
                st.session_state.notebook_text = nb_file.read().decode("utf-8", errors="ignore")
            st.success(f"تم تحميل {len(st.session_state.notebook_text)} حرف")
    nb_q = st.text_input("اسأل عن ملفك فقط:", key="nb_q")
    if st.button("اسأل Notebook", use_container_width=True, key="btn_nb"):
        if st.session_state.notebook_text and nb_q.strip():
            r, err = ask_ai(f"جاوب فقط من هذا النص:\n{st.session_state.notebook_text[:12000]}\nالسؤال: {clean_text(nb_q)}")
            st.write(r.text if r else f"خطأ: {err}")

with tab9:
    st.header("📊 مستندات")
    doc_text = st.text_area("الصق النص هنا:", height=200, key="doc_text")
    if st.button("لخص المستند", use_container_width=True, key="btn_doc"):
        if doc_text.strip():
            r, err = ask_ai(f"لخص هذا المستند في نقاط واضحة بالعربي:\n{clean_text(doc_text)[:10000]}")
            if r:
                st.write(r.text)
            else:
                st.error(f"خطأ: {err}")

with tab10:
    st.header("🌐 ترجمة")
    tr_text = st.text_area("النص للترجمة:", key="tr_text")
    tr_lang = st.selectbox("إلى:", ["الإنجليزية", "العربية", "الفرنسية", "الإسبانية", "التركية"])
    if st.button("ترجم", use_container_width=True, key="btn_tr"):
        if tr_text.strip():
            r, err = ask_ai(f"ترجم هذا النص إلى {tr_lang} بدقة:\n{clean_text(tr_text)}")
            if r:
                st.write(r.text)
            else:
                st.error(f"خطأ: {err}")

with tab11:
    st.header("🎥 أنشئ فيديو 3D مذهل")
    st.info("اكتب فكرة الفيديو، و Veo بيولده لك في 1-2 دقيقة")
    vid_prompt = st.text_area("اوصف الفيديو:", placeholder="مثال: شاب يطير فوق مدينة مستقبلية وقت الغروب، ستايل Pixar", key="vid_prompt")
    vid_style = st.selectbox("ستايل الفيديو:", ["Pixar 3D", "Anime 3D", "واقعي Realistic", "كرتون"])
    if st.button("🎬 أنشئ الفيديو 3D", use_container_width=True, key="btn_vid3d"):
        if vid_prompt.strip():
            full_prompt = f"{vid_prompt} - style: {vid_style}"
            with st.spinner("جالس أولد الفيديو 3D... ممكن ياخذ 1-2 دقيقة، لا تسكر الصفحة..."):
                data, err = generate_video_veo(full_prompt)
                if data:
                    st.video(data)
                    st.success("تم ✅")
                    st.download_button("📥 حمل الفيديو", data=data, file_name="video_3d.mp4", mime="video/mp4")
                else:
                    st.error(f"❌ {err}")
                    st.warning("لو طلع خطأ Billing، معناها Veo يحتاج حساب مدفوع - جرب توليد الصور في tab6 وحولها فيديو في CapCut")
        else:
            st.warning("اكتب فكرة الفيديو أولا")
