import os, time, itertools
from flask import Flask, request, jsonify, render_template
from google import genai

app = Flask(__name__)

# --- KEYS: Accepts BOTH old AIza... and new AQ... keys ---
API_KEYS = []
for k in ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"]:
    v = os.environ.get(k)
    if v:
        API_KEYS.append(v.strip())

print(f"Loaded {len(API_KEYS)} Gemini keys")

key_cycle = itertools.cycle(API_KEYS) if API_KEYS else None

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-3.8-flash",
]

user_memory = {}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/health")
def health():
    return "OK", 200

@app.route("/api/chat", methods=["POST"])
@app.route("/ai_chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    # Support both "message" and "msg" from different frontends
    user_msg = data.get("message", "") or data.get("msg", "")
    user_msg = user_msg.strip()
    if not user_msg:
        return jsonify({"reply": "Say something, Boss!"})

    low = user_msg.lower()
    if "my name is" in low:
        name = user_msg.split("my name is")[-1].strip().title()
        user_memory["name"] = name
        return jsonify({"reply": f"Nice to meet you, {name}! I will remember you now. I was built by my programmer Anthony. What do you want to do today, {name}?"})

    name = user_memory.get("name", "Boss")

    # --- CODER MODE PROMPT ---
    prompt = f"""You are JARVIS, a real coding assistant built by programmer Anthony. User is {name}.
RULES:
1. If user asks for code, ALWAYS give FULL complete working code, never say 'On it' or 'I will have it ready' without giving code.
2. Never give fake placeholder codes like binary codes or 'blueprints ready'.
3. If user asks for HTML/CSS/JS, give all 3 files in separate code blocks, complete and runnable.
4. Be helpful like Meta AI, not just movie talk. Give the code FIRST, then explain briefly.
5. If user says 'show me the codes now', output the code immediately.
6. Keep friendly tone, call user Boss.

User says: {user_msg}"""

    last_error = ""
    for model_name in MODELS:
        for _ in range(len(API_KEYS) if API_KEYS else 1):
            api_key = next(key_cycle) if key_cycle else None
            try:
                client = genai.Client(api_key=api_key)
                response = client.models.generate_content(model=model_name, contents=prompt)
                reply = response.text.strip() if response.text else ""
                if reply:
                    return jsonify({"reply": reply})
            except Exception as e:
                err = str(e)
                print(f"Model {model_name} failed: {err[:300]}")
                last_error = err
                if "404" in err:
                    break
                if "429" in err or "503" in err:
                    time.sleep(2)
                    continue
                continue

    if "429" in last_error or "quota" in last_error.lower():
        return jsonify({"reply": "Google free quota is finished for now, Boss. It resets in about 1 hour. Ask Anthony to add another API key."})
    return jsonify({"reply": "Google is busy, wait 20 seconds and try again!"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
