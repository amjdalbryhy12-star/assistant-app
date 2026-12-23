import io
import re
import html
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from bs4 import BeautifulSoup
from groq import Groq
from supabase import create_client

st.set_page_config(page_title="KARRAR AI", page_icon="✨", layout="wide")

# ---------------- Configuration ----------------
def get_secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default))
    except Exception:
        return default


GEMINI_KEY = get_secret("GEMINI_API_KEY")
GROQ_KEY = get_secret("GROQ_API_KEY")
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")

GEMINI_MODEL = get_secret("GEMINI_MODEL",  "gemini-4-hydrogen")
GROQ_MODEL = get_secret("GROQ_MODEL", "llama-3.3-70b-versatile")


@st.cache_resource
def clients():
    gemini_client = None
    groq_client = None
    db = None

    if GEMINI_KEY:
        try:
            from google import genai
            gemini_client = genai.Client(api_key=GEMINI_KEY)
        except Exception as exc:
            st.warning(f"تعذر تهيئة Gemini: {exc}")

    if GROQ_KEY:
        try:
            groq_client = Groq(api_key=GROQ_KEY)
        except Exception as exc:
            st.warning(f"تعذر تهيئة Groq: {exc}")

    if SUPABASE_URL and SUPABASE_KEY:
        try:
            db = create_client(SUPABASE_URL, SUPABASE_KEY)
        except Exception as exc:
            st.warning(f"تعذر الاتصال بـ Supabase: {exc}")

    return gemini_client, groq_client, db


gemini_client, groq_client, supabase = clients()


# ---------------- Helpers ----------------
def clean_text(value) -> str:
    text = str(value or "")
    return re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
        "",
        text
    )


def ask_ai(prompt, provider="Gemini", history=None):
    history = history or []

    if provider == "Groq":
        if not groq_client:
            return None, "مفتاح GROQ_API_KEY غير مضبوط في Secrets."

        messages = [{
            "role": "system",
            "content": "أنت KARRAR AI، مساعد عربي دقيق ومفيد. أجب بلغة المستخدم."
        }]

        for item in history[-12:]:
            role = item.get("role")

            if role in ("user", "assistant"):
                messages.append({
                    "role": role,
                    "content": clean_text(
                        item.get("content", "")
                    )[:5000]
                })

        messages.append({
            "role": "user",
            "content": clean_text(prompt)[:12000]
        })

        try:
            response = groq_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=messages,
                temperature=0.6,
                max_tokens=18000
            )

            return response.choices[0].message.content or "", None

        except Exception as exc:
            return None, f"خطأ Groq: {exc}"

    if not gemini_client:
        return None, "مفتاح GEMINI_API_KEY غير مضبوط في Secrets."

    try:
        from google.genai import types

        contents = []

        for item in history[-12:]:
            role = "user" if item.get("role") == "user" else "model"

            if item.get("role") in ("user", "assistant"):
                contents.append(
                    types.Content(
                        role=role,
                        parts=[
                            types.Part.from_text(
                                text=clean_text(
                                    item.get("content", "")
                                )[:5000]
                            )
                        ]
                    )
                )

        if isinstance(prompt, list):
            parts = []

            for part in prompt:
                if isinstance(part, str):
                    parts.append(
                        types.Part.from_text(text=part)
                    )

                elif isinstance(part, Image.Image):
                    buf = io.BytesIO()
                    part.convert("RGB").save(buf, format="JPEG")

                    parts.append(
                        types.Part.from_bytes(
                            data=buf.getvalue(),
                            mime_type="image/jpeg"
                        )
                    )

            contents.append(
                types.Content(role="user", parts=parts)
            )

        else:
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=clean_text(prompt)[:12000]
                        )
                    ]
                )
            )

        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "أنت KARRAR AI، مساعد عربي دقيق ومفيد. "
                    "أجب بلغة المستخدم."
                ),
                temperature=0.6,
                max_output_tokens=18000
            )
        )

        return response.text or "", None

    except Exception as exc:
        return None, f"خطأ Gemini: {exc}"


def search_web(query: str) -> str:
    try:
        response = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        chunks = []

        for item in soup.select(".result")[:8]:
            title = item.select_one(".result__title")
            snippet = item.select_one(".result__snippet")
            link = item.select_one("a.result__url")

            if title:
                chunks.append(
                    f"العنوان: {title.get_text(' ', strip=True)}\n"
                    f"الرابط: {link.get('href', '') if link else ''}\n"
                    f"الملخص: {snippet.get_text(' ', strip=True) if snippet else ''}"
                )

        return "\n\n".join(chunks) if chunks else (
            "لم أتمكن من استخراج نتائج. "
            "قد تكون الخدمة محجوبة أو تغير شكل الصفحة."
        )

    except Exception as exc:
        return f"تعذر البحث: {exc}"


