// State management
let currentPhase = 1;
let questionIndex = 0;
let patientQuestionCount = 0;
let selectedLanguage = 'en';
const MAX_PATIENT_QUESTIONS = 5;

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});

async function initializeApp() {
    await resetConversation();
    loadNextBotQuestion();
    
    // Add scroll listeners to all chat containers
    const chatContainers = document.querySelectorAll('.chat-messages');
    chatContainers.forEach(container => {
        container.addEventListener('scroll', updateScrollButton);
    });
}

// Scroll to bottom function
function scrollToBottom() {
    const currentPhase = document.querySelector('.phase.active');
    const chatContainer = currentPhase?.querySelector('.chat-messages');
    
    if (chatContainer) {
        chatContainer.scrollTo({
            top: chatContainer.scrollHeight,
            behavior: 'smooth'
        });
    }
}

// Show/hide scroll button based on scroll position
function updateScrollButton() {
    const currentPhase = document.querySelector('.phase.active');
    const chatContainer = currentPhase?.querySelector('.chat-messages');
    const scrollBtn = document.getElementById('scroll-to-bottom-btn');
    
    if (!chatContainer || !scrollBtn) return;
    
    const isScrolledUp = chatContainer.scrollHeight - chatContainer.scrollTop - chatContainer.clientHeight > 100;
    
    if (isScrolledUp) {
        scrollBtn.style.display = 'flex';
    } else {
        scrollBtn.style.display = 'none';
    }
}

// Language change handler
async function changeLanguage() {
    const select = document.getElementById('language-select');
    selectedLanguage = select.value;
    
    // Set language on backend
    try {
        await fetch('/api/set_language', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ language: selectedLanguage })
        });
        
        // Reload current question if in phase 1
        if (currentPhase === 1 && questionIndex < 5) {
            // Clear last bot message and reload question
            const chatDiv = document.getElementById('chat-phase1');
            const messages = chatDiv.getElementsByClassName('message bot');
            if (messages.length > 0) {
                messages[messages.length - 1].remove();
            }
            loadNextBotQuestion();
        }
    } catch (error) {
        console.error('Error changing language:', error);
    }
}

// Phase 1: Bot asks questions
async function loadNextBotQuestion() {
    try {
        const response = await fetch('/api/get_bot_question');
        const data = await response.json();
        
        if (data.completed) {
            moveToPhase2();
            return;
        }
        
        // Show question with typing animation
        setTimeout(() => {
            addMessageToChat('phase1', 'bot', data.question);
            updateQuestionCounter(data.index + 1, data.total);
            
            // Ensure chat is scrolled to show the new question
            const chatDiv = document.getElementById('chat-phase1');
            setTimeout(() => {
                chatDiv.scrollTo({
                    top: chatDiv.scrollHeight,
                    behavior: 'smooth'
                });
            }, 100);
            
            // Show input section after question appears with animation
            setTimeout(() => {
                const inputSection = document.getElementById('input-section-phase1');
                inputSection.style.display = 'block';
                inputSection.style.animation = 'fadeIn 0.5s ease-in';
                
                // Ensure the entire view is scrolled to show input
                setTimeout(() => {
                    const phase1Container = document.getElementById('phase1');
                    const inputSectionRect = inputSection.getBoundingClientRect();
                    const containerRect = phase1Container.getBoundingClientRect();
                    
                    // If input section is not fully visible, scroll the page
                    if (inputSectionRect.bottom > window.innerHeight || inputSectionRect.top < containerRect.top) {
                        inputSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    }
                    
                    // Focus on input
                    document.getElementById('answer-input').focus();
                }, 100);
            }, 500);
        }, 300);
        
    } catch (error) {
        console.error('Error loading question:', error);
        showError('Failed to load question. Please check if the server is running.');
    }
}

