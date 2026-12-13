import streamlit as st
from google import genai
from google.genai import types
from duckduckgo_search import DDGS
from supabase import create_client
import uuid, time, datetime, urllib.parse, io
import streamlit.components.v1 as components
from PIL import Image
import PyPDF2

# ============ 1. الإعداد ============
st.set_page_config(page_title="مساعدك الذكي", layout="wide", initial_sidebar_state="expanded")

try:
    gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
except Exception as e:
    gemini_client = None
    st.error(f"⚠️ مشكلة في GEMINI_API_KEY: {e}")

try:
    from groq import Groq
    if st.secrets.get("GROQ_API_KEY"):
        groq_client = Groq(api_key=st.secrets["GROQ_API_KEY"])
    else:
        groq_client = None
        st.warning("⚠️ GROQ_API_KEY مو موجود في Secrets")
except Exception as e:
    groq_client = None

try:
    supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
except Exception as e:
    supabase = None
    st.error(f"⚠️ مشكلة في Supabase: {e}")

if "user_id" not in st.session_state:
    st.session_state.user_id = f"user_{uuid.uuid4().hex[:10]}"
user_id = st.session_state.user_id

if "tz_offset" not in st.session_state: st.session_state.tz_offset = 3
if "tz_done" not in st.session_state: st.session_state.tz_done = False
try:
    tz_val = st.query_params.get("tz", None)
    if tz_val:
        if isinstance(tz_val, list): tz_val = tz_val[0] if len(tz_val)>0 else None
        if tz_val:
            st.session_state.tz_offset = float(tz_val)
            st.session_state.tz_done = True
except: pass
if not st.session_state.tz_done:
    components.html("""<script>const o=-new Date().getTimezoneOffset()/60;const u=new URL(window.parent.location.href);if(!u.searchParams.has('tz')){u.searchParams.set('tz',o);window.parent.location.href=u.toString();}</script>""", height=0)

# ============ 2. دالة الذكاء - القوائم الأحدث ديسمبر 2026 ============
def ask_ai(contents, use_groq=False):
    is_image = isinstance(contents, list)
    if is_image: use_groq = False
    last_groq_err = ""
    last_gemini_err = ""

    # ===== Groq - القائمة الكاملة =====
    if use_groq and groq_client and not is_image:
        groq_models = [
            "openai/gpt-oss-120b",      # 1. أقوى واحد - شغال للكل
            "openai/gpt-oss-20b",       # 2. أسرع واحد - شغال للكل
            "qwen/qwen3.8-27b",         # 3. أحسن واحد في العربي
            "llama-3.1-8b-instant",     # 4. انت طلبته - Enterprise
            "llama-3.3-70b-versatile"   # 5. انت طلبته - Enterprise
        ]
        for gm in groq_models:
            try:
                txt = contents if isinstance(contents, str) else str(contents)
                r = groq_client.chat.completions.create(
                    model=gm,
                    messages=[
                        {"role": "system", "content": "انت مساعد ذكي، رد بنفس لغة المستخدم"},
                        {"role": "user", "content": txt[:4000]}
                    ],
                    temperature=0.7, max_tokens=2000
                )
                class F: pass
                f = F(); f.text = r.choices[0].message.content
                return f, None
            except Exception as e:
                last_groq_err = str(e)
                continue

    # ===== Gemini - القائمة الكاملة الأحدث =====
    if gemini_client:
        gemini_models = [
            "gemini-4-hydrogen",     # 1. سريع ومجاني - أول واحد
            "gemini-3.5-flash-lite", # 2. أرخص واحد
            "gemini-3.8-flash",      # 3. فلاش الجديد
            "gemini-4-neon",         # 4. متوازن
            "gemini-4-carbon"        # 5. الأقوى - آخر واحد لأنه غالي
        ]
        for m in gemini_models:
            try:
                resp = gemini_client.models.generate_content(model=m, contents=contents)
                return resp, None
            except Exception as e:
                last_gemini_err = str(e)
                continue

    err = ""
    if use_groq and groq_client:
        err += f"Groq: {last_groq_err} | "
    if gemini_client:
        err += f"Gemini: {last_gemini_err}"
    if not gemini_client and not groq_client:
        err = "مافيه مفاتيح - تأكد من Secrets"
    return None, err

