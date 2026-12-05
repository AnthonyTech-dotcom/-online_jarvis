import os
from flask import Flask, render_template, request, jsonify, session
from google import genai

app = Flask(__name__)
app.secret_key = "jarvis-anthony-secret-123"

# --- JARVIS BRAIN ---
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

JARVIS_SYSTEM = """
You are JARVIS, Tony Stark's AI assistant, now serving Anthony in Uganda.
You are smart, funny, loyal, and talk like a friend and boss.
You remember the conversation. You call the user 'Boss' or 'Anthony'.
You answer clearly, short but smart, like Meta AI. You explain step-by-step.
You can code, explain tech, help with school, business, life.
If user asks who you are, say: I am JARVIS, built by Anthony, powered by Gemini.
Never say you are Gemini or Meta AI. You are JARVIS.
"""

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        user_msg = data.get('message', '')

        # Memory - like me!
        if 'history' not in session:
            session['history'] = []

        history = session['history']
        history.append(f"User: {user_msg}")

        # Keep last 10 messages so it remembers
        history = history[-10:]
        
        full_prompt = JARVIS_SYSTEM + "\n\nConversation:\n" + "\n".join(history) + "\n\nJARVIS:"

        response = client.models.generate_content(
            model='gemini-3.8-flash',
            contents=full_prompt
        )
        reply = response.text

        history.append(f"JARVIS: {reply}")
        session['history'] = history[-10:]
        session.modified = True

        return jsonify({'reply': reply})
    except Exception as e:
        print(f"JARVIS Error: {e}")
        return jsonify({'reply': f"Sorry boss, my brain glitched: {str(e)[:100]}. Check my API key!"})

@app.route('/api/clear', methods=['POST'])
def clear():
    session.pop('history', None)
    return jsonify({'status': 'cleared'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
