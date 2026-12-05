import os, re, json
from flask import Flask, render_template, request, jsonify

try:
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
except Exception as e:
    client = None
    print(f"Gemini init failed: {e}")

app = Flask(__name__)

@app.errorhandler(404)
def not_found(e):
    return jsonify({'reply': 'JARVIS: I am live!'}), 200

@app.errorhandler(500)
def server_error(e):
    return jsonify({'reply': 'JARVIS: Small glitch, try again!'}), 200

# SAVE USERS TO FILE SO RENDER RESTART DOES NOT WIPE MEMORY
USERS_FILE = "users.json"
USERS = {}
try:
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r") as f:
            USERS = json.load(f)
except:
    USERS = {}

def save_users():
    try:
        with open(USERS_FILE, "w") as f:
            json.dump(USERS, f)
    except Exception as e:
        print(f"Save failed: {e}")

def get_user(user_id, frontend_name=None, frontend_bday=None):
    if user_id not in USERS:
        USERS[user_id] = {"name": None, "birthday": None, "is_programmer": False, "history": []}
    u = USERS[user_id]
    # Trust phone storage first - it never forgets
    if frontend_name and not u["name"]:
        u["name"] = frontend_name
    if frontend_name:
        u["name"] = frontend_name
    if frontend_bday:
        u["birthday"] = frontend_bday
    if u["name"] and u["name"].lower() == "anthony":
        u["is_programmer"] = True
        u["birthday"] = "20th March"
    return u

@app.route('/')
def index():
    try:
        return render_template('index.html')
    except:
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
        user_msg = data.get('message') or data.get('prompt') or data.get('text') or ""
        user_id = data.get('user_id') or request.remote_addr or "guest"
        frontend_name = data.get('user_name')
        frontend_bday = data.get('user_birthday')
        user = get_user(user_id, frontend_name, frontend_bday)

        if not user_msg:
            return jsonify({'reply': 'Yes?'}), 200
        if client is None:
            return jsonify({'reply': 'Boss, GEMINI_API_KEY is missing!'}), 200

        low = user_msg.lower().strip()

        # LEARN NAME
        m = re.search(r'(my name is|i am|call me|im)\s+([a-z]+)', low)
        if m:
            name = m.group(2).capitalize()
            user["name"] = name
            if name.lower() == "anthony":
                user["is_programmer"] = True
                user["birthday"] = "20th March"
            save_users()
            if user["is_programmer"]:
                return jsonify({'reply': 'Hello Boss! My Programmer! My Creator! All systems remember you now, Anthony. Your birthday is 20th March. What are we building today, Boss?', 'user_name': 'Anthony', 'user_birthday': '20th March', 'is_programmer': True}), 200
            else:
                return jsonify({'reply': f'Nice to meet you, {name}! I will remember you now. I was built by my programmer Anthony. What do you want to do today, {name}?', 'user_name': name}), 200

        # SINGLE WORD NAME LIKE "Anthony"
        if not user["name"] and len(low.split()) == 1 and low.isalpha() and low not in ["hi","hello","hey","ok","yes","no"]:
            name = low.capitalize()
            user["name"] = name
            if name.lower() == "anthony":
                user["is_programmer"] = True
                user["birthday"] = "20th March"
            save_users()
            if user["is_programmer"]:
                return jsonify({'reply': 'Hello Boss! My Programmer! My Creator! All systems remember you now, Anthony. Your birthday is 20th March. What are we building today, Boss?', 'user_name': 'Anthony', 'user_birthday': '20th March', 'is_programmer': True}), 200
            return jsonify({'reply': f'Nice to meet you, {name}! I will remember you now. I was built by my programmer Anthony.', 'user_name': name}), 200

        # LEARN BIRTHDAY - "remember my birthday is 20th march" / "my birthday is 20th march"
        bm = re.search(r'birthday is\s+([0-9]{1,2}(st|nd|rd|th)?\s+[a-z]+|[a-z]+\s+[0-9]{1,2})', low)
        if bm:
            bday = bm.group(1)
            user["birthday"] = bday
            save_users()
            name = user["name"] or "Boss"
            return jsonify({'reply': f'Got it, {name}! I will never forget, your birthday is {bday}. I have saved it forever.', 'user_name': user["name"], 'user_birthday': bday}), 200

        if not user["name"]:
            return jsonify({'reply': "Hello! I am JARVIS, built by my programmer Anthony. What is your name, so I can remember you?"}), 200

        if user["is_programmer"]:
            role = "You are talking to Anthony, your PROGRAMMER, CREATOR, and BOSS. He built you. Call him Boss / Creator. He lives in Mityana, Uganda. His birthday is 20th March."
        else:
            role = f"You are talking to {user['name']}. Remember their name is {user['name']}."
            if user["birthday"]:
                role += f" Their birthday is {user['birthday']}."
            role += " Your programmer is Anthony from Mityana, Uganda."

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
        save_users()
        return jsonify({'reply': reply, 'user_name': user["name"], 'user_birthday': user["birthday"], 'is_programmer': user["is_programmer"]}), 200
    except Exception as e:
        print(f"JARVIS Error: {e}")
        return jsonify({'reply': 'Sorry Boss, small glitch, try again!'}), 200

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
