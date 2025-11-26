# Medical Triage Chatbot - Web Application

A web-based medical triage chatbot that uses a local LLM (via Ollama) to provide health assessments and recommendations.

## Features

- 🏥 **Interactive Web Interface**: Modern, user-friendly design
- 💬 **Two-Phase Conversation**: Bot asks questions, then patient can ask questions
- 🔍 **AI-Powered Analysis**: Recommends medical departments and diagnostic tests
- 📱 **Responsive Design**: Works on desktop and mobile devices
- 🔒 **Offline Capable**: Works without internet (requires local LLM)

## Prerequisites

1. **Python 3.8+** installed on your system
2. **Ollama** running locally with the `phi3` model

### Installing Ollama and Model

1. Download and install Ollama from: https://ollama.ai/
2. Install the phi3 model:
   ```
   ollama pull phi3
   ```
3. Verify Ollama is running:
   ```
   ollama list
   ```

## Installation

1. **Install Python dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

## Running the Application

1. **Make sure Ollama is running** (it should start automatically after installation)

2. **Start the Flask web server:**
   ```powershell
   python app.py
   ```

3. **Open your web browser** and navigate to:
   ```
   http://localhost:5000
   ```

## How to Use

### Phase 1: Health Assessment
- The bot will ask you 5 questions about your symptoms
- Answer each question and click "Submit Answer"
- Press Enter to quickly submit your answer

### Phase 2: Your Questions
- Ask up to 5 questions about your health concerns
- The bot will provide medical information and advice
- Click "Finish & Get Recommendation" when done

### Phase 3: Medical Recommendation
- View the recommended medical department to visit
- See suggested diagnostic tests
- View conversation summary
- Start a new session if needed

## Project Structure

```
medical_bot/
├── app.py                 # Flask web application
├── medical_bot.py         # Original CLI version
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── templates/
│   └── index.html        # Main HTML template
└── static/
    ├── style.css         # CSS styling
    └── script.js         # JavaScript functionality
```

## Configuration

You can modify the following in `app.py`:

- `MODEL_NAME`: Change the LLM model (default: "phi3")
- `OLLAMA_URL`: Change Ollama server URL (default: "http://localhost:11434/api/generate")
- Port: Change the port in the `app.run()` call (default: 5000)

## Offline Usage

This application works completely offline:
- All AI processing happens locally via Ollama
- No internet connection required once set up
- All data stays on your local machine
- CSS and JavaScript are bundled (no CDN dependencies)

## Troubleshooting

### "Error connecting to LLM"
- Make sure Ollama is running: `ollama list`
- Verify the model is installed: `ollama pull phi3`
- Check if Ollama is accessible: `curl http://localhost:11434`

### Port already in use
- Change the port in `app.py`: `app.run(port=5001)`

### Page not loading
- Check if Flask is running without errors
- Try accessing: `http://127.0.0.1:5000`

## Important Disclaimer

⚠️ This is an AI-powered assistant for **informational purposes only**. It does NOT provide medical diagnosis. Always consult a qualified healthcare professional for medical advice, diagnosis, or treatment.

## License

This project is for educational and demonstration purposes.
