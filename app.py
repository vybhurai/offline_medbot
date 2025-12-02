from flask import Flask, render_template, request, jsonify, send_file
import requests
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
import os

app = Flask(__name__)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "gemma2:2b"  # Fast and accurate model - change back to "phi3" if needed
MAX_TOKENS = 150  # Limit response length for faster generation
MAX_TOKENS_QUESTION = 30  # Even shorter for generating questions (speed optimization)

# Store conversation state
conversation_data = {
    "bot_questions": [],  # Will be generated dynamically
    "patient_answers": [],
    "patient_questions": [],
    "bot_replies": [],
    "language": "en",  # Default language
    "max_questions": 5  # Maximum questions in Phase 1
}

# Language names mapping
LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam"
}

def call_llm(prompt: str, max_tokens: int = None) -> str:
    """Call local LLM via Ollama HTTP API and return the response text."""
    if max_tokens is None:
        max_tokens = MAX_TOKENS
    
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_predict": max_tokens,  # Limit output tokens for faster generation
            "temperature": 0.7,  # Lower temperature = faster, more focused responses
            "top_p": 0.9,
            "top_k": 40
        }
    }
    
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()
    except Exception as e:
        return f"Error connecting to LLM: {str(e)}"

@app.route('/')
def index():
    """Render the main page."""
    return render_template('index.html')

@app.route('/api/reset', methods=['POST'])
def reset_conversation():
    """Reset the conversation data."""
    global conversation_data
    conversation_data = {
        "bot_questions": [],  # Will be generated dynamically
        "patient_answers": [],
        "patient_questions": [],
        "bot_replies": [],
        "language": "en",
        "max_questions": 5
    }
    return jsonify({"status": "success"})

@app.route('/api/set_language', methods=['POST'])
def set_language():
    """Set the conversation language."""
    data = request.json
    lang = data.get('language', 'en')
    conversation_data['language'] = lang
    return jsonify({"status": "success", "language": lang})

@app.route('/api/get_bot_question', methods=['GET'])
def get_bot_question():
    """Generate the next bot question dynamically based on previous answers."""
    index = len(conversation_data["patient_answers"])
    max_questions = conversation_data.get("max_questions", 5)
    
    if index >= max_questions:
        return jsonify({"completed": True})
    
    lang = conversation_data.get('language', 'en')
    lang_name = LANGUAGE_NAMES.get(lang, 'English')
    
    # Generate contextual question based on previous answers
    if index == 0:
        # First question is always about main symptoms
        question_en = "What main symptoms are you experiencing?"
    else:
        # Build concise context from previous Q&A including all previous questions
        last_answer = conversation_data["patient_answers"][-1]
        previous_questions = "\n".join([f"- {q}" for q in conversation_data["bot_questions"]])
        
        # Generate next question using LLM with shorter, faster prompt
        prompt = f"""Medical triage question {index + 1} of {max_questions}.
Last answer: {last_answer}

Questions already asked:
{previous_questions}

Ask ONE NEW brief follow-up question about:
- Duration/severity
- Related symptoms  
- Medical history

DO NOT repeat or rephrase questions already asked above.

Question:"""
        
        question_en = call_llm(prompt, MAX_TOKENS_QUESTION).strip()
        # Clean up any extra formatting (markdown symbols, quotes, labels, etc.)
        question_en = question_en.replace('"', '').replace('Question:', '').replace('\n', ' ')
        question_en = question_en.replace('*', '').replace('#', '').replace('_', '')
        question_en = question_en.strip()
        # Ensure it ends with question mark
        if not question_en.endswith('?'):
            question_en += '?'
    
    # Store the generated question
    conversation_data["bot_questions"].append(question_en)
    
    # Translate if needed
    if lang != 'en':
        translate_prompt = f"Translate this medical question to {lang_name}. Return ONLY the translation:\n\n{question_en}"
        question_translated = call_llm(translate_prompt)
    else:
        question_translated = question_en
    
    return jsonify({
        "question": question_translated,
        "index": index,
        "total": max_questions
    })

