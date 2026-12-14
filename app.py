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

# ===== شريط واتساب ثابت تحت - جديد =====
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] { padding-bottom: 180px !important; }
.wa-bar { position: fixed !important; bottom: 0 !important; left: 0 !important; right: 0 !important; background: #202c33 !important; padding: 10px 8px 18px 8px !important; z-index: 999999 !important; border-top: 1px solid #333 !important; }
.wa-bar input { background: #2a3942 !important; color: white !important; border-radius: 25px !important; }
.wa-bar button { background: #00a884 !important; color: white !important; border-radius: 50% !important; }
</style>
""", unsafe_allow_html=True)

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
        gemini_models = ["gemini-2.0-flash", "gemini-1.5-flash"]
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
            resp = gemini_client.models.generate_content(model="gemini-2.0-flash-preview-image-generation", contents=f"Generate an image: {prompt}, high quality", config=types.GenerateContentConfig(response_modalities=['TEXT', 'IMAGE']))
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
        op = gemini_client.models.generate_videos(model="veo-3.1-generate-preview", prompt=f"3D animated cinematic video, Pixar style, {clean_text(prompt)}, ultra realistic, dramatic lighting, smooth camera movement, 4K", config={"aspect_ratio": "16:9"})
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
if "show_upload" not in st.session_state: st.session_state.show_upload = None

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

    if st.session_state.get("show_upload") == "gallery":
        st.write("🖼️🎬 الاستوديو - صورة أو فيديو:")
        up = st.file_uploader("اختر من الاستوديو:", type=["png", "jpg", "jpeg", "webp", "mp4", "mov"], key="bar_gallery")
        if up is not None:
            if up.type.startswith("image"):
                st.image(up, width=300)
            else:
                st.video(up)
            q_media = st.text_input("وش تبي أسوي فيها؟", key="bar_q_gallery")
            if st.button("📤 ارسلها", use_container_width=True, key="bar_send_media"):
                q = q_media.strip() if q_media.strip() else "اشرح لي وش فيها بالتفصيل بالعربي"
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
                            st.session_state.show_upload = None
                            st.rerun()
                        else:
                            st.error(f"❌ {err}")
                    except Exception as e:
                        st.error(f"خطأ: {e}")
    if st.session_state.get("show_upload") == "cam":
        st.write("📷 الكاميرا:")
        up_cam = st.camera_input("التقط", key="bar_cam_input")
        if up_cam is not None:
            st.image(up_cam, width=300)
            q_cam = st.text_input("وش تبي أسوي فيها؟", key="bar_q_cam")
            if st.button("📤 ارسلها", use_container_width=True, key="bar_send_cam"):
                q = q_cam.strip() if q_cam.strip() else "اشرح لي وش فيها بالتفصيل بالعربي"
                with st.spinner("جالس أشوف..."):
                    img = Image.open(up_cam)
                    r, err = ask_ai([clean_text(q), img])
                    if r:
                        st.session_state.messages.append({"role": "user", "content": f"📷 [كاميرا] {q}"})
                        save_msg("user", f"📷 [كاميرا] {q}")
                        save_msg("assistant", r.text)
                        st.session_state.messages.append({"role": "assistant", "content": r.text})
                        st.session_state.show_upload = None
                        st.rerun()
                    else:
                        st.error(f"❌ {err}")
    if st.session_state.get("show_upload") == "voice":
        st.write("🎤 سجل صوتك:")
        voice = st.audio_input("اضغط للتسجيل", key="voice_input")
        if voice is not None:
            st.audio(voice)
            if st.button("📤 ارسل الصوت", use_container_width=True, key="bar_send_voice"):
                with st.spinner("جالس أسمعك..."):
                    try:
                        tmp_voice = f"/tmp/voice_{int(time.time())}.wav"
                        with open(tmp_voice, "wb") as f:
                            f.write(voice.getbuffer())
                        voice_file = gemini_client.files.upload(file=tmp_voice)
                        r, err = ask_ai(["حول هذا الصوت لنص بالعربي، وبعدين رد عليه كمساعد ذكي", voice_file])
                        if r:
                            st.session_state.messages.append({"role": "user", "content": "🎤 [رسالة صوتية]"})
                            save_msg("user", "🎤 [رسالة صوتية]")
                            save_msg("assistant", r.text)
                            st.session_state.messages.append({"role": "assistant", "content": r.text})
                            st.session_state.show_upload = None
                            st.rerun()
                        else:
                            st.error(f"❌ {err}")
                    except Exception as e:
                        st.error(f"خطأ: {e}")

    # ===== شريط واتساب - ثابت تحت =====
    col_write, col_attach, col_cam, col_mic, col_send = st.columns([6, 1, 1, 1, 1])
    with col_write:
        prompt = st.text_input("مراسلة", placeholder="مراسلة...", key="wa_input", label_visibility="collapsed")
    with col_attach:
        if st.button("📎", use_container_width=True, key="wa_attach"):
            st.session_state.show_upload = "gallery"
            st.rerun()
    with col_cam:
        if st.button("📷", use_container_width=True, key="wa_cam"):
            st.session_state.show_upload = "cam"
            st.rerun()
    with col_mic:
        if st.button("🎤", use_container_width=True, key="wa_mic"):
            st.session_state.show_upload = "voice"
            st.rerun()
    with col_send:
        send_wa = st.button("➤", use_container_width=True, key="wa_send")
    if send_wa and prompt and prompt.strip() != "":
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
    idea = st.text_input("وش فكرة موقعك؟", key="site_idea")
    if st.button("صمم لي الموقع", use_container_width=True):
        with st.spinner("جالس أصمم..."):
            code, err = build_website(idea)
            if code:
                st.session_state.last_website = code
                st.session_state.last_website_title = idea[:30]
                save_website_to_db(idea[:30], code)
                st.success("تم!")
            else:
                st.error(err)
    if st.session_state.last_website:
        components.html(st.session_state.last_website, height=600, scrolling=True)

with tab3:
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

with tab4:
    st.header("🔗 حلل رابط")
    link = st.text_input("الصق الرابط:", key="link_in")
    if link and st.button("حلل الرابط", use_container_width=True):
        with st.spinner("جالس أبحث..."):
            info = search_internet(link)
            r, err = ask_ai(f"حلل هذا الرابط: {link}\nمعلومات:\n{info}\nاعطني ملخص كامل")
            if r: st.write(r.text)
            else: st.error(err)

with tab5:
    st.header("🎬 سيناريو فيديو")
    topic = st.text_input("موضوع الفيديو:", key="vid_topic")
    if topic and st.button("اكتب السيناريو", use_container_width=True):
        r, err = ask_ai(f"اكتب سيناريو فيديو كامل عن: {topic}، مقدمة + مشاهد + خاتمة + هاشتاقات")
        if r: st.write(r.text)
        else: st.error(err)

with tab6:
    st.header("🖼️ توليد صور")
    p = st.text_input("وصف الصورة:", key="img_prompt")
    if p and st.button("ولّد الصورة", use_container_width=True):
        with st.spinner("جالس أرسم..."):
            img, src, err = generate_image_gemini(p)
            if err: st.error(err)
            elif isinstance(img, str): st.image(img)
            elif img is not None: st.image(img)

with tab7:
    st.header("🔍 بحث عميق")
    q = st.text_input("وش تبي أبحث عنه؟", key="deep_q")
    if q and st.button("ابحث بعمق", use_container_width=True):
        with st.spinner("جالس أبحث..."):
            info = search_internet(q)
            r, err = ask_ai(f"سوي تقرير عميق عن: {q}\nمعلومات:\n{info}\nتقرير كامل منظم")
            if r: st.write(r.text)
            else: st.error(err)

with tab8:
    st.header("📚 NotebookLM")
    st.session_state.notebook_text = st.text_area("الصق النص هنا:", value=st.session_state.notebook_text, height=200, key="nb_text")
    qn = st.text_input("اسأل عن النص:", key="nb_q")
    if qn and st.button("اسأل", use_container_width=True):
        r, err = ask_ai(f"النص:\n{st.session_state.notebook_text[:4000]}\nالسؤال: {qn}")
        if r: st.write(r.text)
        else: st.error(err)

with tab9:
    st.header("📊 مستندات")
    doc = st.text_area("النص:", key="doc_text")
    if doc and st.button("حمله", use_container_width=True):
        st.download_button("📄 تحميل", data=chat_to_html([{"role": "user", "content": doc}]), file_name="doc.html", mime="text/html")

with tab10:
    st.header("🌐 ترجمة")
    t = st.text_area("النص للترجمة:", key="trans_text")
    lang = st.selectbox("إلى:", ["الانجليزية", "العربية", "الفرنسية", "التركية"], key="trans_lang")
    if t and st.button("ترجم", use_container_width=True):
        r, err = ask_ai(f"ترجم هذا النص إلى {lang}:\n{t}")
        if r: st.write(r.text)
        else: st.error(err)

with tab11:
    st.header("🎥 فيديو 3D")
    vp = st.text_input("وصف الفيديو:", key="veo_prompt")
    if vp and st.button("ولّد الفيديو", use_container_width=True):
        with st.spinner("جالس أولد الفيديو..."):
            data, err = generate_video_veo(vp)
            if err:
                st.error(err)
            elif data:
                st.video(data)   