def fetch_url(url: str) -> str:
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return "الرابط غير صحيح. استخدم رابطاً يبدأ بـ http:// أو https://"

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        return soup.get_text(" ", strip=True)[:14000]

    except Exception as exc:
        return f"تعذر جلب الصفحة: {exc}"


def extract_pdf(upload) -> str:
    reader = PdfReader(upload)

    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages[:20]
    )[:20000]


def save_message(chat_id, role, content):
    if not supabase or not st.session_state.get("user_id"):
        return

    try:
        supabase.table("messages").insert({
            "conversation_id": chat_id,
            "user_id": st.session_state.user_id,
            "role": role,
            "content": clean_text(content)
        }).execute()

    except Exception as exc:
        st.warning(f"لم يتم حفظ الرسالة سحابياً: {exc}")


def list_chats():
    if not supabase:
        return []

    result = supabase.table("conversations").select(
        "id,title,updated_at"
    ).eq(
        "user_id",
        st.session_state.user_id
    ).order(
        "updated_at",
        desc=True
    ).execute()

    return result.data or []


def load_messages(chat_id):
    result = supabase.table("messages").select(
        "role,content"
    ).eq(
        "conversation_id",
        chat_id
    ).eq(
        "user_id",
        st.session_state.user_id
    ).order(
        "created_at"
    ).execute()

    return result.data or []


def create_chat(title="محادثة جديدة"):
    result = supabase.table("conversations").insert({
        "user_id": st.session_state.user_id,
        "title": title[:80]
    }).execute()

    if not result.data:
        raise RuntimeError("لم يتم إنشاء المحادثة.")

    return result.data[0]["id"]


def update_chat_title(chat_id, title):
    supabase.table("conversations").update({
        "title": title[:80],
        "updated_at": datetime.now(timezone.utc).isoformat()
    }).eq(
        "id",
        chat_id
    ).eq(
        "user_id",
        st.session_state.user_id
    ).execute()


def login_screen():
    st.markdown(
        "<h1 style='text-align:center'>✨ KARRAR AI</h1>"
        "<p style='text-align:center'>مساعدك الذكي</p>",
        unsafe_allow_html=True
    )

    if not supabase:
        st.error(
            "Supabase غير مربوط. "
            "أضف بيانات الاتصال في Streamlit Secrets."
        )
        st.stop()

    tab_login, tab_signup = st.tabs([
        "🔑 دخول",
        "📝 تسجيل جديد"
    ])

    with tab_login:
        email = st.text_input(
            "البريد الإلكتروني",
            key="login_email"
        )

        password = st.text_input(
            "كلمة المرور",
            type="password",
            key="login_password"
        )

        if st.button("دخول", use_container_width=True):
            try:
                result = supabase.auth.sign_in_with_password({
                    "email": email,
                    "password": password
                })

                if result.user:
                    st.session_state.logged_in = True
                    st.session_state.user_id = result.user.id
                    st.session_state.email = result.user.email or email
                    st.rerun()

            except Exception as exc:
                st.error(f"تعذر تسجيل الدخول: {exc}")

    with tab_signup:
        email2 = st.text_input(
            "البريد الإلكتروني الجديد",
            key="signup_email"
        )

        p1 = st.text_input(
            "كلمة المرور",
            type="password",
            key="signup_p1"
        )

        p2 = st.text_input(
            "تأكيد كلمة المرور",
            type="password",
            key="signup_p2"
        )

        if st.button("إنشاء حساب", use_container_width=True):
            if "@" not in email2:
                st.warning("أدخل بريداً إلكترونياً صحيحاً.")

            elif len(p1) < 8:
                st.warning("كلمة المرور يجب ألا تقل عن 8 أحرف.")

            elif p1 != p2:
                st.warning("كلمتا المرور غير متطابقتين.")

            else:
                try:
                    result = supabase.auth.sign_up({
                        "email": email2,
                        "password": p1
                    })

                    if result.user:
                        st.success(
                            "تم إنشاء الحساب. إذا كان تأكيد البريد "
                            "مفعلاً، أكد بريدك ثم سجّل الدخول."
                        )

                except Exception as exc:
                    st.error(f"تعذر إنشاء الحساب: {exc}")


