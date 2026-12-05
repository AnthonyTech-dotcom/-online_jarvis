import os, re
from flask import Flask, render_template, request, jsonify

try:
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
except Exception as e:
    print(f"Gemini init failed: {e}")
    client = None

app = Flask(__name__)

# FORCE EVERY ERROR TO BE JSON, NOT HTML - FIXES SyntaxError FOREVER
@app.errorhandler(404)
def not_found(e):
    return jsonify({'reply': 'JARVIS: Route not found, but I am live!'}), 200

@app.errorhandler(500)
def server_error(e):
    return jsonify({'reply': 'JARVIS: Small glitch, try again Boss!'}), 200

USERS = {}

def get_user(user_id):
    if user_id not in USERS:
        USERS[user_id] = {"name": None, "birthday": None, "is_programmer": False, "history": []}
    return USERS[user_id]

def extract_name(text, user):
    low = text.lower().strip()
    # Case 1: "my name is Anthony" / "i am Anthony" / "call me Anthony"
    m = re.search(r'(my name is|i am|call me|im)\s+([A-Za-z]+)', low)
    if m:
        name = m.group(2).capitalize()
        user["name"] = name
        if name.lower() == "anthony":
            user["is_programmer"] = True
            user["birthday"] = "20th March"
        return name
    # Case 2: User just types "anthony" alone as answer to "whats your name"
    if len(low.split()) == 1 and len(low) >= 2 and low.isalpha():
        if low not in ["hi", "hello", "hey", "ok", "yes", "no"]:
            name = low.capitalize()
            user["name"] = name
            if name.lower() == "anthony":
                user["is_programmer"] = True
                user["birthday"] = "20th March"
            return name
    return None

def extract_birthday(text, user):
    m = re.search(r'(birthday is|birthday on|born on)\s+([0-9]{1,2}\s+[A-Za-z]+|[A-Za-z]+\s+[0-9]{1,2})', text.lower())
    if m:
        user["birthday"] = m.group(2)
        return m.group(2)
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

        new_name = extract_name(user_msg, user)
        new_bday = extract_birthday(user_msg, user)

        # If we just learned the name, answer directly without calling Gemini
        if new_name and user["is_programmer"]:
            reply = "Hello Boss! My Programmer! My Creator! All systems remember you now, Anthony. Your birthday is 20th March. What are we building today, Boss?"
            user["history"].append(f"User: {user_msg}")
            user["history"].append(f"JARVIS: {reply}")
            return jsonify({'reply': reply, 'user_name': 'Anthony', 'is_programmer': True}), 200

        if new_name:
            reply = f"Nice to meet you, {new_name}! I will remember you now. I was built by my programmer Anthony. What do you want to do today, {new_name}?"
            user["history"].append(f"User: {user_msg}")
            user["history"].append(f"JARVIS: {reply}")
            return jsonify({'reply': reply, 'user_name': new_name}), 200

        if not user["name"]:
            return jsonify({'reply': "Hello! I am JARVIS, built by my programmer Anthony. What is your name, so I can remember you?"}), 200

        if user["is_programmer"]:
            role = "You are talking to Anthony, your PROGRAMMER, CREATOR, and BOSS. He built you. Treat him with extra respect, call him Boss / Creator / Programmer. He lives in Mityana, Uganda. His birthday is 20th March."
        else:
            role = f"You are talking to {user['name']}. Be friendly, remember their name is {user['name']}."
            if user["birthday"]:
                role += f" Their birthday is {user['birthday']}."
            role += " Your programmer/creator is Anthony from Mityana, Uganda. If they ask who made you, say Anthony made you."

        JARVIS_SYSTEM = f"You are JARVIS. {role} Answer clearly, short but smart. Never say you are Gemini or Meta AI. You are JARVIS, built by Anthony."

        user["history"].append(f"User: {user_msg}")
        user["history"] = user["history"][-20:]

        full_prompt = JARVIS_SYSTEM + "\nConversation:\n" + "\n".join(user["history"]) + "\nJARVIS:"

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
        return jsonify({'reply': reply, 'user_name': user["name"], 'is_programmer': user["is_programmer"]}), 200

    except Exception as e:
        print(f"JARVIS Error: {e}")
        return jsonify({'reply': 'Sorry Boss, small glitch, try again!'}), 200

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