async function submitAnswer() {
    const answerInput = document.getElementById('answer-input');
    const answer = answerInput.value.trim();
    
    if (!answer) {
        alert('Please provide an answer before submitting.');
        return;
    }
    
    // Display user's answer
    addMessageToChat('phase1', 'user', answer);
    answerInput.value = '';
    
    // Hide input section while processing
    const inputSection = document.getElementById('input-section-phase1');
    inputSection.style.display = 'none';
    
    // Send answer to server
    try {
        const response = await fetch('/api/submit_answer', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ answer: answer })
        });
        
        const data = await response.json();
        
        // Check if answer was rejected (not relevant)
        if (data.status === 'error') {
            // Show error message from bot
            setTimeout(() => {
                addMessageToChat('phase1', 'bot', data.message || 'Please provide a relevant answer.');
                
                // Show input section again to re-answer
                setTimeout(() => {
                    inputSection.style.display = 'block';
                    inputSection.style.animation = 'fadeIn 0.5s ease-in';
                    answerInput.focus();
                }, 500);
            }, 300);
            return;
        }
        
        if (data.phase_complete) {
            setTimeout(() => moveToPhase2(), 800);
        } else {
            // Scroll chat to bottom before loading next question
            const chatDiv = document.getElementById('chat-phase1');
            setTimeout(() => {
                chatDiv.scrollTo({
                    top: chatDiv.scrollHeight,
                    behavior: 'smooth'
                });
            }, 200);
            
            setTimeout(() => loadNextBotQuestion(), 600);
        }
        
    } catch (error) {
        console.error('Error submitting answer:', error);
        showError('Failed to submit answer. Please try again.');
        inputSection.style.display = 'block';
    }
}

function handleAnswerKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        submitAnswer();
    }
}

// Phase 2: Patient asks questions
function moveToPhase2() {
    document.getElementById('phase1').classList.remove('active');
    document.getElementById('phase2').classList.add('active');
    currentPhase = 2;
    
    // Generate and display symptom summary
    generateSymptomSummary();
    
    addMessageToChat('phase2', 'bot', 'Great! Now you can ask me any questions about your symptoms or health concerns. You can ask up to 5 questions.');
    updatePatientQuestionCounter();
}

async function generateSymptomSummary() {
    const summaryCard = document.getElementById('symptom-summary-card');
    
    // Show loading state
    summaryCard.style.display = 'block';
    summaryCard.innerHTML = `
        <div style="text-align: center; padding: 20px;">
            <div class="spinner"></div>
            <p style="margin-top: 15px; color: var(--text-light);">Analyzing your symptoms...</p>
        </div>
    `;
    
    try {
        const response = await fetch('/api/symptom_summary');
        const data = await response.json();
        
        if (data.status === 'success') {
            displaySymptomSummary(data);
        }
    } catch (error) {
        console.error('Error generating summary:', error);
        summaryCard.style.display = 'none';
    }
}

function displaySymptomSummary(data) {
    const summaryCard = document.getElementById('symptom-summary-card');
    const riskLevel = (data.risk_level || 'MEDIUM').toLowerCase();
    
    const riskIcons = {
        'low': '✓',
        'medium': '⚡',
        'high': '⚠️'
    };
    
    summaryCard.innerHTML = `
        <div class="summary-header">
            <span style="font-size: 2rem;">📋</span>
            <h3>Symptom Summary</h3>
        </div>
        
        <div class="summary-text">
            ${escapeHtml(data.summary)}
        </div>
        
        <div style="margin-bottom: 15px;">
            <strong style="color: #0369a1; display: block; margin-bottom: 8px;">Identified Symptoms:</strong>
            <div class="tags-container">
                ${data.tags.map(tag => `<span class="symptom-tag">${escapeHtml(tag)}</span>`).join('')}
            </div>
        </div>
        
        <div>
            <strong style="color: #0369a1; display: block; margin-bottom: 8px;">Preliminary Risk Assessment:</strong>
            <div class="risk-indicator ${riskLevel}">
                <span>${riskIcons[riskLevel] || '⚡'}</span>
                <span>${data.risk_level || 'MEDIUM'} RISK</span>
            </div>
            <div class="risk-explanation">
                ${escapeHtml(data.risk_reason || 'Further evaluation recommended.')}
            </div>
        </div>
    `;
}

