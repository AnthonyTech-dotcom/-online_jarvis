from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from flask_cors import CORS
import datetime, os, random, urllib.request, json

app = Flask(__name__)
CORS(app)
# FIXED: threading instead of eventlet - eventlet crashes on Python 3.12
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

def ask_gemini(prompt, user_name, history_text):
    if not GEMINI_API_KEY:
        print("ERROR: NO GEMINI_API_KEY in Env!")
        return "Boss, Gemini key is missing. Add GEMINI_API_KEY in Render Environment Variables."
    system = f"""You are JARVIS Ultimate, like Meta AI - super smart, logical, helpful assistant for Boss in Mukono Uganda.
Think step-by-step before answering.
If question is complex, break it into steps, explain your reasoning, then give final answer.
If maths/logic, show working.
If user is wrong, correct them politely with reason.
Be funny but deep. User's name is {user_name if user_name else 'Boss'}. Always call them by name.
Conversation so far:
{history_text}
User: {prompt}"""
    # REAL models that exist - in order
    for model in ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = json.dumps({"contents":[{"parts":[{"text": system}]}]}).encode()
            req = urllib.request.Request(url, data=payload, headers={'Content-Type':'application/json', 'x-goog-api-key': GEMINI_API_KEY})
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.loads(r.read())
                print(f"SUCCESS with {model}")
                if 'candidates' not in res or not res['candidates']:
                    print("BLOCKED/EMPTY:", res)
                    continue
                text = res['candidates'][0]['content']['parts'][0]['text']
                if not text or text.strip() == "":
                    continue
                return text
        except Exception as e:
            print(f"Try {model} failed:", e)
            try:
                print("Error body:", e.read().decode())
            except: pass
            continue
    return "Gemini is failing boss - check Render Logs. Key may be wrong or quota finished."

def get_weather(city="Mukono"):
    try:
        url = f"https://wttr.in/{city}?format=j1"
        req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=6) as r:
            d = json.loads(r.read())
            cur = d['current_condition'][0]
            return f"Weather in {city}: {cur['weatherDesc'][0]['value']}, {cur['temp_C']}°C, feels like {cur['FeelsLikeC']}°C, humidity {cur['humidity']}%."
    except:
        return "Couldn't fetch weather boss, check internet."

def get_emotion(msg):
    m = msg.lower()
    if any(w in m for w in ['sad','tired','depressed','lonely','stressed','cry','bad day']): return "sad"
    if any(w in m for w in ['happy','great','awesome','excited','good','love','amazing','fun']): return "happy"
    if any(w in m for w in ['angry','mad','annoyed','hate','frustrated']): return "angry"
    if 'bored' in m: return "bored"
    return "neutral"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json() or {}
        msg = data.get('message','')
        user_name = data.get('name','')
        history = data.get('history', [])
        history_text = "\n".join([f"{h.get('role','user')}: {h.get('text','')}" for h in history[-10:]])
        low = msg.lower()
        emotion = get_emotion(msg)
        now = datetime.datetime.now()
        name_call = f" {user_name}" if user_name else " boss"

        if 'time' in low:
            reply = f"It's {now.strftime('%I:%M %p')}{name_call}."
        elif 'date' in low or 'today' in low:
            reply = f"Today is {now.strftime('%A, %B %d, %Y')}{name_call}."
        elif 'weather' in low:
            city = "Mukono"
            if 'in ' in low: city = low.split('in ')[-1].strip().title()
            reply = get_weather(city)
        elif 'open youtube' in low:
            reply = "OPEN_URL:https://youtube.com"
        elif 'open google' in low:
            reply = "OPEN_URL:https://google.com"
        elif 'open whatsapp' in low:
            reply = "OPEN_URL:https://web.whatsapp.com"
        elif 'open spotify' in low or 'play music' in low:
            reply = "OPEN_URL:https://open.spotify.com"
        elif 'open calculator' in low:
            reply = f"Calculator only works on your PC{name_call}, not on hosted version."
        elif 'open notepad' in low:
            reply = f"Notepad only works on your PC{name_call}, not on hosted version."
        elif 'joke' in low:
            reply = random.choice(["Why did the computer go to doctor? It had a virus boss!","What do you call fake noodle? An impasta!","Why don't skeletons fight? They don't have the guts!"])
        elif 'my name is' in low:
            new_name = msg.lower().split('my name is')[-1].strip().title().split(' ')[0]
            reply = f"Nice to meet you {new_name}! I will remember you now. What shall we do?"
        elif emotion=="sad" and len(low) < 30:
            reply=f"I hear you{name_call}. It's okay to feel down. I'm here with you. Want music or a joke to lift you up?"
        elif emotion=="happy" and len(low) < 30:
            reply=f"I love that energy{name_call}! You're shining! What shall we conquer next?"
        elif emotion=="angry" and len(low) < 30:
            reply=f"Take a deep breath{name_call}. I got you. Let's cool down, want calm music?"
        elif 'hello' in low or low.strip()=='hi':
            reply=f"Hello{name_call}! Ultimate JARVIS online. Voice, Emotion, Weather, Time, Apps + Gemini brain. How are you feeling today?"
        elif 'who are you' in low:
            reply=f"I am JARVIS Ultimate, your personal assistant from Mukono. I talk, listen, feel your emotion, check weather, open apps, and I have Gemini brain. And I remember you{name_call}."
        else:
            g = ask_gemini(msg, user_name, history_text)
            reply = g if g else f"Got it{name_call}: '{msg}'. Gemini failed - check Render logs."
        return jsonify({"reply": reply, "emotion": emotion})
    except Exception as e:
        print("CHAT ERROR:", e)
        return jsonify({"reply": f"Error boss: {str(e)}", "emotion": "neutral"})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)