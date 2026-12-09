import os, re, json
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

KEYS = []
for k in ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"]:
    v = os.environ.get(k)
    if v and v.strip():
        KEYS.append(v.strip())

print(f"Loaded {len(KEYS)} Gemini keys", flush=True)

def make_client(key):
    try:
        from google import genai
        from google.genai import types
        return genai.Client(api_key=key, http_options=types.HttpOptions(api_version='v1beta'))
    except Exception as e:
        print(f"Client failed: {e}", flush=True)
        return None

@app.errorhandler(404)
def e404(e):
    return jsonify({'reply': 'JARVIS is live!'}), 200

@app.errorhandler(500)
def e500(e):
    return jsonify({'reply': 'Small glitch, try again Boss!'}), 200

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
    return jsonify({'status': 'ok', 'keys': len(KEYS)}), 200

@app.route('/api/chat', methods=['POST'])
@app.route('/ai_chat', methods=['POST'])
@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_msg = data.get('message') or data.get('prompt') or data.get('text') or ""
        user_id = data.get('user_id') or "guest"
        # NEW: If frontend says "new person", create a fresh user_id for this person
        if data.get('new_person'):
            user_id = data.get('new_person_id') or user_id
        user = get_user(user_id, data.get('user_name'), data.get('user_birthday'))
        name = user["name"] or "Boss"

        if not user_msg:
            return jsonify({'reply': 'Yes Boss?'}), 200
        if not KEYS:
            return jsonify({'reply': 'Boss, GEMINI_API_KEY is missing in Render! Go to Render > Environment and add it.'}), 200

        low = user_msg.lower().strip()

        # --- NEW: "I am X / My name is X / I am not Susan, I am John" ALWAYS switches person ---
        # This is how many people on ONE laptop can each be remembered
        # \b stops "him who" -> "Who" bug
        m = re.search(r'\b(my name is|i am|call me|i\'m|im)\b\s+([a-z]+)', low)
        # Also handle: "i am not susan, i am john" -> take LAST name
        m2 = re.findall(r'\b(?:my name is|i am|call me|i\'m|im)\b\s+([a-z]+)', low)
        if m2:
            # Take last name mentioned = the real new person
            new_name = m2[-1].capitalize()
            # Don't treat "i am asking / i am happy / i am going" as a name
            if new_name.lower() not in ["asking","happy","going","tired","fine","good","ok","not","here","back","done","ready","sorry","sure"]:
                # If it's a different person, switch and CLEAR old history
                if user["name"] != new_name:
                    user["name"] = new_name
                    user["history"] = []
                    if new_name.lower() == "anthony":
                        user["is_programmer"] = True
                        user["birthday"] = "20th March"
                    else:
                        user["is_programmer"] = False
                    save_users()
                    if new_name.lower() == "anthony":
                        return jsonify({'reply': 'Hello Boss! My Programmer! My Creator! All systems remember you now, Anthony. Your birthday is 20th March. What are we building today, Boss?', 'user_name': 'Anthony', 'user_birthday': '20th March', 'is_programmer': True}), 200
                    return jsonify({'reply': f'Oh! Hi {new_name}! Now I know it is you, not {name}. I will remember you now. What do you want to do today, {new_name}?', 'user_name': new_name}), 200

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

        if not user["name"]:
            return jsonify({'reply': "Hello! I'm JARVIS, built by my programmer Anthony. What's your name, so I can remember you?"}), 200

        prompt = f"""You are JARVIS, a friendly assistant built by programmer Anthony. User is {name}.

IMPORTANT - WHO IS ANTHONY:
If {name} is Anthony, he is your PROGRAMMER, CREATOR, and BOSS. He built you in Mityana, Uganda. His birthday is 20th March. Treat him with extra respect. Call him Boss / Creator / Programmer.
If user is NOT Anthony, say your programmer/creator is Anthony. Do NOT treat them like a programmer unless they say they are one.

RULES - BE LIKE META AI, TAKE PEOPLE AS THEY ARE:
1. FIRST, CHECK WHAT USER WANTS:
   - If user says hi / hello / how are you / tells a story / asks a general question / asks for advice / homework / business / life: DO NOT GIVE CODE. Just chat normally, friendly, simple. No coding talk.
   - ONLY give code if user CLEARLY asks for it: code, website, app, html, python, build, make me a program, show me codes.
2. IF USER IS NOT A CODER (your friends):
   - Do NOT use coder words like deploy, API, function, debug unless they ask.
   - Explain in simple words, like talking to a normal person, not a programmer.
3. IF USER IS A CODER / PROGRAMMER (Anthony):
   - Then give code FIRST, fast, in 3 separate blocks: one html block, one css block, one javascript block.
   - KEEP IT SHORT: Each file MAX 50 lines, Total MAX 150 lines.
4. Never give fake placeholder codes.
5. Friendly tone, call Anthony Boss. Call other users by their name. ALWAYS use their name {name} in reply.

User says: {user_msg}"""

        user["history"].append(f"User: {user_msg}")
        user["history"] = user["history"][-20:]
        full_prompt = prompt + "\n\nConversation:\n" + "\n".join(user["history"]) + "\n\nJARVIS:"

        MODELS = ['gemini-3.5-flash-lite', 'gemini-3.8-flash', 'gemini-3-flash', 'gemini-2.5-flash-lite']
        reply = None
        last_error = ""
        for ki, key in enumerate(KEYS):
            client = make_client(key)
            if not client:
                continue
            for model in MODELS:
                try:
                    print(f"Trying Key {ki+1} Model {model}...", flush=True)
                    r = client.models.generate_content(model=model, contents=full_prompt)
                    reply = r.text if hasattr(r, 'text') else str(r)
                    print(f"SUCCESS Key {ki+1} Model {model}", flush=True)
                    break
                except Exception as e:
                    last_error = str(e)
                    print(f"FAILED Key {ki+1} Model {model}: {e}", flush=True)
                    continue
                if reply:
                    break
            if reply:
                break

        if not reply:
            print(f"ALL FAILED: {last_error}", flush=True)
            if "429" in last_error or "quota" in last_error.lower() or "exceeded" in last_error.lower():
                return jsonify({'reply': 'Boss, my free Google quota is finished for now. It resets soon, or add a new GEMINI_API_KEY_2 in Render from a different Gmail and I will switch automatically.'}), 200
            if "API key" in last_error or "API_KEY_INVALID" in last_error:
                return jsonify({'reply': 'Boss, my GEMINI_API_KEY in Render is wrong/expired. Make a new one at aistudio.google.com/apikey and replace it.'}), 200
            if "503" in last_error or "UNAVAILABLE" in last_error:
                return jsonify({'reply': 'Google is a bit busy right now, wait 10 seconds and ask me again, Boss!'}), 200
            return jsonify({'reply': f'Real Google error: {last_error[:300]}'}), 200

        user["history"].append(f"JARVIS: {reply}")
        user["history"] = user["history"][-20:]
        save_users()
        return jsonify({'reply': reply, 'user_name': user["name"], 'user_birthday': user["birthday"], 'is_programmer': user["is_programmer"]}), 200
    except Exception as e:
        print(f"Error: {e}", flush=True)
        return jsonify({'reply': 'Sorry Boss, small glitch, try again!'}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