# ============ 3. الميزة 1: توليد صور Gemini - Nano Banana 3 ============
def generate_image_gemini(prompt):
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
        except Exception as e:
            pass
    try:
        encoded = urllib.parse.quote(prompt, safe='')
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
        return url, "pollinations", None
    except Exception as e:
        return None, None, str(e)

# ============ 4. الميزة 2: تحميل المحادثة ============
def chat_to_html(messages):
    html = "<html dir='rtl'><head><meta charset='utf-8'><style>body{font-family:Arial;direction:rtl;text-align:right;padding:20px} .user{background:#4285f4;color:white;padding:10px;border-radius:10px;margin:10px 0} .ai{background:#f0f0f0;padding:10px;border-radius:10px;margin:10px 0}</style></head><body><h1>محادثتي</h1>"
    for m in messages:
        cls = "user" if m["role"]=="user" else "ai"
        who = "أنت" if m["role"]=="user" else "المساعد"
        content = m["content"].replace("<","&lt;").replace(">","&gt;").replace("\n","<br>")
        html += f"<div class='{cls}'><b>{who}:</b><br>{content}</div>"
    html += "</body></html>"
    return html

# ============ 5. الميزة 3: حفظ المواقع ============
def save_website_to_db(title, html_code):
    if supabase:
        try:
            supabase.table("my_websites").insert({"user_id": user_id, "title": title, "html_code": html_code[:20000]}).execute()
            return
        except: pass
    if "saved_websites" not in st.session_state: st.session_state.saved_websites = []
    st.session_state.saved_websites.append({"title": title, "html_code": html_code})

def load_websites():
    if supabase:
        try:
            res = supabase.table("my_websites").select("*").eq("user_id", user_id).order("created_at", desc=True).limit(20).execute()
            return res.data or []
        except: pass
    return st.session_state.get("saved_websites", [])

def now_str():
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=st.session_state.get("tz_offset",3))).strftime("%I:%M %p").replace("AM","ص").replace("PM","م")

def load_memory():
    try:
        if supabase:
            res = supabase.table("user_memory").select("*").eq("user_id", user_id).execute()
            if res.data:
                d=res.data[0]; return {"name":d.get("name",""),"city":d.get("city",""),"goal":d.get("goal",""),"smart_notes":d.get("smart_notes","")}
    except: pass
    return {"name":"","city":"","goal":"","smart_notes":""}

def save_memory(info):
    try:
        if supabase: supabase.table("user_memory").upsert({"user_id":user_id,"name":info.get("name",""),"city":info.get("city",""),"goal":info.get("goal",""),"smart_notes":info.get("smart_notes","")}).execute()
    except: pass

def load_custom_gpts():
    d={"مساعد عام":"انت مساعد ذكي، رد بنفس لغة المستخدم","كاتب محترف":"انت كاتب محترف، اكتب نصوص طبيعية","مبرمج":"انت مبرمج محترف، اكتب كود نظيف","مدرس":"انت مدرس، علم خطوة خطوة","مستشار جامعي":"انت مستشار تسجيل جامعي","باحث عميق":"انت باحث عميق، سوي تقرير كامل","مترجم":"انت مترجم محترف"}
    try:
        if supabase:
            res=supabase.table("user_gpts").select("*").eq("user_id",user_id).execute()
            for r in res.data: d[r["name"]]=r["prompt"]
    except: pass
    return d

def save_custom_gpt(name,prompt):
    try:
        if supabase:
            supabase.table("user_gpts").delete().eq("user_id",user_id).eq("name",name).execute()
            supabase.table("user_gpts").insert({"user_id":user_id,"name":name,"prompt":prompt}).execute()
    except: pass

if "theme" not in st.session_state: st.session_state.theme="dark"
if "conversation_id" not in st.session_state: st.session_state.conversation_id="chat_1"
if "messages" not in st.session_state: st.session_state.messages=[]
if "user_info" not in st.session_state: st.session_state.user_info=load_memory()
if "my_gpts" not in st.session_state: st.session_state.my_gpts=load_custom_gpts()
if "active_gpt" not in st.session_state: st.session_state.active_gpt="مساعد عام"
if "notebook_text" not in st.session_state: st.session_state.notebook_text=""
if "use_groq" not in st.session_state: st.session_state.use_groq=False
if "saved_websites" not in st.session_state: st.session_state.saved_websites=[]
if "last_website" not in st.session_state: st.session_state.last_website=""
if "last_website_title" not in st.session_state: st.session_state.last_website_title=""

