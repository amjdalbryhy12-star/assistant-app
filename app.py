import streamlit as st
from google import genai
from google.genai import types
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, time, datetime, urllib.parse, io, html, re
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

st.set_page_config(page_title="مساعدك الذكي - آمن", layout="wide")

# ============ 1. اتصال آمن - المفاتيح من Secrets فقط ============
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

# ============ 2. حماية 1: تسجيل دخول حقيقي ============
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
                except Exception as e:
                    st.error("ايميل او كلمة مرور غلط")
                    # تسجيل محاولة فاشلة
                    try:
                        supabase.table("security_logs").insert({"action": "login_failed", "ip": email}).execute()
                    except: pass
    with tab_signup:
        email2 = st.text_input("ايميلك:", key="signup_email")
        pass2 = st.text_input("كلمة مرور قوية (8+):", type="password", key="signup_pass")
        if st.button("انشئ حساب", use_container_width=True):
            if len(pass2) < 8:
                st.warning("كلمة المرور لازم 8 حروف على الأقل")
            elif email2 and pass2:
                try:
                    res = supabase.auth.sign_up({"email": email2.strip(), "password": pass2})
                    st.success("تم انشاء الحساب! روح ايميلك وفعله وبعدين ادخل")
                except Exception as e:
                    st.error(f"خطأ: {e}")
    st.stop()

user_id = st.session_state.user_id
auth_user = st.session_state.auth_user

# ============ 3. حماية 2: Rate Limiting - 20 رسالة في الدقيقة ============
if "rate_times" not in st.session_state:
    st.session_state.rate_times = []

def check_rate_limit(limit=20, window=60):
    now = time.time()
    # احذف الطلبات القديمة
    st.session_state.rate_times = [t for t in st.session_state.rate_times if now - t < window]
    if len(st.session_state.rate_times) >= limit:
        return False
    st.session_state.rate_times.append(now)
    return True

# ============ 4. حماية 3: تنظيف النصوص من XSS ============
def clean_text(text):
    if not isinstance(text, str):
        return ""
    # امسح وسوم script و iframe
    text = re.sub(r'<script.*?</script>', '', text, flags=re.IGNORECASE|re.DOTALL)
    text = re.sub(r'<iframe.*?</iframe>', '', text, flags=re.IGNORECASE|re.DOTALL)
    text = re.sub(r'on\w+\s*=', '', text, flags=re.IGNORECASE)
    # حدد الطول - منع هجوم الحجم الكبير
    return text[:10000]

def safe_display(text):
    return html.escape(text)

# ============ 5. حماية 4: فحص الملفات - النوع والحجم ============
def validate_file(uploaded):
    if uploaded is None:
        return False, "مافيه ملف"
    # الحجم - 10MB كحد أقصى
    if uploaded.size > 10 * 1024 * 1024:
        return False, "الملف كبير جدا - الحد 10MB"
    # النوع المسموح فقط
    allowed = ["pdf", "png", "jpg", "jpeg", "txt"]
    ext = uploaded.name.split(".")[-1].lower()
    if ext not in allowed:
        return False, f"نوع الملف {ext} ممنوع - المسموح: pdf, png, jpg, txt"
    # منع ملفات exe
    if ext in ["exe", "bat", "sh", "js"]:
        return False, "ملف تنفيذي ممنوع"
    return True, "ok"

# ============ 6. دالة الذكاء - القوائم الأحدث ============
def ask_ai(contents, use_groq=False):
    # حماية: لو تجاوز الحد، ارفض
    if not check_rate_limit():
        return None, "وصلت للحد - انتظر دقيقة ⏳"
    is_image = isinstance(contents, list)
    if is_image: use_groq = False
    last_groq_err = ""
    last_gemini_err = ""
    if use_groq and groq_client and not is_image:
        groq_models = [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
            "llama-3.1-8b-instant",
            "llama-3.3-70b-versatile"
        ]
        for gm in groq_models:
            try:
                txt = contents if isinstance(contents, str) else str(contents)
                r = groq_client.chat.completions.create(
                    model=gm,
                    messages=[
                        {"role": "system", "content": "انت مساعد ذكي، رد بنفس لغة المستخدم"},
                        {"role": "user", "content": clean_text(txt)[:4000]}
                    ],
                    temperature=0.7, max_tokens=2000
                )
                class F: pass
                f = F(); f.text = r.choices[0].message.content
                return f, None
            except Exception as e:
                last_groq_err = str(e)
                continue
    if gemini_client:
        gemini_models = [
            "gemini-4-hydrogen",
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-4-neon",
            "gemini-4-carbon"
        ]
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
        return None, None, "وصلت لحد توليد الصور - انتظر دقيقة"
    prompt = clean_text(prompt)
    if gemini_client:
        try:
            resp = gemini_client.models.generate_content(
                model="gemini-nano-banana-3",
                contents=f"Generate an image: {prompt}, high quality",
                config=types.GenerateContentConfig(response_modalities=['TEXT', 'IMAGE'])
            )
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

