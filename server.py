import os
import json
import http.server
import socketserver
import io
from email.message import Message
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Optional robust document extraction libraries
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None

load_dotenv()

PORT = 8080

def extract_text_from_bytes(file_bytes, filename):
    """Detects file extension and extracts text structures safely"""
    _, ext = os.path.splitext(filename.lower())
    print(f"🔍 Analyzing document extension: '{ext}'")
    
    if not file_bytes:
        return ""

    try:
        if ext == '.txt':
            return file_bytes.decode('utf-8', errors='ignore').strip()
            
        elif ext == '.pdf':
            if PdfReader is None:
                print("⚠️ PyPDF library not installed. Defaulting to raw string approximation.")
                return file_bytes.decode('utf-8', errors='ignore').strip()
            print("⏳ Parsing PDF data streams...")
            pdf_stream = io.BytesIO(file_bytes)
            reader = PdfReader(pdf_stream)
            text_runs = [page.extract_text() for page in reader.pages if page.extract_text()]
            return "\n".join(text_runs).strip()
            
        elif ext in ['.docx', '.doc']:
            if Document is None:
                print("⚠️ Python-Docx library not installed. Defaulting to raw string approximation.")
                return file_bytes.decode('utf-8', errors='ignore').strip()
            print("⏳ Parsing Microsoft Word layout streams...")
            doc_stream = io.BytesIO(file_bytes)
            doc = Document(doc_stream)
            text_runs = [p.text for p in doc.paragraphs if p.text]
            return "\n".join(text_runs).strip()
            
        elif ext == '.csv':
            print("⏳ Parsing CSV tabular matrix datasets...")
            raw_csv = file_bytes.decode('utf-8', errors='ignore')
            text_runs = [line.replace(',', ' | ') for line in raw_csv.splitlines() if line.strip()]
            return "\n".join(text_runs).strip()
            
    except Exception as e:
        print(f"⚠️ Document Reader Extraction Warning ({filename}): {e}")
        
    return file_bytes.decode('utf-8', errors='ignore').strip()

class PortfolioRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.path = '/index.html'
        return super().do_GET()

    def do_POST(self):
        if self.path in ['/generate', 'generate', 'generate/']:
            print("\n📥 Form payload received! Dissecting request block stream...")
            try:
                content_type = self.headers.get('Content-Type', '')
                content_length = int(self.headers.get('Content-Length', 0))
                
                if 'multipart/form-data' not in content_type:
                    self.send_error(400, "Bad Request: Form must be multipart/form-data")
                    return

                # Read raw input stream data packets safely
                raw_body = self.rfile.read(content_length)
                
                # Split fields correctly by formatting a simulated email container structure
                msg = Message()
                msg['Content-Type'] = content_type
                boundary_token = msg.get_param('boundary')
                if not boundary_token:
                    self.send_error(400, "Bad Request: Missing form boundary definition.")
                    return
                    
                boundary = b"--" + boundary_token.encode('utf-8')
                parts = raw_body.split(boundary)
                
                user_name = ""
                target_role = ""
                file_content = ""
                filename = ""

                for part in parts:
                    if not part.strip() or part.strip() == b'--':
                        continue
                    try:
                        headers, body = part.split(b'\r\n\r\n', 1)
                    except ValueError:
                        continue
                        
                    headers_str = headers.decode('utf-8', errors='ignore')
                    
                    # Clean up trailing boundary line breaks safely
                    if body.endswith(b'\r\n'):
                        body = body[:-2]

                    if 'name="username"' in headers_str:
                        user_name = body.decode('utf-8', errors='ignore').strip()
                    elif 'name="role"' in headers_str:
                        target_role = body.decode('utf-8', errors='ignore').strip()
                    elif 'name="resume_file"' in headers_str and 'filename="' in headers_str:
                        for line in headers_str.splitlines():
                            if 'filename=' in line:
                                filename = line.split('filename=')[-1].strip('" ')
                        if filename and body:
                            file_content = extract_text_from_bytes(body, filename)

                print(f"👤 Name extracted: '{user_name}'")
                print(f"💼 Role extracted: '{target_role}'")
                if file_content:
                    print(f"📄 Document context parsed successfully: '{filename}'")

                api_key = os.getenv("GEMINI_API_KEY")
                model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

                client = genai.Client(api_key=api_key)

                if file_content:
                    print("🔒 Compliance Mode: Restricting AI output facts to match input document...")
                    system_instruction = (
                        f"You are a factual parsing engine. Parse the user's provided document background text into a clean portfolio structure layout. "
                        f"Strict Rule: You must ONLY use qualifications, timelines, and tools explicitly stated in the context. "
                        f"Do NOT invent fields. Enforce the profile user name as: {user_name} and target tagline context matching: {target_role}."
                    )
                    prompt_input = f"Extract parameters into clean structural schema fields based strictly on this source data:\n\n{file_content}"
                else:
                    print("🎨 Creative Mode: Generating tailored professional portfolio framework from scratch...")
                    system_instruction = (
                        f"You are an AI career writer. Creatively brainstorm a realistic entry-level tech portfolio "
                        f"blueprint tailored for Name: {user_name} targeting the domain of {target_role}."
                    )
                    prompt_input = f"Build resume values matching Name: {user_name}, Target Role: {target_role}"

                system_instruction += (
                    "\nReturn ONLY valid structural JSON matching this model structure template. Do NOT wrap output inside markdown tags:\n"
                    "{\n"
                    '  "Name": "string",\n'
                    '  "Headline": "string",\n'
                    '  "Summary": "string",\n'
                    '  "Skills": ["array of strings"],\n'
                    '  "Projects": ["array of strings"]\n'
                    "}"
                )

                print("🚀 Forwarding structural compilation payload to Gemini API...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt_input,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json"
                    )
                )

                data = json.loads(response.text.strip())

                if os.path.exists("template.html"):
                    with open("template.html", "r", encoding="utf-8") as f:
                        html_template = f.read()

                    html_template = html_template.replace("{{name}}", data.get("Name", user_name))
                    html_template = html_template.replace("{{headline}}", data.get("Headline", target_role))

                    sections_html = f'<div class="section-card"><h2>Professional Summary</h2><p>{data.get("Summary", "")}</p></div>'
                    sections_html += '<div class="section-card"><h2>Technical Skills</h2><ul>'
                    for skill in data.get("Skills", []):
                        sections_html += f'<li>{skill}</li>'
                    sections_html += '</ul></div><div class="section-card"><h2>Projects</h2><ul>'
                    for proj in data.get("Projects", []):
                        sections_html += f'<li>{proj}</li>'
                    sections_html += '</ul></div>'

                    final_html = html_template.replace("{{sections}}", sections_html)

                    with open("portfolio.html", "w", encoding="utf-8") as f:
                        f.write(final_html)

                    print("✨ 'portfolio.html' built successfully! Redirecting browser tab view...")
                    self.send_response(303)
                    self.send_header('Location', '/portfolio.html')
                    self.end_headers()
                else:
                    self.send_error(500, "Missing dependency source: 'template.html'")
                    
            except Exception as e:
                print(f"❌ Server Runtime Crash Encountered: {e}")
                self.send_error(500, f"Script break details: {e}")
        else:
            return super().do_POST()
with socketserver.TCPServer(("", PORT), PortfolioRequestHandler) as httpd:
    print(f"🚀 Multi-Format File-Parsing Server Active! Open your browser at: http://localhost:{PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web server connection safely...")

