import os
import sys
import json
import time
import argparse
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

FALLBACK_MODELS = ["gemini-3.6-flash", "gemini-3.7-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"]

def clean_text(text):
    """Removes unnecessary spaces and blank lines"""
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join([line for line in lines if line])

def build_html_section(title, content):
    """Generates an HTML component dynamically if content is available"""
    if not content:
        return ""
    html = f'<div class="section-card"><h2>{title}</h2>'
    if isinstance(content, list):
        html += '<ul>'
        for item in content:
            if isinstance(item, dict):
                item_str = " - ".join([str(v) for k, v in item.items() if v])
                html += f'<li>{item_str}</li>'
            else:
                html += f'<li>{item}</li>'
        html += '</ul>'
    else:
        html += f'<p>{content}</p>'
    html += '</div>'
    return html

def generate_smart_fallback(name, role):
    """Generates a realistic, professional portfolio layout offline when API servers are overloaded"""
    role_title = role if role else "Software Engineer"
    clean_id = name.lower().replace(" ", "")
    return {
        "Name": name,
        "Headline": f"{role_title} | Building Scalable Systems & High-Performance Applications",
        "Professional Summary": (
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

def query_gemini_with_retry(client, primary_model, prompt_content, system_instruction, is_creative=True):
    """Queries Gemini with exponential backoff retry and automatic fallback model cascading on overload"""
    models_to_try = [primary_model] + [m for m in FALLBACK_MODELS if m != primary_model]
    last_error = None

    for model in models_to_try:
        for attempt in range(1, 4):
            try:
                print(f"🚀 Connecting to Gemini AI [{model}] (Attempt {attempt}/3)...", flush=True)
                chat = client.chats.create(
                    model=model,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        temperature=0.85 if is_creative else 0.0
                    )
                )
                response = chat.send_message(prompt_content)
                parsed_text = response.text.strip()
                if parsed_text.startswith("```"):
                    parsed_text = parsed_text.strip("`")
                    if parsed_text.startswith("json"):
                        parsed_text = parsed_text[4:]
                    parsed_text = parsed_text.strip()
                return json.loads(parsed_text), model
            except Exception as e:
                last_error = e
                err_msg = str(e)
                is_overload = any(code in err_msg for code in ["503", "429", "500", "504", "ResourceExhausted", "overloaded", "quota"])
                if is_overload and attempt < 3:
                    wait_time = attempt * 2
                    print(f"⏳ Gemini server is busy/overloaded (503/429). Retrying in {wait_time}s...", flush=True)
                    time.sleep(wait_time)
                else:
                    break
        print(f"🔄 Model '{model}' encountered high load. Trying alternative model in cascade...", flush=True)

    raise last_error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def render_portfolio(data, output_path):
    template_path = os.path.join(BASE_DIR, "template.html")
    if not os.path.exists(template_path):
        print("❌ Dependency Error: Master template file 'template.html' is missing.", flush=True)
        sys.exit(1)

    with open(template_path, "r", encoding="utf-8") as f:
        html_template = f.read()

    # Hydrate base fields dynamically
    name = data.get("Name") or "Professional Portfolio"
    headline = data.get("Headline") or ""
    html_template = html_template.replace("{{name}}", name)
    html_template = html_template.replace("{{headline}}", headline)

    # Construct complete responsive blocks on the fly
    sections_html = ""
    summary = data.get("Professional Summary") or data.get("Summary", "")
    sections_html += build_html_section("Professional Summary", summary)
    sections_html += build_html_section("Technical Skills", data.get("Skills", []))
    sections_html += build_html_section("Education", data.get("Education", []))
    sections_html += build_html_section("Work Experience", data.get("Experience", []))
    sections_html += build_html_section("Featured Projects", data.get("Projects", []))
    sections_html += build_html_section("Achievements & Certifications", data.get("Achievements", []))
    sections_html += build_html_section("Contact & Social Links", data.get("Contact and Links", []))

    final_html = html_template.replace("{{sections}}", sections_html)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(final_html)
    print(f"✨ SUCCESS! A dynamic portfolio for '{name}' has been built and exported to: {output_path}", flush=True)

def main():
    parser = argparse.ArgumentParser(description="AI Portfolio Generator - Generate a professional portfolio using Gemini AI")
    parser.add_argument("--name", help="Your full name (generates portfolio automatically)")
    parser.add_argument("--role", default="", help="Target job title or industry (e.g., Full Stack Developer, Data Scientist)")
    parser.add_argument("--input", help="Path to input text resume file (optional)")
    parser.add_argument("--output", default="portfolio.html", help="Path to output HTML file")
    parser.add_argument("--mock", action="store_true", help="Trigger fallback offline engine")
    parser.add_argument("--creative", action="store_true", help="Interactively generate portfolio from name and role")
    args = parser.parse_args()

    # If mock mode is requested, generate offline portfolio immediately without requiring input file or API key
    if args.mock:
        print("ℹ Mock mode activated. Generating fallback layout...", flush=True)
        mock_data = generate_smart_fallback(args.name or "Mock User", args.role or "Software Intern")
        render_portfolio(mock_data, args.output)
        return

    # Determine input mode: Name-based Generation VS File-based Parsing
    is_name_mode = False
    user_name = ""
    target_role = ""

    if args.name:
        user_name = args.name.strip()
        target_role = args.role.strip() or "Software Engineer"
        is_name_mode = True
    elif args.input:
        # Standard resume file input
        if not os.path.exists(args.input):
            print(f"❌ Configuration Error: Input file '{args.input}' was not found.", flush=True)
            sys.exit(1)

        with open(args.input, "r", encoding="utf-8") as f:
            raw_resume = f.read()
        cleaned_resume = clean_text(raw_resume)

        if len(cleaned_resume.strip()) < 40:
            print("❌ Validation Error: The provided resume content is empty or too short (critically insufficient).", flush=True)
            sys.exit(1)
        is_name_mode = False
    else:
        # Interactive prompt mode: ask user for name and role
        print("\n===========================================")
        print("🎨  AI PORTFOLIO GENERATOR (GEMINI POWERED) 🎨")
        print("===========================================")
        try:
            user_name = input("✍️ Please enter your FULL NAME: ").strip()
            while not user_name:
                user_name = input("❌ Name cannot be blank. Enter your full name: ").strip()

            target_role = input("💼 Enter your Target Job Role [Default: Software Engineer]: ").strip()
            if not target_role:
                target_role = "Software Engineer"
            is_name_mode = True
        except (EOFError, KeyboardInterrupt):
            print("\nOperation cancelled.", flush=True)
            sys.exit(0)

    load_dotenv(os.path.join(BASE_DIR, ".env"))
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

    if not api_key or api_key.strip() == "":
        print("❌ Environment Error: GEMINI_API_KEY missing or not recognized.", flush=True)
        sys.exit(1)

    if is_name_mode:
        print(f"\n🧠 Creating professional portfolio for '{user_name}' ({target_role})...", flush=True)
        system_instruction = (
            "You are a world-class technical career coach and resume writer. "
            "The user provides a Name and a Target Job Title. "
            "Generate a highly realistic, tailored, impressive software/technology portfolio dataset for this professional. "
            "Return ONLY valid structural JSON matching this exact structure map:\n{\n"
            ' "Name": "Use the exact full name provided",\n'
            ' "Headline": "A compelling keyword-optimized industry tagline",\n'
            ' "Professional Summary": "A powerful 3-sentence summary highlighting core engineering capabilities and impact",\n'
            ' "Skills": ["Skill 1", "Skill 2", "Skill 3", "Skill 4", "Skill 5", "Skill 6", "Skill 7", "Skill 8"],\n'
            ' "Education": ["Degree / Major - University Name (Graduation Year)"],\n'
            ' "Experience": ["Role Title - Company Name (Timeline): Key achievements and technical contributions"],\n'
            ' "Projects": ["Project Title: Comprehensive summary of technologies used and outcomes achieved"],\n'
            ' "Achievements": ["Professional certification, hackathon win, or technical milestone"],\n'
            ' "Contact and Links": ["user@email.com", "https://github.com/username", "https://linkedin.com/in/username"]\n}'
        )
        prompt_content = f"Build a comprehensive, top-tier portfolio for:\nName: {user_name}\nTarget Role: {target_role}"
    else:
        print(f"\n🧠 Parsing resume file with AI engine...", flush=True)
        system_instruction = (
            "You are a factual parsing engine. Parse the user's plain text resume into JSON structure. "
            "Strict Rule: You must ONLY use facts explicitly stated inside the resume text.\n"
            "Return ONLY valid structural JSON matching this exact structure map:\n"
            "{\n"
            '  "Name": "Full Name",\n'
            '  "Headline": "Professional Headline / Job Title",\n'
            '  "Professional Summary": "Summary of experience",\n'
            '  "Skills": ["Skill 1", "Skill 2"],\n'
            '  "Education": ["Degree - Institution (Year)"],\n'
            '  "Experience": ["Role - Company (Timeline): Description"],\n'
            '  "Projects": ["Project Name: Description"],\n'
            '  "Achievements": ["Achievement or Certification"],\n'
            '  "Contact and Links": ["developer@email.com", "https://github.com"]\n'
            "}"
        )
        prompt_content = f"Process this framework text into structured JSON schema:\n\n{cleaned_resume}"

    try:
        client = genai.Client(api_key=api_key)
        resume_data, used_model = query_gemini_with_retry(
            client=client,
            primary_model=model_name,
            prompt_content=prompt_content,
            system_instruction=system_instruction,
            is_creative=is_name_mode
        )
        print(f"✅ Successfully generated portfolio data via '{used_model}'.", flush=True)
    except Exception as e:
        if is_name_mode:
            print(f"\n⚠️ Gemini servers are currently overloaded/busy ({e}).", flush=True)
            print("🛡️ Generating high-quality tailored layout via smart fallback engine...", flush=True)
            resume_data = generate_smart_fallback(user_name, target_role)
        else:
            print(f"❌ Network/API Error: Connection failed unexpectedly after retries. Details: {e}", flush=True)
            sys.exit(1)

    render_portfolio(resume_data, args.output)

if __name__ == "__main__":
    main()