@app.route('/api/submit_answer', methods=['POST'])
def submit_answer():
    """Submit patient answer to bot question."""
    data = request.json
    answer = data.get('answer', '').strip()
    
    # Basic validation - just check if answer is not empty or too short
    if len(answer) < 2:
        return jsonify({
            "status": "error",
            "message": "Please provide a more detailed answer.",
            "reason": "Answer is too short"
        })
    
    # Store the answer
    conversation_data["patient_answers"].append(answer)
    
    # Check if all questions answered (compare against max_questions, not bot_questions length)
    max_questions = conversation_data.get("max_questions", 5)
    if len(conversation_data["patient_answers"]) >= max_questions:
        return jsonify({
            "status": "success", 
            "phase_complete": True,
            "generate_summary": True
        })
    else:
        return jsonify({"status": "success", "phase_complete": False})

@app.route('/api/symptom_summary', methods=['GET'])
def symptom_summary():
    """Generate symptom summary with tags and risk level after phase 1."""
    
    lang = conversation_data.get('language', 'en')
    lang_name = LANGUAGE_NAMES.get(lang, 'English')
    
    # Create comprehensive summary prompt with multilingual support
    summary_prompt = f"""
You are a medical assistant. Patient responses may be in {lang_name} or English.
Analyze and provide summary in {lang_name}.

Patient Responses:
1. Main symptoms: {conversation_data["patient_answers"][0] if len(conversation_data["patient_answers"]) > 0 else "N/A"}
2. Duration: {conversation_data["patient_answers"][1] if len(conversation_data["patient_answers"]) > 1 else "N/A"}
3. Fever/chills/body pain: {conversation_data["patient_answers"][2] if len(conversation_data["patient_answers"]) > 2 else "N/A"}
4. Breathing/chest issues: {conversation_data["patient_answers"][3] if len(conversation_data["patient_answers"]) > 3 else "N/A"}
5. Medical history: {conversation_data["patient_answers"][4] if len(conversation_data["patient_answers"]) > 4 else "N/A"}

Provide in {lang_name}:
1. A 2-3 sentence medical summary
2. Symptom tags (3-5 key symptoms in English for consistency)
3. Risk level: LOW, MEDIUM, or HIGH
4. Brief risk explanation

Return ONLY JSON:
{{
  "summary": "Summary in {lang_name}",
  "tags": ["fever", "sore throat"],
  "risk_level": "MEDIUM",
  "risk_reason": "Reason in {lang_name}"
}}
"""
    
    summary_result = call_llm(summary_prompt)
    
    # Parse result
    try:
        json_str = summary_result
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()
        
        summary_data = json.loads(json_str)
        return jsonify({
            "status": "success",
            "summary": summary_data.get("summary", "Symptom information collected."),
            "tags": summary_data.get("tags", []),
            "risk_level": summary_data.get("risk_level", "MEDIUM"),
            "risk_reason": summary_data.get("risk_reason", "Further evaluation recommended.")
        })
    except (json.JSONDecodeError, IndexError):
        # Fallback
        return jsonify({
            "status": "success",
            "summary": "Patient has reported symptoms requiring medical evaluation.",
            "tags": ["general symptoms"],
            "risk_level": "MEDIUM",
            "risk_reason": "Medical consultation recommended."
        })

