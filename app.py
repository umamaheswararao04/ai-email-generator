import os
import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import PromptTemplate
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

# ---------------- LOAD ENV ----------------
load_dotenv()

app = FastAPI()

# Proper session middleware
app.add_middleware(
    SessionMiddleware,
    secret_key="verysecretkey123"
)

templates = Jinja2Templates(directory="templates")

# ---------------- LLM SETUP ----------------

groq_api_key = os.getenv("GROQ_API_KEY")

if not groq_api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")

llm = ChatGroq(
    temperature=0.6,
    groq_api_key=groq_api_key,
    model_name="llama-3.1-8b-instant"
)

prompt_email = PromptTemplate.from_template(
    """
    ### JOB DESCRIPTION:
    {job_description}

    ### CANDIDATE SKILLS:
    {skills}

    ### INSTRUCTION:
    You are Uma Maheswara Rao, an aspiring AI Engineer.

    Write a {content_type}.
    Tone: {tone}

    Mention GitHub: https://github.com/umamaheswararao04
    Mention LinkedIn: https://www.linkedin.com/in/uma-maheswara-rao-budida-514655276

    Keep under {word_limit} words.
    No preamble.

    ### OUTPUT:
    """
)

# ---------------- LOGIN PAGE ----------------

@app.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if username == "admin" and password == "1234":
        request.session["user"] = username
        return RedirectResponse(url="/home", status_code=302)
    return RedirectResponse(url="/", status_code=302)

# ---------------- HOME PAGE ----------------

@app.get("/home", response_class=HTMLResponse)
def home(request: Request):
    if "user" not in request.session:
        return RedirectResponse(url="/")
    return templates.TemplateResponse("home.html", {"request": request})

# ---------------- GENERATE ----------------

@app.post("/generate", response_class=HTMLResponse)
def generate(
    request: Request,
    job_url: str = Form(...),
    skills: str = Form(...),
    tone: str = Form(...),
    length: str = Form(...)
):
    if "user" not in request.session:
        return RedirectResponse(url="/")

    try:
        response = requests.get(job_url, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        job_description = soup.get_text(separator=" ", strip=True)[:4000]

        mapping = {
            "small": (100, "short cold email"),
            "medium": (200, "detailed cold email"),
            "large": (350, "comprehensive cold email"),
            "cover": (500, "formal cover letter")
        }

        word_limit, content_type = mapping[length]

        chain = prompt_email | llm
        result = chain.invoke({
            "job_description": job_description,
            "skills": skills,
            "tone": tone,
            "word_limit": word_limit,
            "content_type": content_type
        })

        email_text = result.content

        # -------- Create PDF --------
        pdf_path = "output.pdf"
        doc = SimpleDocTemplate(pdf_path)
        styles = getSampleStyleSheet()
        elements = [Paragraph(email_text.replace("\n", "<br/>"), styles["Normal"])]
        doc.build(elements)

        return templates.TemplateResponse(
            "result.html",
            {"request": request, "email": email_text}
        )

    except Exception as e:
        return HTMLResponse(f"<h3>Error: {str(e)}</h3>")

# ---------------- DOWNLOAD PDF ----------------

@app.get("/download")
def download_pdf():
    return FileResponse("output.pdf", media_type="application/pdf", filename="generated.pdf")