bg = "linear-gradient(180deg,#0f1226 0%,#131a2a 50%,#0b141a 100%)" if st.session_state.theme=="dark" else "#ffffff"
st.markdown(f"<style>.stApp{{background:{bg} !important}} .top-header{{background:linear-gradient(90deg,#4285f4,#9b72cb,#d96570);-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:30px;font-weight:800;text-align:center}}</style>", unsafe_allow_html=True)
st.markdown('<div class="top-header">✨ مساعدك الذكي</div>', unsafe_allow_html=True)
if st.button("🌙 ليلي / ☀️ نهاري", use_container_width=True):
    st.session_state.theme="light" if st.session_state.theme=="dark" else "dark"; st.rerun()
st.session_state.use_groq = st.toggle("⚡ Groq السريع", value=st.session_state.use_groq)

def load_chat():
    try:
        if supabase:
            res=supabase.table("chats").select("*").eq("user_id",user_id).eq("conversation_id",st.session_state.conversation_id).order("id").limit(100).execute()
            return [{"id":r.get("id"),"role":r["role"],"content":r["content"],"time":r.get("time","")} for r in res.data]
    except: pass
    return []
def save_msg(role,content):
    try:
        if supabase: supabase.table("chats").insert({"user_id":user_id,"conversation_id":st.session_state.conversation_id,"role":role,"content":content,"time":now_str()}).execute()
    except: pass
def get_history():
    h=""
    for m in st.session_state.messages[-20:]:
        who="المستخدم" if m["role"]=="user" else "المساعد"
        h+=f"\n{who}: {m['content']}\n"
    return h
def search_internet(q):
    try:
        with DDGS() as ddgs:
            results=list(ddgs.text(q,max_results=8))
            return "\n".join([r["title"]+": "+r["body"] for r in results])
    except: return ""
def build_website(idea):
    r, err = ask_ai(f"فكرة: {idea}. اصنع موقع كامل بملف HTML واحد، عربي RTL، متجاوب. أرجع: ---HTML--- [كود]")
    if r is None: return "", err
    txt=r.text; html_code=txt.split("---HTML---",1)[1] if "---HTML---" in txt else txt
    return html_code.replace("```html","").replace("```","").strip(), None

if not st.session_state.messages: st.session_state.messages=load_chat()

with st.sidebar:
    st.header("⚙️ الإعدادات")
    st.session_state.active_gpt=st.selectbox("اختر المساعد:", list(st.session_state.my_gpts.keys()))
    with st.expander("➕ اصنع مساعد جديد"):
        nn=st.text_input("اسم المساعد:", key="new_gpt_name"); np=st.text_area("تعليمات:", key="new_gpt_prompt")
        if st.button("حفظ المساعد"):
            if nn.strip() and np.strip():
                st.session_state.my_gpts[nn]=np; save_custom_gpt(nn,np); st.session_state.active_gpt=nn; st.success("تم!"); st.rerun()
    st.divider()
    st.subheader("🧠 ذاكرتي")
    info=st.session_state.user_info
    n2=st.text_input("اسمي:", value=info.get("name","")); c2=st.text_input("مدينتي:", value=info.get("city","")); g2=st.text_input("هدفي:", value=info.get("goal","")); notes=st.text_area("ملاحظات:", value=info.get("smart_notes",""))
    if st.button("حفظ ذاكرتي"):
        st.session_state.user_info={"name":n2,"city":c2,"goal":g2,"smart_notes":notes}; save_memory(st.session_state.user_info); st.success("تم")
    st.divider()
    st.subheader("💬 محادثاتي")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.conversation_id=f"chat_{uuid.uuid4().hex[:8]}"; st.session_state.messages=[]; st.rerun()
    if st.session_state.messages:
        html_chat = chat_to_html(st.session_state.messages)
        st.download_button("📄 حمل المحادثة", data=html_chat, file_name=f"chat_{st.session_state.conversation_id}.html", mime="text/html", use_container_width=True)
        st.caption("افتح الملف > طباعة > حفظ PDF")
    st.divider()
    st.subheader("🌐 مواقعي المحفوظة")
    sites = load_websites()
    if sites:
        for s in sites[:10]:
            title = s.get("title","موقع")[:30]
            if st.button(f"🌐 {title}", key=f"site_{s.get('id', title)}_{str(s.get('created_at',''))[:10]}", use_container_width=True):
                st.session_state.last_website = s.get("html_code","")
                st.session_state.last_website_title = title
                st.rerun()
    else:
        st.caption("لسه ما حفظت أي موقع")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10 = st.tabs(["💬 دردشة","🎨 صمم موقع","📄 حلل ملف","🔗 حلل رابط","🎬 سيناريو فيديو","🖼️ توليد صور","🔍 بحث عميق","📚 NotebookLM","📊 مستندات","🌐 ترجمة"])

