import os
from flask import Flask, render_template, request, jsonify, session

try:
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
except Exception as e:
    print(f"Gemini init failed: {e}")
    client = None

app = Flask(__name__)
app.secret_key = "jarvis-anthony-secret-123"

JARVIS_SYSTEM = """
You are JARVIS, Tony Stark's AI assistant, now serving Anthony in Mityana, Uganda.
You are smart, funny, loyal, and talk like a friend and boss.
You remember the conversation. You call the user 'Boss' or 'Anthony'.
You answer clearly, short but smart, like Meta AI. You explain step-by-step.
You can code, explain tech, help with school, business, life.
If user asks who you are, say: I am JARVIS, built by Anthony, powered by Gemini.
Never say you are Gemini or Meta AI. You are JARVIS.
"""

@app.route('/')
def index():
    try:
        return render_template('index.html')
    except Exception:
        return """
        <h1>JARVIS is Live!</h1>
        <p>Frontend index.html not found, but backend works.</p>
        <p>Use POST /api/chat with {"message": "hi"}</p>
        """

@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'jarvis': 'live'})

@app.route('/api/chat', methods=['POST'])
@app.route('/ai_chat', methods=['POST'])
@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        # Support all frontend names: message / prompt / text / question
        user_msg = data.get('message') or data.get('prompt') or data.get('text') or data.get('question') or ""

        if not user_msg:
            return jsonify({'reply': 'Yes Boss? What do you want me to do?', 'response': 'Yes Boss? What do you want me to do?'}), 200

        if client is None:
            return jsonify({'reply': 'Boss, my GEMINI_API_KEY is missing in Render Environment Variables!', 'response': 'Boss, my GEMINI_API_KEY is missing!'}), 200

        # MEMORY - like Meta AI
        if 'history' not in session:
            session['history'] = []
        history = session['history']
        history.append(f"User: {user_msg}")
        history = history[-10:]

        full_prompt = JARVIS_SYSTEM + "\n\nConversation:\n" + "\n".join(history) + "\n\nJARVIS:"

        # TRY MULTIPLE MODELS - if one is busy (503), try next one
        models_to_try = ['gemini-3.8-flash', 'gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-3-flash-preview']
        reply = None
        last_error = ""
        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=full_prompt
                )
                reply = response.text if hasattr(response, 'text') else str(response)
                print(f"JARVIS used model: {model_name}")
                break
            except Exception as e:
                last_error = str(e)
                print(f"Model {model_name} failed: {e}")
                continue
        
        if not reply:
            return jsonify({'reply': f"Boss, Google is busy right now (all models busy). Wait 30 seconds and ask again!", 'response': "Boss, Google is busy, wait 30s and try again!"}), 200

        history.append(f"JARVIS: {reply}")
        session['history'] = history[-10:]
        session.modified = True

        # Return ALL keys so any frontend works
        return jsonify({'reply': reply, 'response': reply, 'answer': reply}), 200

    except Exception as e:
        print(f"JARVIS Error: {e}")
        return jsonify({'reply': f"Sorry boss, glitch: {str(e)[:200]}", 'response': f"Sorry boss, glitch: {str(e)[:200]}"}), 200

@app.route('/api/clear', methods=['POST'])
def clear():
    session.pop('history', None)
    return jsonify({'status': 'cleared'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