@app.route('/api/ask_bot', methods=['POST'])
def ask_bot():
    """Patient asks a question to the bot."""
    data = request.json
    question = data.get('question', '')
    lang = conversation_data.get('language', 'en')
    lang_name = LANGUAGE_NAMES.get(lang, 'English')
    
    conversation_data["patient_questions"].append(question)
    
    # Build context from Phase 1 answers for personalized Phase 2 responses
    patient_context = f"""
Patient's reported symptoms from assessment:
1. Main symptoms: {conversation_data["patient_answers"][0] if len(conversation_data["patient_answers"]) > 0 else "Not provided"}
2. Duration: {conversation_data["patient_answers"][1] if len(conversation_data["patient_answers"]) > 1 else "Not provided"}
3. Fever/chills/body pain: {conversation_data["patient_answers"][2] if len(conversation_data["patient_answers"]) > 2 else "Not provided"}
4. Breathing/chest issues: {conversation_data["patient_answers"][3] if len(conversation_data["patient_answers"]) > 3 else "Not provided"}
5. Medical history: {conversation_data["patient_answers"][4] if len(conversation_data["patient_answers"]) > 4 else "Not provided"}
"""
    
    # Create multilingual prompt with Phase 1 context
    if lang != 'en':
        prompt = f"""
You are a medical assistant. The patient may ask in {lang_name} or English.

{patient_context}

Patient's question: {question}

Provide a brief, contextual answer (2-3 sentences) in {lang_name} based on their symptoms above. If serious, advise to consult a doctor.
"""
    else:
        prompt = f"""
You are a medical assistant. Answer briefly in 2-3 sentences.

{patient_context}

Patient's question: {question}

Provide a contextual answer based on their reported symptoms above.
"""
    
    reply = call_llm(prompt)
    conversation_data["bot_replies"].append(reply)
    
    return jsonify({
        "reply": reply,
        "count": len(conversation_data["patient_questions"])
    })

@app.route('/api/get_analysis', methods=['GET'])
def get_analysis():
    """Generate final analysis based on all conversations."""
    
    lang = conversation_data.get('language', 'en')
    lang_name = LANGUAGE_NAMES.get(lang, 'English')
    
    # First, get urgency/triage assessment
    triage_prompt = f"""
You are a medical triage assistant. Patient responses may be in {lang_name} or English.
Provide assessment in {lang_name}.

Symptoms: {', '.join(conversation_data["patient_answers"][:3])}

Provide:
1. Urgency level: LOW, MEDIUM, HIGH, or EMERGENCY
2. Where to seek care (in {lang_name})
3. Brief reason (in {lang_name})

Return ONLY JSON:
{{
  "urgency": "MEDIUM",
  "care_location": "Care location in {lang_name}",
  "reason": "Reason in {lang_name}"
}}
"""
    
    triage_result = call_llm(triage_prompt)
    
    # Parse triage result
    triage_data = {"urgency": "MEDIUM", "care_location": "Schedule Doctor Appointment", "reason": "Unable to assess"}
    try:
        triage_str = triage_result
        if "```json" in triage_str:
            triage_str = triage_str.split("```json")[1].split("```")[0].strip()
        elif "```" in triage_str:
            triage_str = triage_str.split("```")[1].split("```")[0].strip()
        triage_data = json.loads(triage_str)
    except:
        pass
    
    # Then get department and tests recommendation with reasoning
    analysis_prompt = f"""
Based on these symptoms (may be in {lang_name} or English), provide medical recommendations.
Provide all text in {lang_name}.

Symptoms: {conversation_data["patient_answers"][:3]}

Provide in {lang_name}:
1. One most appropriate medical department
2. 1-3 diagnostic tests
3. Clear reasoning explaining WHY

Return ONLY JSON format:
{{
  "department": "Department name in {lang_name}",
  "tests": ["Test 1 in {lang_name}", "Test 2 in {lang_name}"],
  "department_reasoning": "Explanation in {lang_name}",
  "tests_reasoning": "Explanation in {lang_name}"
}}
"""
    
    analysis_result = call_llm(analysis_prompt)
    
    # Try to parse JSON - handle markdown code blocks
    try:
        # Remove markdown code blocks if present
        json_str = analysis_result
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()
        
        rec = json.loads(json_str)
        return jsonify({
            "status": "success",
            "department": rec.get("department", "N/A"),
            "tests": rec.get("tests", []),
            "department_reasoning": rec.get("department_reasoning", "Based on your reported symptoms."),
            "tests_reasoning": rec.get("tests_reasoning", "These tests help evaluate your condition."),
            "urgency": triage_data.get("urgency", "MEDIUM"),
            "care_location": triage_data.get("care_location", "Schedule Doctor Appointment"),
            "triage_reason": triage_data.get("reason", ""),
            "raw": analysis_result
        })
    except (json.JSONDecodeError, IndexError):
        # Fallback: try to extract info manually
        department = "General Medicine"
        tests = []
        if "department" in analysis_result.lower():
            lines = analysis_result.split('\n')
            for line in lines:
                if '"department"' in line or "'department'" in line:
                    department = line.split(':')[1].strip().strip(',"\'')
        return jsonify({
            "status": "success",
            "department": department,
            "tests": tests,
            "department_reasoning": "Based on your reported symptoms.",
            "tests_reasoning": "These tests help evaluate your condition.",
            "urgency": triage_data.get("urgency", "MEDIUM"),
            "care_location": triage_data.get("care_location", "Schedule Doctor Appointment"),
            "triage_reason": triage_data.get("reason", ""),
            "raw": analysis_result
        })

