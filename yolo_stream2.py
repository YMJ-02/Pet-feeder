import threading
import cv2
import time
from picamera2 import Picamera2
from flask import Flask, Response
from ultralytics import YOLO
import paho.mqtt.client as mqtt
import json

# --- MQTT 설정 ---
MQTT_BROKER = "192.168.0.21"
MQTT_PORT = 1883
MQTT_USERNAME = "totoro"
MQTT_PASSWORD = "20010823!"
MQTT_TOPIC = "yolo/pet_detected"

client = mqtt.Client()
client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# --- 전역 변수 ---
latest_frame = None
lock = threading.Lock()
last_sent_time = 0
cooldown = 3  # 감지 후 최소 전송 간격(초)

# --- 카메라/YOLO 초기화 ---
picam2 = Picamera2()
picam2.preview_configuration.main.size = (384, 640)  # 해상도 변경
picam2.preview_configuration.main.format = "RGB888"
picam2.preview_configuration.align()
picam2.configure("preview")
picam2.start()
time.sleep(2)

model = YOLO("yolo11n.pt")

# --- YOLO inferencing 스레드 ---
def yolo_thread_func():
    global latest_frame, last_sent_time
    while True:
        with lock:
            frame = latest_frame.copy() if latest_frame is not None else None
        if frame is not None:
            results = model(frame, verbose=False)
            annotated = results[0].plot()

            detected = False
            detected_class = None
            # COCO 데이터셋: cat=15, dog=16
            for result in results:
                for box in result.boxes:
                    label_id = int(box.cls[0])
                    if label_id == 15:
                        detected = True
                        detected_class = "cat"
                        break
                    elif label_id == 16:
                        detected = True
                        detected_class = "dog"
                        break
                if detected:
                    break

            # 감지되면 MQTT 신호 전송 (cooldown 적용)
            now = time.time()
            if detected and (now - last_sent_time > cooldown):
                payload = {
                    "timestamp": int(now),
                    "event": detected_class  # "dog" 또는 "cat"
                }
                client.publish(MQTT_TOPIC, json.dumps(payload))
                print(f"{detected_class.capitalize()} detected! MQTT message sent.")
                last_sent_time = now

            cv2.imshow("YOLO detection", annotated)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        else:
            time.sleep(0.01)
    cv2.destroyAllWindows()

# --- 카메라 프레임 업데이트 스레드 ---
def camera_thread_func():
    global latest_frame
    while True:
        frame = picam2.capture_array()
        with lock:
            latest_frame = frame
        time.sleep(0.01)

# --- 웹 스트리밍 (Flask) ---
app = Flask(__name__)

def gen():
    global latest_frame
    while True:
        with lock:
            frame = latest_frame.copy() if latest_frame is not None else None
        if frame is not None:
            _, jpeg = cv2.imencode('.jpg', frame)
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
        else:
            time.sleep(0.01)

@app.route('/mjpeg')
def mjpeg():
    return Response(gen(), mimetype='multipart/x-mixed-replace; boundary=frame')

# --- 메인 실행 ---
if __name__ == "__main__":
    cam_thread = threading.Thread(target=camera_thread_func, daemon=True)
    cam_thread.start()
    yolo_thread = threading.Thread(target=yolo_thread_func, daemon=True)
    yolo_thread.start()
    app.run(host='0.0.0.0', port=8091, threaded=True)