async function askQuestion() {
    const questionInput = document.getElementById('question-input');
    const question = questionInput.value.trim();
    
    if (!question) {
        alert('Please type a question before submitting.');
        return;
    }
    
    if (patientQuestionCount >= MAX_PATIENT_QUESTIONS) {
        alert('You have reached the maximum number of questions.');
        return;
    }
    
    // Display user's question
    addMessageToChat('phase2', 'user', question);
    questionInput.value = '';
    
    // Show typing indicator
    const typingId = addTypingIndicator('phase2');
    
    // Disable input while waiting for response
    const askBtn = document.getElementById('ask-btn');
    askBtn.disabled = true;
    askBtn.innerHTML = '<span class="spinner-small"></span> Thinking...';
    
    try {
        const response = await fetch('/api/ask_bot', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ question: question })
        });
        
        const data = await response.json();
        
        // Remove typing indicator
        removeTypingIndicator(typingId);
        
        // Display bot's reply
        addMessageToChat('phase2', 'bot', data.reply);
        
        patientQuestionCount = data.count;
        updatePatientQuestionCounter();
        
        // Re-enable input
        askBtn.disabled = false;
        askBtn.innerHTML = 'Ask Question';
        
    } catch (error) {
        console.error('Error asking question:', error);
        removeTypingIndicator(typingId);
        showError('Failed to get response. Please try again.');
        askBtn.disabled = false;
        askBtn.innerHTML = 'Ask Question';
    }
}

function handleQuestionKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        askQuestion();
    }
}

function updatePatientQuestionCounter() {
    const counter = document.getElementById('patient-question-counter');
    counter.textContent = `Questions asked: ${patientQuestionCount} of ${MAX_PATIENT_QUESTIONS}`;
    
    const askBtn = document.getElementById('ask-btn');
    if (patientQuestionCount >= MAX_PATIENT_QUESTIONS) {
        askBtn.disabled = true;
        document.getElementById('question-input').disabled = true;
    }
}

function finishQuestions() {
    if (patientQuestionCount === 0) {
        if (!confirm('You haven\'t asked any questions yet. Are you sure you want to continue?')) {
            return;
        }
    }
    
    moveToPhase3();
}

// Phase 3: Analysis and recommendations
async function moveToPhase3() {
    document.getElementById('phase2').classList.remove('active');
    document.getElementById('phase3').classList.add('active');
    currentPhase = 3;
    
    // Store analysis data globally for PDF generation
    window.analysisData = null;
    
    // Get analysis from server
    try {
        const response = await fetch('/api/get_analysis');
        const data = await response.json();
        
        // Store for PDF generation
        window.analysisData = data;
        
        if (data.status === 'success') {
            displayAnalysis(data);
        } else {
            displayRawAnalysis(data.raw);
        }
        
    } catch (error) {
        console.error('Error getting analysis:', error);
        showError('Failed to generate analysis. Please try again.');
    }
}