# ---------------- Session state ----------------
for key, default in {
    "logged_in": False,
    "user_id": "",
    "email": "",
    "chat_id": None,
    "messages": [],
    "provider": "Gemini",
    "instruction": "أنت مساعد ذكي ودود ودقيق بالعربية.",
    "last_html": "",
    "last_html_title": "موقعي"
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


if not st.session_state.logged_in:
    login_screen() 
    st.stop()
    

st.title("✨ KARRAR AI")

col_a, col_b = st.columns([2, 1])

with col_a:
    st.caption(f"مرحباً {st.session_state.email}")

with col_b:
    st.session_state.provider = st.selectbox(
        "محرك الذكاء الاصطناعي",
        ["Gemini", "Groq"],
        index=0 if st.session_state.provider == "Gemini" else 1
    )


# ---------------- Sidebar / conversations ----------------
with st.sidebar:
    st.subheader("💬 محادثاتي")

    if st.button("➕ محادثة جديدة", use_container_width=True):
        try:
            st.session_state.chat_id = create_chat()
            st.session_state.messages = []
            st.rerun()

        except Exception as exc:
            st.error(f"تعذر إنشاء المحادثة: {exc}")

    try:
        chats = list_chats()

    except Exception as exc:
        chats = []
        st.error(f"تعذر تحميل المحادثات: {exc}")

    if chats and st.session_state.chat_id is None:
        st.session_state.chat_id = chats[0]["id"]

        try:
            st.session_state.messages = load_messages(
                st.session_state.chat_id
            )

        except Exception as exc:
            st.error(f"تعذر تحميل الرسائل: {exc}")

    for chat in chats:
        if st.button(
            f"💬 {chat['title']}",
            key=f"open_{chat['id']}",
            use_container_width=True
        ):
            st.session_state.chat_id = chat["id"]
            st.session_state.messages = load_messages(chat["id"])
            st.rerun()

    if st.button(
        "🗑️ حذف المحادثة الحالية",
        disabled=not st.session_state.chat_id,
        use_container_width=True
    ):
        try:
            supabase.table("conversations").delete().eq(
                "id",
                st.session_state.chat_id
            ).eq(
                "user_id",
                st.session_state.user_id
            ).execute()

            st.session_state.chat_id = None
            st.session_state.messages = []
            st.rerun()

        except Exception as exc:
            st.error(f"تعذر الحذف: {exc}")

    st.divider()

    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        try:
            supabase.auth.sign_out()
        except Exception:
            pass

        for key in [
            "logged_in",
            "user_id",
            "email",
            "chat_id",
            "messages"
        ]:
            st.session_state.pop(key, None)

        st.rerun()


# ---------------- Features ----------------
tabs = st.tabs([
    "💬 الدردشة",
    "📎 تحليل ملف",
    "🔍 بحث ويب",
    "🔗 تحليل رابط",
    "🎨 إنشاء موقع",
    "🖼️ صورة",
    "🎤 صوت إلى نص",
    "🌐 ترجمة",
    "📄 مستند"
])


# ---------------- Chat ----------------
with tabs[0]:
    st.session_state.instruction = st.text_input(
        "تعليمات المساعد",
        value=st.session_state.instruction
    )

    for i, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

            if msg["role"] == "assistant":
                st.download_button(
                    "تنزيل الرد",
                    msg["content"],
                    file_name=f"karrar_reply_{i}.txt",
                    key=f"reply_dl_{i}"
                )

    prompt = st.chat_input("اكتب رسالتك إلى KARRAR AI...")

    if prompt:
        if not st.session_state.chat_id:
            try:
                st.session_state.chat_id = create_chat(
                    prompt[:60]
                )

            except Exception as exc:
                st.error(f"تعذر بدء المحادثة: {exc}")
                st.stop()

        history = st.session_state.messages[-12:].copy()

        st.session_state.messages.append({
            "role": "user",
            "content": clean_text(prompt)
        })

        save_message(
            st.session_state.chat_id,
            "user",
            prompt
        )

        with st.chat_message("user"):
            st.markdown(prompt)

        full_prompt = (
            f"تعليمات إضافية: {st.session_state.instruction}\n\n"
            f"رسالة المستخدم: {prompt}"
        )

        with st.chat_message("assistant"):
            with st.spinner("جاري التفكير..."):
                answer, error = ask_ai(
                    full_prompt,
                    st.session_state.provider,
                    history
                )

            if error:
                st.error(error)

            else:
                st.markdown(answer)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer
                })

                save_message(
                    st.session_state.chat_id,
                    "assistant",
                    answer
                )

                if len(st.session_state.messages) == 2:
                    try:
                        update_chat_title(
                            st.session_state.chat_id,
                            prompt[:60]
                        )
                    except Exception:
                        pass

                st.rerun()