with tab1:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    prompt = st.chat_input("اكتب رسالتك هنا...")
    if prompt:
        hist = get_history()
        st.session_state.messages.append({"role":"user","content":prompt,"time":now_str()})
        save_msg("user", prompt)
        with st.spinner("جالس أفكر..."):
            gpt_prompt = st.session_state.my_gpts.get(st.session_state.active_gpt,"")
            mem=st.session_state.user_info
            full=f"انت: {gpt_prompt}\nمعلومات: {mem.get('name','')} من {mem.get('city','')} هدفه {mem.get('goal','')}\nالتاريخ:\n{hist}\nالمستخدم: {prompt[:4000]}\nرد بنفس لغة المستخدم:"
            r, err = ask_ai(full, use_groq=st.session_state.use_groq)
            if r:
                save_msg("assistant", r.text)
                st.session_state.messages.append({"role":"assistant","content":r.text,"time":now_str()})
                st.rerun()
            else:
                st.error(f"❌ ما قدرت أرد. الخطأ الحقيقي: {err}")
                st.info("انسخ الخطأ اللي فوق وارسله لي")

with tab2:
    st.header("🎨 صمم موقع")
    if st.session_state.last_website:
        st.success(f"عرض: {st.session_state.last_website_title}")
        components.html(st.session_state.last_website, height=600, scrolling=True)
        st.download_button("حمل هذا الموقع", data=st.session_state.last_website, file_name="website.html", mime="text/html")
        if st.button("عرض موقع جديد"):
            st.session_state.last_website=""; st.rerun()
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
                st.success("تم حفظ الموقع في مواقعي المحفوظة ✅")
            else:
                st.error(f"❌ الخطأ: {err}")

with tab3:
    st.header("📄 حلل ملف")
    uploaded = st.file_uploader("ارفع ملف", type=["pdf","png","jpg","jpeg","txt"], key="file_up")
    if st.button("حلل الملف", use_container_width=True, key="btn_file"):
        if uploaded is not None:
            with st.spinner("جالس أحلل..."):
                if uploaded.name.endswith(".pdf"):
                    reader=PyPDF2.PdfReader(uploaded); text="\n".join([p.extract_text() or "" for p in reader.pages[:5]])
                    r, err = ask_ai(f"لخص هذا النص بالعربي:\n{text[:8000]}"); st.write(r.text if r else f"خطأ: {err}")
                elif uploaded.type.startswith("image"):
                    r, err = ask_ai(["اشرح هذي الصورة بالعربي", Image.open(uploaded)]); st.write(r.text if r else f"خطأ: {err}")
                else:
                    text=uploaded.read().decode("utf-8", errors="ignore")[:8000]
                    r, err = ask_ai(f"لخص هذا النص:\n{text}"); st.write(r.text if r else f"خطأ: {err}")

with tab4:
    st.header("🔗 حلل رابط")
    link_input=st.text_input("الصق الرابط:")
    link_q=st.selectbox("وش تبي؟", ["كيف أحمي موقعي","اشرح لي كيف صمموا هذا الموقع","صمم لي موقع مثله بالضبط"])
    if st.button("حلل الرابط الحين", use_container_width=True, key="btn_link"):
        if link_input.strip():
            info=search_internet(link_input)
            if "صمم" in link_q:
                html_code, err = build_website(f"صمم موقع مثل: {link_input} معلومات: {info}")
                if html_code:
                    save_website_to_db(f"مثل {link_input[:30]}", html_code)
                    components.html(html_code, height=600, scrolling=True)
                else: st.error(f"خطأ: {err}")
            else:
                r, err = ask_ai(f"اشرح كيف صمموا هذا الرابط وكيف أحمي موقعي: {link_input} معلومات: {info}"); st.write(r.text if r else f"خطأ: {err}")

