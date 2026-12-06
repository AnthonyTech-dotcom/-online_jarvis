import os, time, random, itertools
from flask import Flask, request, jsonify, render_template
import google.generativeai as genai

app = Flask(__name__)

# ===== FIX 1: MULTIPLE API KEYS = MORE QUOTA =====
# Add GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3 in Render > Environment
API_KEYS = []
for k in ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"]:
    v = os.environ.get(k)
    if v:
        API_KEYS.append(v)

if not API_KEYS:
    print("WARNING: No Gemini API Key found!")

# Rotate keys
key_cycle = itertools.cycle(API_KEYS) if API_KEYS else None

# ===== FIX 2: ONLY WORKING MODELS - DELETED 2.5-flash =====
MODELS = [
    "gemini-3.5-flash-lite",  # NEW - Google recommends this
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-3.8-flash",       # Last - only 20/day limit
]

# Simple memory for name
user_memory = {}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/health")
def health():
    return "OK", 200

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    user_msg = data.get("message", "").strip()
    if not user_msg:
        return jsonify({"reply": "Say something, Boss!"})

    # Remember name
    low = user_msg.lower()
    if "my name is" in low:
        name = user_msg.split("my name is")[-1].strip().title()
        user_memory["name"] = name
        return jsonify({"reply": f"Nice to meet you, {name}! I will remember you now. I was built by my programmer Anthony. What do you want to do today, {name}?"})

    name = user_memory.get("name", "Boss")
    prompt = f"You are JARVIS, built by programmer Anthony. User is {name}. Reply short, friendly, helpful. User says: {user_msg}"

    # ===== FIX 3: TRY EACH MODEL + EACH KEY, DON'T HANG =====
    last_error = ""
    for model_name in MODELS:
        for _ in range(len(API_KEYS) if API_KEYS else 1):
            api_key = next(key_cycle) if key_cycle else None
            try:
                if api_key:
                    genai.configure(api_key=api_key)
                model = genai.GenerativeModel(model_name)
                # Timeout protection - short prompt
                response = model.generate_content(prompt, request_options={"timeout": 25})
                reply = response.text.strip()
                if reply:
                    return jsonify({"reply": reply})
            except Exception as e:
                err = str(e)
                print(f"Model {model_name} failed: {err[:200]}")
                last_error = err
                # If 404, skip this model forever in this request
                if "404" in err:
                    break
                # If 429, try next key/model immediately
                if "429" in err or "503" in err:
                    time.sleep(2)
                    continue
                time.sleep(1)
                continue

    # If all fail, friendly message, not crash
    if "429" in last_error or "quota" in last_error.lower():
        return jsonify({"reply": "Google free quota is finished for now, Boss. It resets in about 1 hour. Try again later, or ask Anthony to add another API key."})
    return jsonify({"reply": "Google is busy, wait 20 seconds and try again!"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