function displayAnalysis(data) {
    const analysisDiv = document.getElementById('analysis-result');
    
    // Determine urgency class
    const urgencyLevel = (data.urgency || 'MEDIUM').toLowerCase();
    
    // Urgency icons
    const urgencyIcons = {
        'emergency': '🚨',
        'high': '⚠️',
        'medium': '⚡',
        'low': '✓'
    };
    
    // Care location icons
    const careIcons = {
        'Emergency Room': '🚑',
        'Urgent Care': '🏥',
        'Schedule Doctor Appointment': '📅',
        'Home Care': '🏠'
    };
    
    const careIcon = careIcons[data.care_location] || '🏥';
    
    // Emergency warning signs
    const emergencyWarnings = urgencyLevel === 'emergency' || urgencyLevel === 'high' ? `
        <div class="warning-box">
            <strong>⚠️ Seek Immediate Medical Attention If You Experience:</strong>
            <ul>
                <li>Difficulty breathing or shortness of breath</li>
                <li>Chest pain or pressure</li>
                <li>Severe bleeding</li>
                <li>Loss of consciousness or confusion</li>
                <li>Severe, sudden headache</li>
            </ul>
        </div>
    ` : '';
    
    analysisDiv.innerHTML = `
        <div class="result-card">
            <!-- Triage Assessment -->
            <div class="urgency-section ${urgencyLevel}">
                <div class="urgency-badge ${urgencyLevel}">
                    ${urgencyIcons[urgencyLevel] || '⚡'} ${data.urgency || 'MEDIUM'} PRIORITY
                </div>
                
                <div class="care-recommendation">
                    <div class="care-icon">${careIcon}</div>
                    <div class="care-text">
                        <strong>Recommended Action: ${data.care_location || 'Consult Doctor'}</strong>
                        <p style="margin: 0; color: var(--text-light);">${data.triage_reason || 'Based on your symptoms, this is the recommended course of action.'}</p>
                    </div>
                </div>
                
                ${emergencyWarnings}
            </div>
            
            <!-- Department Recommendation with Reasoning -->
            <div class="result-section">
                <h3>🏥 Recommended Department</h3>
                <div class="department-badge">${data.department}</div>
                ${data.department_reasoning ? `
                    <div class="reasoning-box">
                        <strong>💡 Why this department?</strong>
                        <p>${escapeHtml(data.department_reasoning)}</p>
                    </div>
                ` : ''}
            </div>
            
            <!-- Tests with Reasoning -->
            ${data.tests && data.tests.length > 0 ? `
                <div class="result-section">
                    <h3>🔬 Suggested Diagnostic Tests</h3>
                    <ul class="tests-list">
                        ${data.tests.map(test => `<li>✓ ${test}</li>`).join('')}
                    </ul>
                    ${data.tests_reasoning ? `
                        <div class="reasoning-box">
                            <strong>💡 Why these tests?</strong>
                            <p>${escapeHtml(data.tests_reasoning)}</p>
                        </div>
                    ` : ''}
                </div>
            ` : ''}
            
            <!-- Disclaimer -->
            <div class="result-section" style="margin-top: 30px; padding: 20px; background: #f1f5f9; border-radius: 8px; border-left: 4px solid #64748b;">
                <p style="margin: 0; color: #475569; font-size: 0.95rem;">
                    <strong>📋 Important:</strong> This AI-powered triage assessment is for informational purposes only. 
                    It does not replace professional medical judgment. Always consult with a qualified healthcare professional 
                    for proper diagnosis and treatment, especially in emergencies.
                </p>
            </div>
        </div>
    `;
}

function displayRawAnalysis(rawText) {
    const analysisDiv = document.getElementById('analysis-result');
    
    analysisDiv.innerHTML = `
        <div class="result-card">
            <h3>Analysis Result</h3>
            <p style="color: var(--text-light); margin-bottom: 15px;">The analysis result could not be parsed. Here is the raw response:</p>
            <div style="background: var(--bg-color); padding: 20px; border-radius: 8px; white-space: pre-wrap;">
                ${escapeHtml(rawText)}
            </div>
        </div>
    `;
}

// View conversation summary
async function showSummary() {
    try {
        const response = await fetch('/api/conversation_summary');
        const data = await response.json();
        
        let summaryHTML = '';
        
        // Bot questions and patient answers
        if (data.bot_questions && data.patient_answers) {
            summaryHTML += `
                <div class="summary-section">
                    <h3>Phase 1: Health Assessment</h3>
            `;
            
            for (let i = 0; i < data.bot_questions.length; i++) {
                summaryHTML += `
                    <div class="qa-pair">
                        <strong>Q${i + 1}: ${escapeHtml(data.bot_questions[i])}</strong>
                        <div>${escapeHtml(data.patient_answers[i] || 'No answer provided')}</div>
                    </div>
                `;
            }
            
            summaryHTML += `</div>`;
        }
        
        // Patient questions and bot replies
        if (data.patient_questions && data.patient_questions.length > 0) {
            summaryHTML += `
                <div class="summary-section">
                    <h3>Phase 2: Your Questions</h3>
            `;
            
            for (let i = 0; i < data.patient_questions.length; i++) {
                summaryHTML += `
                    <div class="qa-pair">
                        <strong>Your Question: ${escapeHtml(data.patient_questions[i])}</strong>
                        <div><strong>Bot Answer:</strong> ${escapeHtml(data.bot_replies[i])}</div>
                    </div>
                `;
            }
            
            summaryHTML += `</div>`;
        }
        
        document.getElementById('summary-content').innerHTML = summaryHTML;
        document.getElementById('summary-modal').style.display = 'block';
        
    } catch (error) {
        console.error('Error loading summary:', error);
        showError('Failed to load conversation summary.');
    }
}

