import os, re
from flask import Flask, render_template, request, jsonify

try:
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
except Exception as e:
    print(f"Gemini init failed: {e}")
    client = None

app = Flask(__name__)

# MEMORY FOR EVERY USER - SEPARATE FOR EACH PERSON
# USERS = { "user_id_123": {"name": "Anthony", "birthday": "20th March", "is_programmer": True, "history": []} }
USERS = {}

def get_user(user_id):
    if user_id not in USERS:
        USERS[user_id] = {"name": None, "birthday": None, "is_programmer": False, "history": []}
    return USERS[user_id]

def extract_name(text, user):
    # Detect: "my name is John" / "I am John" / "call me John"
    m = re.search(r'(?:my name is|i am|call me|i\'m)\s+([A-Za-z]+)', text, re.I)
    if m:
        name = m.group(1).capitalize()
        user["name"] = name
        # ANTHONY = THE PROGRAMMER
        if name.lower() == "anthony":
            user["is_programmer"] = True
            user["birthday"] = "20th March"
        return name
    return None

def extract_birthday(text, user):
    m = re.search(r'(?:birthday is|birthday on|born on)\s+([0-9]{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+|[A-Za-z]+\s+[0-9]{1,2})', text, re.I)
    if m:
        user["birthday"] = m.group(1)
        return m.group(1)
    return None

@app.route('/')
def index():
    try:
        return render_template('index.html')
    except Exception:
        return "<h1>JARVIS is Live!</h1>"

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

@app.route('/api/chat', methods=['POST'])
@app.route('/ai_chat', methods=['POST'])
@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_msg = data.get('message') or data.get('prompt') or data.get('text') or data.get('question') or ""
        user_id = data.get('user_id') or request.remote_addr or "guest"
        user = get_user(user_id)

        if not user_msg:
            return jsonify({'reply': 'Yes?'}), 200
        if client is None:
            return jsonify({'reply': 'Boss, GEMINI_API_KEY is missing!'}), 200

        # LEARN NAME / BIRTHDAY FROM CHAT
        new_name = extract_name(user_msg, user)
        new_bday = extract_birthday(user_msg, user)

        # IF WE DON'T KNOW NAME YET, ASK IT FIRST
        if not user["name"] and not new_name:
            return jsonify({'reply': "Hello! I'm JARVIS, built by my programmer Anthony. What's your name, so I can remember you?", 'need_name': True}), 200

        # BUILD PERSONALITY FOR THIS PERSON
        if user["is_programmer"]:
            role = "You are talking to Anthony, your PROGRAMMER, CREATOR, and BOSS. He built you. Treat him with extra respect, call him Boss / Creator / Programmer. He lives in Mityana, Uganda. His birthday is 20th March."
        elif user["name"]:
            role = f"You are talking to {user['name']}. They are a user of JARVIS. Be friendly, remember their name is {user['name']}."
            if user["birthday"]:
                role += f" Their birthday is {user['birthday']}."
            role += " Your programmer/creator is Anthony from Mityana, Uganda. If they ask who made you, say Anthony made you."
        else:
            role = "You are talking to a new user. Your programmer is Anthony."

        JARVIS_SYSTEM = f"""
You are JARVIS, Tony Stark's AI assistant, now serving people worldwide.
{role}
You remember the conversation. You answer clearly, short but smart, like Meta AI.
Never say you are Gemini or Meta AI. You are JARVIS, built by Anthony.
"""

        user["history"].append(f"User: {user_msg}")
        user["history"] = user["history"][-20:]

        full_prompt = JARVIS_SYSTEM + "\n\nConversation:\n" + "\n".join(user["history"]) + "\n\nJARVIS:"

        models_to_try = ['gemini-3.8-flash', 'gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-3-flash-preview']
        reply = None
        for model_name in models_to_try:
            try:
                response = client.models.generate_content(model=model_name, contents=full_prompt)
                reply = response.text if hasattr(response, 'text') else str(response)
                break
            except Exception as e:
                print(f"Model {model_name} failed: {e}")
                continue

        if not reply:
            return jsonify({'reply': 'Google is busy, wait 30s and try again!'}), 200

        user["history"].append(f"JARVIS: {reply}")
        user["history"] = user["history"][-20:]

        return jsonify({'reply': reply, 'response': reply, 'answer': reply, 'user_name': user["name"], 'is_programmer': user["is_programmer"]}), 200

    except Exception as e:
        print(f"JARVIS Error: {e}")
        return jsonify({'reply': f"Sorry, glitch: {str(e)[:200]}"}), 200

@app.route('/api/clear', methods=['POST'])
def clear():
    data = request.get_json(silent=True) or {}
    user_id = data.get('user_id') or request.remote_addr
    if user_id in USERS:
        USERS[user_id]["history"] = []
    return jsonify({'status': 'cleared'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