# ============ باقي التطبيق - نفس اللي عندك ============
if "theme" not in st.session_state: st.session_state.theme = "dark"
if "conversation_id" not in st.session_state: st.session_state.conversation_id = "chat_1"
if "messages" not in st.session_state: st.session_state.messages = []
if "use_groq" not in st.session_state: st.session_state.use_groq = False

st.markdown("<h1 style='text-align:center'>✨ مساعدك الذكي - النسخة الآمنة</h1>", unsafe_allow_html=True)
st.success(f"مرحبا {auth_user.email} ✅ | حسابك محمي")
if st.button("تسجيل خروج"):
    try: supabase.auth.sign_out()
    except: pass
    st.session_state.auth_user = None
    st.rerun()

st.session_state.use_groq = st.toggle("⚡ Groq السريع", value=st.session_state.use_groq)

def now_str():
    return datetime.datetime.utcnow().strftime("%I:%M %p")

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

if not st.session_state.messages:
    st.session_state.messages = load_chat()

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["💬 دردشة", "🎨 صمم موقع", "📄 حلل ملف", "🔗 حلل رابط", "🖼️ توليد صور", "🌐 ترجمة"])

with tab1:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(safe_display(msg["content"]))
    prompt = st.chat_input("اكتب رسالتك هنا...")
    if prompt:
        prompt = clean_text(prompt)
        if len(prompt) < 1:
            st.warning("اكتب شي")
        else:
            hist = get_history()
            st.session_state.messages.append({"role": "user", "content": prompt})
            save_msg("user", prompt)
            with st.spinner("جالس أفكر..."):
                full = f"انت مساعد ذكي. التاريخ:\n{hist}\nالمستخدم: {prompt[:4000]}\nرد بنفس لغة المستخدم:"
                r, err = ask_ai(full, use_groq=st.session_state.use_groq)
                if r:
                    save_msg("assistant", r.text)
                    st.session_state.messages.append({"role": "assistant", "content": r.text})
                    st.rerun()
                else:
                    st.error(f"❌ {err}")

with tab2:
    st.header("🎨 صمم موقع")
    idea = st.text_area("وش فكرتك؟", placeholder="مثال: موقع تسجيل جامعي", key="web_idea")
    if st.button("اصنع لي الموقع", use_container_width=True):
        if idea.strip():
            idea_clean = clean_text(idea)
            with st.spinner("جالس أصمم..."):
                r, err = ask_ai(f"فكرة: {idea_clean}. اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب. أرجع: ---HTML--- [كود]")
                if r:
                    txt = r.text
                    html_code = txt.split("---HTML---", 1)[1] if "---HTML---" in txt else txt
                    html_code = html_code.replace("```html", "").replace("```", "").strip()
                    # حماية: امسح سكربتات خبيثة من الموقع المولد
                    html_code = re.sub(r'<script[^>]*src\s*=\s*["\']http', '<!-- blocked script ', html_code, flags=re.IGNORECASE)
                    components.html(html_code, height=600, scrolling=True)
                    st.download_button("حمل الموقع", data=html_code, file_name="website.html", mime="text/html")
                    try:
                        supabase.table("my_websites").insert({"user_id": user_id, "title": idea_clean[:50], "html_code": html_code[:20000]}).execute()
                    except: pass
                    st.success("تم ✅")
                else:
                    st.error(f"خطأ: {err}")

with tab3:
    st.header("📄 حلل ملف - آمن")
    uploaded = st.file_uploader("ارفع ملف (حد 10MB)", type=["pdf", "png", "jpg", "jpeg", "txt"], key="file_up")
    if st.button("حلل الملف", use_container_width=True):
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
    if st.button("حلل الرابط", use_container_width=True):
        if link_input.strip():
            # حماية: تأكد انه رابط حقيقي
            if not link_input.startswith("http"):
                st.error("الرابط لازم يبدأ بـ http")
            else:
                info = search_internet(clean_text(link_input))
                r, err = ask_ai(f"اشرح كيف صمموا هذا الرابط: {clean_text(link_input)} معلومات: {info}")
                st.write(r.text if r else f"خطأ: {err}")

with tab5:
    st.header("🖼️ توليد صور")
    img_prompt = st.text_input("اوصف الصورة:", placeholder="مثال: شاب في مدينة وقت الغروب")
    if st.button("ولد الصورة", use_container_width=True):
        if img_prompt.strip():
            with st.spinner("جالس أولد الصورة..."):
                result, source, err = generate_image_gemini(img_prompt)
                if result is not None:
                    if source == "gemini":
                        st.image(result, caption=img_prompt)
                        st.success("تم بـ Gemini ✅")
                    else:
                        st.image(result, caption=f"{img_prompt} - Pollinations")
                else:
                    st.error(f"خطأ: {err}")

with tab6:
    st.header("🌐 ترجمة")
    tr_text = st.text_area("النص للترجمة:", key="tr_text")
    tr_lang = st.selectbox("إلى:", ["الإنجليزية", "العربية", "الفرنسية", "الإسبانية", "التركية"])
    if st.button("ترجم", use_container_width=True):
        if tr_text.strip():
            r, err = ask_ai(f"ترجم هذا النص إلى {tr_lang} بدقة:\n{clean_text(tr_text)}")
            st.write(r.text if r else f"خطأ: {err}")