# ---------------- File analysis ----------------
with tabs[1]:
    uploaded = st.file_uploader(
        "ارفع PDF أو صورة أو TXT",
        type=["pdf", "png", "jpg", "jpeg", "txt"]
    )

    task = st.text_input(
        "ماذا تريد من الملف؟",
        "لخص الملف واستخرج أهم النقاط."
    )

    if uploaded and st.button("تحليل الملف"):
        try:
            if uploaded.name.lower().endswith(".pdf"):
                content = extract_pdf(uploaded)

                if not content.strip():
                    st.warning(
                        "لم يُستخرج نص. قد يكون الملف ممسوحاً "
                        "ضوئياً ويحتاج OCR."
                    )

                answer, error = ask_ai(
                    f"{task}\n\nمحتوى PDF:\n{content}",
                    st.session_state.provider
                )

            elif uploaded.type.startswith("image/"):
                image = Image.open(uploaded).convert("RGB")

                if st.session_state.provider != "Gemini":
                    st.warning(
                        "تحليل الصور في هذه النسخة يستخدم Gemini؛ "
                        "تم اختيار Gemini لهذه العملية."
                    )

                answer, error = ask_ai(
                    [task, image],
                    "Gemini"
                )

            else:
                content = uploaded.getvalue().decode(
                    "utf-8",
                    errors="replace"
                )[:16000]

                answer, error = ask_ai(
                    f"{task}\n\n{content}",
                    st.session_state.provider
                )

            if error:
                st.error(error)

            else:
                st.markdown(answer)

                st.download_button(
                    "تنزيل التحليل",
                    answer,
                    file_name="file_analysis.txt"
                )

        except Exception as exc:
            st.error(f"تعذر تحليل الملف: {exc}")


# ---------------- Web search ----------------
with tabs[2]:
    query = st.text_input("موضوع البحث")

    if query and st.button("ابحث ولخص"):
        with st.spinner("جاري البحث..."):
            results = search_web(query)

            summary, error = ask_ai(
                "اكتب تقريراً منظماً اعتماداً على النتائج التالية فقط. "
                "لا تخترع حقائق أو مصادر. "
                f"السؤال: {query}\n\nالنتائج:\n{results}",
                st.session_state.provider
            )

        st.text_area(
            "نتائج البحث الخام",
            results,
            height=160
        )

        if error:
            st.error(error)

        else:
            st.markdown(summary)

            st.download_button(
                "تنزيل التقرير",
                summary,
                file_name="research.txt"
            )


# ---------------- URL analysis ----------------
with tabs[3]:
    url = st.text_input(
        "ضع رابط صفحة ويب",
        placeholder="https://example.com"
    )

    if url and st.button("حلل الرابط"):
        with st.spinner("جاري قراءة الصفحة..."):
            page_text = fetch_url(url)

            summary, error = ask_ai(
                f"حلل الصفحة التالية ولخص أفكارها الرئيسية. "
                f"الرابط: {url}\n\nالنص:\n{page_text}",
                st.session_state.provider
            )

        if error:
            st.error(error)

        else:
            st.markdown(summary)

            st.download_button(
                "تنزيل الملخص",
                summary,
                file_name="url_summary.txt"
            )


# ---------------- Website builder ----------------
with tabs[4]:
    idea = st.text_area(
        "صف الموقع الذي تريد إنشاءه"
    )

    if idea and st.button("إنشاء الموقع"):
        prompt_site = (
            "أنشئ صفحة HTML كاملة في ملف واحد مع CSS "
            "وJavaScript داخليين. الموقع عربي RTL ومتجاوب وحديث، "
            "دون روابط خارجية. أعد HTML فقط. "
            f"الفكرة: {idea}"
        )

        with st.spinner("جاري إنشاء الموقع..."):
            code, error = ask_ai(
                prompt_site,
                st.session_state.provider
            )

        if error:
            st.error(error)

        else:
            code = re.sub(
                r"^\s*```(?:html)?\s*|\s*```\s*$",
                "",
                code.strip(),
                flags=re.I
            )

            st.session_state.last_html = code
            st.session_state.last_html_title = idea[:60] or "موقعي"

    if st.session_state.last_html:
        st.download_button(
            "⬇️ تنزيل HTML",
            st.session_state.last_html,
            file_name="karrar_website.html",
            mime="text/html"
        )

        st.components.v1.html(
            st.session_state.last_html,
            height=600,
            scrolling=True
        )


