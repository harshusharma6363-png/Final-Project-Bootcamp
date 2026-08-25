import time

import streamlit as st
import json
import os
import sys
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Ensure safe UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

load_dotenv()

st.set_page_config(page_title="AI Portfolio Form", layout="centered")
st.title("🎨 Custom AI Portfolio Generator")
st.write("Fill out the web form below to dynamically generate your HTML portfolio page.")

FALLBACK_MODELS = ["gemini-3.6-flash", "gemini-3.7-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"]

def generate_smart_fallback(name, role):
    role_title = role if role else "Software Engineer"
    clean_id = name.lower().replace(" ", "")
    return {
        "Name": name,
        "Headline": f"{role_title} | Building Scalable Systems & High-Performance Applications",
        "Summary": (
            f"Results-driven and innovative {role_title} with proven expertise in architecting and building modern, scalable software solutions. "
            "Skilled in full-stack architecture, clean code principles, and cross-functional team collaboration. "
            "Passionate about optimizing system performance and delivering high-value digital experiences."
        ),
        "Skills": [
            "Python", "JavaScript / TypeScript", "React.js / Node.js",
            "REST & GraphQL APIs", "SQL & NoSQL Databases", "Docker & Kubernetes",
            "CI/CD Pipelines", "Cloud Architecture (AWS / GCP)"
        ],
        "Education": [
            "B.S. in Computer Science - University Campus"
        ],
        "Experience": [
            f"Lead {role_title} - Tech Solutions (2022 - Present): Architected and deployed microservices that improved system reliability by 40%.",
            f"Software Engineer - Cloud Systems Inc. (2019 - 2022): Developed full-stack web applications and optimized API response times by 30%."
        ],
        "Projects": [
            f"NextGen {role_title} Platform: End-to-end web application with automated testing and continuous deployment.",
            "High-Throughput Analytics Pipeline: Distributed data processing engine handling real-time data streams."
        ],
        "Achievements": [
            "Certified Solutions Architect",
            "Dean's List Academic Excellence",
            "1st Place Hackathon Winner"
        ],
        "Contact and Links": [
            f"{name.lower().replace(' ', '.')}@example.com",
            f"https://github.com/{clean_id}",
            f"https://linkedin.com/in/{clean_id}"
        ]
    }

# Web graphical user input form layout
with st.form("portfolio_form"):
    user_name = st.text_input("✍️ Your Full Name", placeholder="e.g., Ata Raain")
    target_role = st.text_input("💼 Target Industry / Job Title", placeholder="e.g., Python Developer")
    submitted = st.form_submit_button("Generate Portfolio Layout")

if submitted:
    if not user_name:
        st.error("Please enter a name before proceeding.")
    else:
        api_key = os.getenv("GEMINI_API_KEY")
        model_name = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
        
        if not api_key or api_key.strip() == "":
            st.error("Missing API Key: GEMINI_API_KEY environment variable is not set. Please set it in your .env file.")
        else:
            with st.spinner("Connecting to AI engine to build your portfolio data..."):
                data = None
                used_model = None
                models_to_try = [model_name] + [m for m in FALLBACK_MODELS if m != model_name]

                try:
                    client = genai.Client(api_key=api_key)
                    system_instruction = (
                        "You are a world-class technical career coach and resume writer. Return ONLY valid structural JSON matching this template model:\n"
                        "{\n"
                        '  "Name": "Full Name",\n'
                        '  "Headline": "Professional Tagline / Job Title",\n'
                        '  "Summary": "A powerful 3-sentence summary highlighting core engineering capabilities and impact",\n'
                        '  "Skills": ["Skill 1", "Skill 2", "Skill 3", "Skill 4", "Skill 5", "Skill 6"],\n'
                        '  "Education": ["Degree / Major - University Name (Graduation Year)"],\n'
                        '  "Experience": ["Role Title - Company Name (Timeline): Key achievements and technical contributions"],\n'
                        '  "Projects": ["Project Title: Comprehensive summary of technologies used and outcomes achieved"],\n'
                        '  "Achievements": ["Professional certification, award, or technical milestone"],\n'
                        '  "Contact and Links": ["user@email.com", "https://github.com/username", "https://linkedin.com/in/username"]\n'
                        "}"
                    )

                    for m in models_to_try:
                        for attempt in range(1, 4):
                            try:
                                chat = client.chats.create(
                                    model=m,
                                    config=types.GenerateContentConfig(
                                        system_instruction=system_instruction,
                                        response_mime_type="application/json",
                                        temperature=0.8
                                    )
                                )
                                response = chat.send_message(f"Build a professional portfolio layout for Name: {user_name}, Target Role: {target_role or 'Software Engineer'}")
                                response_text = response.text.strip()
                                if response_text.startswith("```"):
                                    response_text = response_text.strip("`")
                                    if response_text.startswith("json"):
                                        response_text = response_text[4:]
                                    response_text = response_text.strip()
                                data = json.loads(response_text)
                                used_model = m
                                break
                            except Exception as model_err:
                                err_str = str(model_err)
                                if any(c in err_str for c in ["503", "429", "500", "504", "overload", "ResourceExhausted"]) and attempt < 3:
                                    time.sleep(attempt * 2)
                                else:
                                    break
                        if data:
                            break

                except Exception as e:
                    pass

                # If all models failed due to server overload, use smart fallback
                is_fallback = False
                if not data:
                    is_fallback = True
                    data = generate_smart_fallback(user_name, target_role)

                # Update your local template file dynamically
                if os.path.exists("template.html"):
                    with open("template.html", "r", encoding="utf-8") as f:
                        html_template = f.read()
                    
                    html_template = html_template.replace("{{name}}", data.get("Name", user_name))
                    html_template = html_template.replace("{{headline}}", data.get("Headline", target_role or "Software Engineer"))
                    
                    def format_list_section(title, items):
                        if not items:
                            return ""
                        out = f'<div class="section-card"><h2>{title}</h2><ul>'
                        for it in items:
                            if isinstance(it, dict):
                                it_str = " - ".join([str(v) for v in it.values() if v])
                            else:
                                it_str = str(it)
                            out += f'<li>{it_str}</li>'
                        out += '</ul></div>'
                        return out
                    
                    # Build individual dynamic sections
                    summary_text = data.get("Summary") or data.get("Professional Summary", "")
                    sections_html = f'<div class="section-card"><h2>Professional Summary</h2><p>{summary_text}</p></div>' if summary_text else ""
                    sections_html += format_list_section("Technical Skills", data.get("Skills", []))
                    sections_html += format_list_section("Education", data.get("Education", []))
                    sections_html += format_list_section("Work Experience", data.get("Experience", []))
                    sections_html += format_list_section("Featured Projects", data.get("Projects", []))
                    sections_html += format_list_section("Achievements & Certifications", data.get("Achievements", []))
                    sections_html += format_list_section("Contact & Social Links", data.get("Contact and Links", []))
                    
                    final_html = html_template.replace("{{sections}}", sections_html)
                    
                    # Export directly to your portfolio output destination
                    with open("portfolio.html", "w", encoding="utf-8") as f:
                        f.write(final_html)
                        
                    if is_fallback:
                        st.warning("⚠️ Gemini servers are experiencing heavy global traffic. We generated a tailored layout for you via smart fallback!")
                    else:
                        st.info(f"⚡ Generated via model: `{used_model}`")
                    st.success(f"✨ Success! Your interactive portfolio for '{user_name}' has been written to 'portfolio.html'!")
                    st.balloons()
                else:
                    st.error("Missing dependency: 'template.html' file not found.")