function closeSummary() {
    document.getElementById('summary-modal').style.display = 'none';
}

// Close modal when clicking outside
window.onclick = function(event) {
    const modal = document.getElementById('summary-modal');
    if (event.target == modal) {
        modal.style.display = 'none';
    }
}

// Start over
async function startOver() {
    if (!confirm('Are you sure you want to start a new session? All current data will be lost.')) {
        return;
    }
    
    await resetConversation();
    
    // Reset UI
    document.getElementById('phase3').classList.remove('active');
    document.getElementById('phase1').classList.add('active');
    
    document.getElementById('chat-phase1').innerHTML = '';
    document.getElementById('chat-phase2').innerHTML = '';
    document.getElementById('answer-input').value = '';
    document.getElementById('question-input').value = '';
    document.getElementById('question-input').disabled = false;
    document.getElementById('ask-btn').disabled = false;
    document.getElementById('symptom-summary-card').style.display = 'none';
    
    currentPhase = 1;
    questionIndex = 0;
    patientQuestionCount = 0;
    
    // Reset language selector
    selectedLanguage = document.getElementById('language-select').value;
    
    loadNextBotQuestion();
}

async function resetConversation() {
    try {
        await fetch('/api/reset', { method: 'POST' });
    } catch (error) {
        console.error('Error resetting conversation:', error);
    }
}

// Helper functions
function addMessageToChat(phase, sender, message) {
    const chatDiv = document.getElementById(`chat-${phase}`);
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    
    const avatar = sender === 'bot' ? '🤖' : '👤';
    
    messageDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">${escapeHtml(message)}</div>
    `;
    
    chatDiv.appendChild(messageDiv);
    
    // Auto-scroll to bottom smoothly
    setTimeout(() => {
        chatDiv.scrollTo({
            top: chatDiv.scrollHeight,
            behavior: 'smooth'
        });
    }, 100);
}

function updateQuestionCounter(current, total) {
    const counter = document.getElementById('question-counter');
    counter.textContent = `Question ${current} of ${total}`;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showError(message) {
    alert('Error: ' + message);
}

// Add typing indicator
function addTypingIndicator(phase) {
    const chatDiv = document.getElementById(`chat-${phase}`);
    const typingDiv = document.createElement('div');
    const typingId = 'typing-' + Date.now();
    typingDiv.id = typingId;
    typingDiv.className = 'message bot';
    
    typingDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content typing-indicator">
            <span></span>
            <span></span>
            <span></span>
        </div>
    `;
    
    chatDiv.appendChild(typingDiv);
    chatDiv.scrollTop = chatDiv.scrollHeight;
    return typingId;
}

function removeTypingIndicator(typingId) {
    const typingDiv = document.getElementById(typingId);
    if (typingDiv) {
        typingDiv.remove();
    }
}

// Generate PDF Report
async function downloadPDFReport() {
    if (!window.analysisData) {
        showError('No analysis data available. Please complete the assessment first.');
        return;
    }
    
    // Show loading
    const btn = event.target;
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-small"></span> Generating PDF...';
    
    try {
        // Get symptom summary data
        let summaryData = {};
        try {
            const summaryResponse = await fetch('/api/symptom_summary');
            summaryData = await summaryResponse.json();
        } catch (e) {
            console.log('Summary not available');
        }
        
        // Combine all data
        const pdfData = {
            ...window.analysisData,
            symptom_summary: summaryData.summary || '',
            symptom_tags: summaryData.tags || [],
            risk_level: summaryData.risk_level || window.analysisData.urgency,
            risk_reason: summaryData.risk_reason || ''
        };
        
        const response = await fetch('/api/generate_pdf', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(pdfData)
        });
        
        if (response.ok) {
            // Download the PDF
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `medical_report_${new Date().getTime()}.pdf`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
            
            // Show success message
            alert('✅ PDF report downloaded successfully!');
        } else {
            showError('Failed to generate PDF report.');
        }
        
    } catch (error) {
        console.error('Error generating PDF:', error);
        showError('Failed to generate PDF report. Please try again.');
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}