@app.route('/api/conversation_summary', methods=['GET'])
def conversation_summary():
    """Get the current conversation summary."""
    return jsonify({
        "bot_questions": conversation_data["bot_questions"],
        "patient_answers": conversation_data["patient_answers"],
        "patient_questions": conversation_data["patient_questions"],
        "bot_replies": conversation_data["bot_replies"]
    })

@app.route('/api/generate_pdf', methods=['POST'])
def generate_pdf():
    """Generate a professional PDF medical report."""
    data = request.json
    
    # Create reports directory if it doesn't exist
    if not os.path.exists('reports'):
        os.makedirs('reports')
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'reports/medical_report_{timestamp}.pdf'
    
    # Create PDF
    doc = SimpleDocTemplate(filename, pagesize=A4)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2563eb'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#1e40af'),
        spaceAfter=12,
        spaceBefore=20
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=14,
        textColor=colors.HexColor('#3b82f6'),
        spaceAfter=10,
        spaceBefore=15
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=10,
        alignment=TA_JUSTIFY
    )
    
    # Title
    story.append(Paragraph("🏥 MEDICAL TRIAGE REPORT", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Header information
    report_info = [
        ['Report Date:', datetime.now().strftime('%B %d, %Y')],
        ['Report Time:', datetime.now().strftime('%I:%M %p')],
        ['Report ID:', f'MTR-{timestamp}']
    ]
    
    info_table = Table(report_info, colWidths=[2*inch, 4*inch])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#64748b')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.3*inch))
    
    # Patient Symptom Assessment
    story.append(Paragraph("PATIENT SYMPTOM ASSESSMENT", heading_style))
    
    for i, (question, answer) in enumerate(zip(conversation_data["bot_questions"], conversation_data["patient_answers"]), 1):
        story.append(Paragraph(f"<b>Q{i}:</b> {question}", subheading_style))
        story.append(Paragraph(f"<i>Response:</i> {answer}", normal_style))
        story.append(Spacer(1, 0.1*inch))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Symptom Summary (if provided)
    if data.get('symptom_summary'):
        story.append(Paragraph("SYMPTOM SUMMARY", heading_style))
        story.append(Paragraph(data['symptom_summary'], normal_style))
        
        if data.get('symptom_tags'):
            tags_text = ', '.join(data['symptom_tags'])
            story.append(Paragraph(f"<b>Identified Symptoms:</b> {tags_text}", normal_style))
        
        if data.get('risk_level'):
            risk_color = {
                'LOW': '#10b981',
                'MEDIUM': '#f59e0b',
                'HIGH': '#ef4444',
                'EMERGENCY': '#dc2626'
            }.get(data['risk_level'], '#64748b')
            
            story.append(Paragraph(
                f"<b>Risk Assessment:</b> <font color='{risk_color}'>{data['risk_level']} RISK</font>",
                normal_style
            ))
            
            if data.get('risk_reason'):
                story.append(Paragraph(f"<i>{data['risk_reason']}</i>", normal_style))
        
        story.append(Spacer(1, 0.2*inch))
    
    # Patient Questions (if any)
    if conversation_data["patient_questions"]:
        story.append(Paragraph("PATIENT INQUIRIES", heading_style))
        
        for i, (question, reply) in enumerate(zip(conversation_data["patient_questions"], conversation_data["bot_replies"]), 1):
            story.append(Paragraph(f"<b>Patient Question {i}:</b> {question}", subheading_style))
            story.append(Paragraph(f"<i>Medical Assistant Response:</i> {reply}", normal_style))
            story.append(Spacer(1, 0.1*inch))
        
        story.append(Spacer(1, 0.2*inch))
    
    # Triage Assessment
    story.append(Paragraph("TRIAGE ASSESSMENT", heading_style))
    
    urgency = data.get('urgency', 'MEDIUM')
    urgency_color = {
        'LOW': '#10b981',
        'MEDIUM': '#f59e0b',
        'HIGH': '#ef4444',
        'EMERGENCY': '#dc2626'
    }.get(urgency, '#64748b')
    
    story.append(Paragraph(
        f"<b>Priority Level:</b> <font color='{urgency_color}'>{urgency} PRIORITY</font>",
        normal_style
    ))
    story.append(Paragraph(f"<b>Recommended Action:</b> {data.get('care_location', 'Consult Doctor')}", normal_style))
    
    if data.get('triage_reason'):
        story.append(Paragraph(f"<i>{data['triage_reason']}</i>", normal_style))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Medical Recommendations
    story.append(Paragraph("MEDICAL RECOMMENDATIONS", heading_style))
    
    story.append(Paragraph(f"<b>Recommended Department:</b> {data.get('department', 'General Medicine')}", normal_style))
    
    if data.get('department_reasoning'):
        story.append(Paragraph(f"<b>Reasoning:</b> {data['department_reasoning']}", normal_style))
    
    story.append(Spacer(1, 0.15*inch))
    
    # Suggested Tests
    if data.get('tests'):
        story.append(Paragraph("<b>Suggested Diagnostic Tests:</b>", subheading_style))
        
        for test in data['tests']:
            story.append(Paragraph(f"• {test}", normal_style))
        
        if data.get('tests_reasoning'):
            story.append(Spacer(1, 0.1*inch))
            story.append(Paragraph(f"<b>Test Rationale:</b> {data['tests_reasoning']}", normal_style))
    
    story.append(Spacer(1, 0.3*inch))
    
    # Disclaimer
    disclaimer_style = ParagraphStyle(
        'Disclaimer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#64748b'),
        alignment=TA_JUSTIFY,
        borderColor=colors.HexColor('#e2e8f0'),
        borderWidth=1,
        borderPadding=10,
        backColor=colors.HexColor('#f8fafc')
    )
    
    disclaimer_text = """
    <b>IMPORTANT DISCLAIMER:</b> This report is generated by an AI-powered medical triage system 
    and is intended for informational purposes only. It does NOT constitute a medical diagnosis 
    or replace professional medical advice. The recommendations provided are based on symptom 
    analysis and should be reviewed by a qualified healthcare professional. Always seek immediate 
    medical attention for emergencies or if symptoms worsen. This system is designed to assist 
    in preliminary symptom assessment and should not be used as the sole basis for medical decisions.
    """
    
    story.append(Paragraph(disclaimer_text, disclaimer_style))
    
    # Build PDF
    doc.build(story)
    
    return send_file(filename, as_attachment=True, download_name=f'medical_report_{timestamp}.pdf')

if __name__ == '__main__':
    print("=== Medical Triage Chatbot - Web Interface ===")
    print("Starting server at http://localhost:5000")
    print("Make sure Ollama is running with the phi3 model!")
    app.run(debug=True, host='0.0.0.0', port=5000)