# ---------------- Image generation ----------------
with tabs[5]:
    st.info(
        "توليد الصور يحتاج نموذج صور مفعّلاً في حساب Gemini API. "
        "اسم النموذج قد يختلف حسب توفره لحسابك."
    )

    image_prompt = st.text_area("وصف الصورة")

    image_model = get_secret(
        "GEMINI_IMAGE_MODEL",
        "gemini-2.0-flash-preview-image-generation"
    )

    if image_prompt and st.button("إنشاء صورة"):
        if not gemini_client:
            st.error("أضف GEMINI_API_KEY.")

        else:
            import urllib.parse, random, requests, io; from PIL import Image; url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(image_prompt) + "?width=1024&height=1024&nologo=true&model=flux&seed=" + str(random.randint(1,999999)); r = requests.get(url, timeout=90); r.raise_for_status(); generated = Image.open(io.BytesIO(r.content)); st.image(generated); buf = io.BytesIO(); generated.save(buf, format="PNG"); st.download_button("Download Image", buf.getvalue(), "karrar_image.png"); st.stop()
            try:
                from google.genai import types

                with st.spinner("جاري إنشاء الصورة..."):
                    response = gemini_client.models.generate_content(
                        model=image_model,
                        contents=image_prompt,
                        config=types.GenerateContentConfig(
                            response_modalities=["TEXT", "IMAGE"]
                        )
                    )

                image_part = next(
                    (
                        p for p in (response.parts or [])
                        if p.inline_data
                    ),
                    None
                )

                if image_part:
                    generated = image_part.as_image()

                    st.image(generated)

                    buf = io.BytesIO()
                    generated.save(buf, format="PNG")

                    st.download_button(
                        "تنزيل الصورة",
                        buf.getvalue(),
                        file_name="karrar_image.png",
                        mime="image/png"
                    )

                else:
                    st.warning(
                        "لم يرجع النموذج صورة. "
                        "تحقق من اسم النموذج وصلاحية API."
                    )

                    if getattr(response, "text", None):
                        st.write(response.text)

            except Exception as exc:
                st.error(f"فشل توليد الصورة: {exc}")


# ---------------- Audio transcription ----------------
with tabs[6]:
    audio = st.audio_input("سجّل صوتك")

    if audio and st.button("تحويل الصوت إلى نص"):
        if not groq_client:
            st.error("تحويل الصوت يحتاج GROQ_API_KEY.")

        else:
            try:
                with st.spinner("جاري التفريغ الصوتي..."):
                    transcript = (
                        groq_client.audio.transcriptions.create(
                            file=(
                                audio.name or "recording.wav",
                                audio.getvalue(),
                                audio.type or "audio/wav"
                            ),
                            model="whisper-large-v3-turbo",
                            language="ar",
                            response_format="text"
                        )
                    )

                st.text_area(
                    "النص المستخرج",
                    str(transcript),
                    height=180
                )

                st.download_button(
                    "تنزيل النص",
                    str(transcript),
                    file_name="transcription.txt"
                )

            except Exception as exc:
                st.error(f"تعذر تحويل الصوت: {exc}")


# ---------------- Translation ----------------
with tabs[7]:
    source = st.text_area("النص المراد ترجمته")

    language = st.selectbox(
        "الترجمة إلى",
        [
            "الإنجليزية",
            "العربية",
            "الفرنسية",
            "التركية",
            "الألمانية",
            "الإسبانية"
        ]
    )

    if source and st.button("ترجم"):
        translated, error = ask_ai(
            f"ترجم النص التالي إلى {language} "
            f"مع الحفاظ على المعنى والتنسيق:\n\n{source}",
            st.session_state.provider
        )

        if error:
            st.error(error)

        else:
            st.text_area(
                "الترجمة",
                translated,
                height=220
            )

            st.download_button(
                "تنزيل الترجمة",
                translated,
                file_name="translation.txt"
            )


# ---------------- Documents ----------------
with tabs[8]:
    document = st.text_area(
        "اكتب محتوى المستند",
        height=250
    )

    if document:
        st.download_button(
            "تنزيل TXT",
            document,
            file_name="karrar_document.txt"
        )

        safe = html.escape(document).replace("\n", "<br>")

        html_doc = (
            "<!doctype html>"
            "<html lang='ar' dir='rtl'>"
            "<meta charset='utf-8'>"
            "<title>KARRAR AI</title>"
            "<body style='font-family:Arial;line-height:1.8;padding:30px'>"
            f"{safe}"
            "</body></html>"
        )

        st.download_button(
            "تنزيل HTML",
            html_doc,
            file_name="karrar_document.html",
            mime="text/html"
        )
