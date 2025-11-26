import requests
import json

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "phi3"   # or "llama3"

def call_llm(prompt: str) -> str:
    """
    Call local LLM via Ollama HTTP API and return the response text.
    """
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False
    }

    response = requests.post(OLLAMA_URL, json=payload)
    response.raise_for_status()
    data = response.json()
    return data.get("response", "").strip()


def main():
    print("=== Medical Triage Chatbot (Local LLM) ===\n")

    # ---------- Conversation A: Bot asks patient ----------
    bot_questions = [
        "What main symptoms are you experiencing?",
        "Since when are you having these symptoms?",
        "Do you have fever, chills, or body pain?",
        "Do you have any difficulty in breathing, chest pain, or dizziness?",
        "Do you have any past medical conditions or are you taking any regular medicines?"
    ]

    patient_answers = []

    print("Conversation A: Bot -> Patient (5 questions)\n")
    for q in bot_questions:
        print("Bot:", q)
        ans = input("Patient: ")
        patient_answers.append(ans)
        print()

    # ---------- Conversation B: Patient asks bot ----------
    print("\nConversation B: Patient -> Bot (5 questions)\n")

    patient_questions = []
    bot_replies = []

    for i in range(5):
        q = input(f"Patient question {i+1}: ")
        patient_questions.append(q)

        prompt = f"""
You are a medical assistant chatbot. Answer the following patient question in simple language.
Question: {q}
Answer briefly within 2-3 sentences. If it is serious, advise to consult a doctor.
"""
        reply = call_llm(prompt)
        bot_replies.append(reply)
        print("Bot:", reply)
        print()

    # ---------- Final analysis: Department + Tests ----------
    print("\nAnalyzing conversations to decide department and tests...\n")

    analysis_prompt = f"""
You are an intelligent medical triage assistant.

You are given:
1. Conversation A: Bot asked 5 questions, patient answered.
2. Conversation B: Patient asked 5 questions, bot answered.

Based on symptoms and information, decide:
- Which SINGLE most appropriate doctor department the patient should consult.
  Example departments: General Medicine, Cardiology, Neurology, Dermatology,
  ENT, Orthopedics, Pulmonology, Gastroenterology, Psychiatry, Gynecology, etc.
- A list of 1 to 5 suggested diagnostic tests (if required).
  Example tests: Complete Blood Count (CBC), Chest X-Ray, ECG, Blood Sugar,
  Thyroid profile, Urine test, MRI, CT scan, etc.

Be conservative: do NOT give diagnosis. Only suggest department + tests.

Return the output STRICTLY in valid JSON format like this:

{{
  "department": "General Medicine",
  "tests": ["Complete Blood Count (CBC)", "Urine Routine Test"]
}}

Now here is the data:

Conversation A (bot questions + patient answers):
{list(zip(bot_questions, patient_answers))}

Conversation B (patient questions + bot replies):
{list(zip(patient_questions, bot_replies))}
"""

    analysis_result = call_llm(analysis_prompt)

    print("Final Recommendation (raw JSON from LLM):\n")
    print(analysis_result)

    # Try to parse JSON for nicer printing
    print("\nParsed Recommendation:\n")
    try:
        rec = json.loads(analysis_result)
        print("Department to consult:", rec.get("department", "N/A"))
        print("Suggested tests:")
        for t in rec.get("tests", []):
            print("-", t)
    except json.JSONDecodeError:
        print("Could not parse JSON. Model output:")
        print(analysis_result)


if __name__ == "__main__":
    main()