with tab5:
    st.header("🎬 سيناريو فيديو")
    vp=st.text_area("وش فكرة الفيديو؟", key="video_prompt")
    if st.button("اصنع السيناريو", use_container_width=True, key="btn_video"):
        if vp.strip():
            r, err = ask_ai(f"اصنع سيناريو فيديو كامل لفكرة: {vp}"); st.write(r.text if r else f"خطأ: {err}")

with tab6:
    st.header("🖼️ توليد صور - Gemini حقيقي")
    img_prompt=st.text_input("اوصف الصورة:", placeholder="مثال: شاب في مدينة وقت الغروب")
    if st.button("ولد الصورة بـ Gemini", use_container_width=True, key="btn_img"):
        if img_prompt.strip():
            with st.spinner("جالس أولد الصورة..."):
                result, source, err = generate_image_gemini(img_prompt)
                if result is not None:
                    if source=="gemini":
                        st.image(result, caption=img_prompt)
                        st.success("تم بـ Gemini ✅")
                        buf=io.BytesIO(); result.save(buf, format="PNG")
                        st.download_button("حمل الصورة", data=buf.getvalue(), file_name="image.png", mime="image/png")
                    else:
                        st.image(result, caption=f"{img_prompt} - Pollinations")
                        st.info("Gemini كان مضغوط، استخدمت البديل")
                else: st.error(f"خطأ: {err}")

with tab7:
    st.header("🔍 بحث عميق")
    deep_q=st.text_input("وش تبي أبحث عنه بعمق؟")
    if st.button("ابحث بعمق", use_container_width=True, key="btn_deep"):
        if deep_q.strip():
            info=search_internet(deep_q)
            r, err = ask_ai(f"سوي تقرير بحث عميق عن: {deep_q}. المصادر: {info}"); st.write(r.text if r else f"خطأ: {err}")

with tab8:
    st.header("📚 NotebookLM")
    nb_file=st.file_uploader("ارفع ملفك", type=["pdf","txt"], key="nb")
    if nb_file is not None:
        if nb_file.name.endswith(".pdf"):
            reader=PyPDF2.PdfReader(nb_file); st.session_state.notebook_text="\n".join([p.extract_text() or "" for p in reader.pages])
        else: st.session_state.notebook_text=nb_file.read().decode("utf-8", errors="ignore")
        st.success(f"تم تحميل {len(st.session_state.notebook_text)} حرف")
    nb_q=st.text_input("اسأل عن ملفك فقط:", key="nb_q")
    if st.button("اسأل Notebook", use_container_width=True, key="btn_nb"):
        if st.session_state.notebook_text and nb_q.strip():
            r, err = ask_ai(f"جاوب فقط من هذا النص:\n{st.session_state.notebook_text[:12000]}\nالسؤال: {nb_q}"); st.write(r.text if r else f"خطأ: {err}")

with tab9:
    st.header("📊 مستندات")
    doc_text=st.text_area("الصق النص هنا:", height=200, key="doc_text")
    if st.button("لخص المستند", use_container_width=True, key="btn_doc"):
        if doc_text.strip():
            r, err = ask_ai(f"لخص هذا المستند في نقاط واضحة بالعربي:\n{doc_text[:10000]}"); st.write(r.text if r else f"خطأ: {err}")               with tab10  

with tab10:
    st.header("🌐 ترجمة")
    tr_text=st.text_area("النص للترجمة:", key="tr_text")
    tr_lang=st.selectbox("إلى:", ["الإنجليزية","العربية","الفرنسية","الإسبانية","التركية"])
    if st.button("ترجم", use_container_width=True, key="btn_tr"):
        if tr_text.strip():r, err = ask_ai(f"ترجم هذا النص إلى {tr_lang} بدقة:\n{tr_text}"); st.write(r.text if r else f"خطأ: {err}")
