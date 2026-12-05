import os, re, json
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

client = None
try:
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    print("Gemini OK")
except Exception as e:
    print(f"Gemini failed: {e}")

@app.errorhandler(404)
def e404(e):
    return jsonify({'reply': 'JARVIS is live!'}), 200

@app.errorhandler(500)
def e500(e):
    return jsonify({'reply': 'Small glitch, try again Boss!'}), 200

# MEMORY - SAVED IN FILE SO IT DOES NOT FORGET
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
    except:
        pass

def get_user(uid, fname=None, fbday=None):
    if uid not in USERS:
        USERS[uid] = {"name": None, "birthday": None, "is_programmer": False, "history": []}
    u = USERS[uid]
    if fname: u["name"] = fname
    if fbday: u["birthday"] = fbday
    if u["name"] and u["name"].lower() == "anthony":
        u["is_programmer"] = True
        u["birthday"] = "20th March"
    return u

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/health')
def health():
    return jsonify({'status': 'ok'}), 200

@app.route('/api/chat', methods=['POST'])
@app.route('/ai_chat', methods=['POST'])
@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_msg = data.get('message') or data.get('prompt') or data.get('text') or ""
        user_id = data.get('user_id') or "guest"
        user = get_user(user_id, data.get('user_name'), data.get('user_birthday'))

        if not user_msg:
            return jsonify({'reply': 'Yes Boss?'}), 200
        if client is None:
            return jsonify({'reply': 'Boss, GEMINI_API_KEY is missing in Render!'}), 200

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
            return jsonify({'reply': f'Nice to meet you, {name}! I will remember you now. I was built by my programmer Anthony. What do you want to do today, {name}?', 'user_name': name}), 200

        # SINGLE WORD NAME: "Anthony"
        if not user["name"] and len(low.split()) == 1 and low.isalpha() and low not in ["hi","hello","hey","ok","yes","no"]:
            name = low.capitalize()
            user["name"] = name
            if name.lower() == "anthony":
                user["is_programmer"] = True
                user["birthday"] = "20th March"
            save_users()
            if user["is_programmer"]:
                return jsonify({'reply': 'Hello Boss! My Programmer! My Creator! All systems remember you now, Anthony. Your birthday is 20th March. What are we building today, Boss?', 'user_name': 'Anthony', 'user_birthday': '20th March', 'is_programmer': True}), 200
            return jsonify({'reply': f'Nice to meet you, {name}! I will remember you now.', 'user_name': name}), 200

        # LEARN BIRTHDAY
        bm = re.search(r'birthday is\s+([0-9]{1,2}(st|nd|rd|th)?\s+[a-z]+|[a-z]+\s+[0-9]{1,2})', low)
        if bm:
            user["birthday"] = bm.group(1)
            save_users()
            return jsonify({'reply': f'Got it, {user["name"] or "Boss"}! I will never forget, your birthday is {bm.group(1)}. Saved forever.', 'user_name': user["name"], 'user_birthday': bm.group(1)}), 200

        if not user["name"]:
            return jsonify({'reply': "Hello! I'm JARVIS, built by my programmer Anthony. What's your name, so I can remember you?"}), 200

        # SMART LIKE META AI - FULL PERSONALITY + MEMORY
        if user["is_programmer"]:
            role = "You are talking to Anthony, your PROGRAMMER, CREATOR, and BOSS. He built you. He lives in Mityana, Uganda. His birthday is 20th March. Treat him with extra respect. Call him Boss / Creator / Programmer."
        else:
            role = f"You are talking to {user['name']}. Remember their name is {user['name']}."
            if user["birthday"]:
                role += f" Their birthday is {user['birthday']}."
            role += " Your programmer/creator is Anthony from Mityana, Uganda. If they ask who made you, say Anthony made you."

        JARVIS_SYSTEM = f"""
You are JARVIS, Tony Stark's AI assistant, now serving people worldwide.
{role}
You are smart like Meta AI. You answer clearly, short but smart, step-by-step.
You can code, explain tech, help with school, business, life, maths, English.
You remember the conversation.
Never say you are Gemini or Meta AI. You are JARVIS, built by Anthony.
"""

        user["history"].append(f"User: {user_msg}")
        user["history"] = user["history"][-20:]
        full_prompt = JARVIS_SYSTEM + "\n\nConversation:\n" + "\n".join(user["history"]) + "\n\nJARVIS:"

        reply = None
        for model in ['gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-3.8-flash']:
            try:
                r = client.models.generate_content(model=model, contents=full_prompt)
                reply = r.text if hasattr(r, 'text') else str(r)
                break
            except Exception as e:
                print(f"Model {model} failed: {e}")
                continue
        if not reply:
            return jsonify({'reply': 'Google is busy, wait 20 seconds and try again!'}), 200

        user["history"].append(f"JARVIS: {reply}")
        user["history"] = user["history"][-20:]
        save_users()
        return jsonify({'reply': reply, 'user_name': user["name"], 'user_birthday': user["birthday"], 'is_programmer': user["is_programmer"]}), 200
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({'reply': 'Sorry Boss, small glitch, try again!'}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
