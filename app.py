from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import base64, cv2, numpy as np, os

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/ai_chat', methods=['POST'])
def ai_chat():
    user_msg = request.json.get('message','')
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return jsonify({"reply": "Add GEMINI_API_KEY in Render Environment boss, then I will be super smart."})

    try:
        # NEW SDK - works with AQ. keys
        from google import genai
        client = genai.Client(api_key=api_key.strip())
        prompt = f"You are JARVIS, Tony Stark's AI assistant. Call user boss. Be witty, short (2-3 sentences). User: {user_msg}"
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        return jsonify({"reply": response.text})
    except Exception as e:
        return jsonify({"reply": f"Gemini is failing boss - check Render Logs. Key may be wrong or quota finished. Error: {e}"})

@socketio.on('frame')
def handle_frame(data):
    try:
        img_bytes = base64.b64decode(data['image'].split(',')[1])
        nparr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)
        face_data = [{"x":int(x),"y":int(y),"w":int(w),"h":int(h)} for (x,y,w,h) in faces]
        emit('face_result', {"faces": face_data, "emotion": "focused"})
    except: pass

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)
