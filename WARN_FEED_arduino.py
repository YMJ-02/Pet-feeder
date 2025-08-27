import paho.mqtt.client as mqtt
import serial
import time
import threading

# ================== 설정 (사용자 환경에 맞게 수정) ==================
# 'ls /dev/tty*' 명령어로 포트 이름을 확인하고 수정하세요.
UNO_PORT = "/dev/ttyACM0"
XIAO_PORT = "/dev/ttyACM1"
SERIAL_BAUDRATE = 9600

# MQTT 설정
MQTT_BROKER = "10.244.216.30"
MQTT_PORT = 1883
MQTT_USERNAME = "totoro"
MQTT_PASSWORD = "20010823!"

# --- MQTT 토픽 정의 ---
MQTT_WARN_TOPIC = "yolo/warn"
MQTT_FEED_TOPIC = "yolo/feed"
MQTT_TEMP_TOPIC = "yolo/sensor/temp"
MQTT_HUMID_TOPIC = "yolo/sensor/hum"
MQTT_FOOD_LEVEL_TOPIC = "yolo/sensor/level"
# ==========================================================================

ser_uno = None
ser_xiao = None

# [추가] Xiao 연결을 위한 함수
def connect_to_xiao():
    """Xiao ESP32S3 시리얼 포트에 연결을 시도합니다."""
    global ser_xiao
    try:
        ser_xiao = serial.Serial(XIAO_PORT, SERIAL_BAUDRATE, timeout=1)
        print(f"Xiao ESP32S3 connected at {XIAO_PORT}")
        time.sleep(2) # 연결 후 안정화 시간
    except serial.SerialException:
        print(f"Could not open port {XIAO_PORT}. Will retry on next command.")
        ser_xiao = None

def on_connect(client, userdata, flags, rc, properties=None): # properties 추가
    if rc == 0:
        print("Successfully connected to MQTT broker.")
        client.subscribe(MQTT_WARN_TOPIC)
        client.subscribe(MQTT_FEED_TOPIC)
        print(f"Subscribed to topics: '{MQTT_WARN_TOPIC}' and '{MQTT_FEED_TOPIC}'")
    else:
        print(f"MQTT connection failed with code: {rc}")

# [수정] on_message 함수에서 Xiao 연결을 확인하고 시도하도록 변경
def on_message(client, userdata, msg):
    global ser_xiao # 전역 변수 ser_xiao를 수정하기 위해 global 키워드 사용

    payload = msg.payload.decode().strip()
    command = b''

    if msg.topic == MQTT_WARN_TOPIC and payload == "WARN":
        print("WARN command received. Sending to devices.")
        command = b'WARN\n'
    
    elif msg.topic == MQTT_FEED_TOPIC:
        try:
            target_weight = int(payload)
            print(f"FEED command received with target weight: {target_weight}g")
            command = f"FEED:{target_weight}\n".encode('utf-8')
        except ValueError:
            print(f"Invalid weight value received on '{MQTT_FEED_TOPIC}': {payload}")
            return

    if command:
        # --- Uno 전송 로직 (기존과 동일) ---
        if ser_uno and ser_uno.is_open:
            try:
                ser_uno.write(command)
                print(f"Command '{command.decode().strip()}' sent to Uno.")
            except serial.SerialException:
                print("Failed to send command to Uno.")
        
        # --- [수정] Xiao 전송 로직 ---
        # 1. Xiao 연결이 되어있는지 확인하고, 안되어있으면 연결 시도
        if ser_xiao is None or not ser_xiao.is_open:
            print("Xiao is not connected. Attempting to connect...")
            connect_to_xiao()

        # 2. 연결이 성공했을 경우에만 데이터 전송
        if ser_xiao and ser_xiao.is_open:
            try:
                ser_xiao.write(command)
                print(f"Command '{command.decode().strip()}' sent to Xiao.")
            except serial.SerialException:
                print("Failed to send command to Xiao.")
                ser_xiao.close()
                ser_xiao = None

# --- 아두이노 Uno로부터 시리얼 데이터를 읽어 MQTT로 발행하는 함수 ---
def read_from_uno_and_publish(client):
    global ser_uno
    while True:
        try:
            if ser_uno is None or not ser_uno.is_open:
                print(f"Attempting to reconnect to {UNO_PORT}...")
                ser_uno = serial.Serial(UNO_PORT, SERIAL_BAUDRATE, timeout=1)
                time.sleep(2)
                print(f"Arduino Uno connected at {UNO_PORT}")

            # [수정] 손상된 데이터(바이트) 수신 시 프로그램이 멈추는 것을 방지
            try:
                line = ser_uno.readline().decode('utf-8').strip()
            except UnicodeDecodeError:
                print("Warning: Received corrupted data from Uno, skipping line.")
                continue # 손상된 데이터는 무시하고 다음 루프로 넘어감

            if line:
                print(f"Data received from Uno: {line}")
                if "T:" in line and "H:" in line and "L:" in line:
                    try:
                        parts = line.split(',')
                        temp_str = parts[0].split(':')[1]
                        hum_str = parts[1].split(':')[1]
                        level_str = parts[2].split(':')[1]
                        
                        client.publish(MQTT_TEMP_TOPIC, temp_str, retain=True)
                        client.publish(MQTT_HUMID_TOPIC, hum_str, retain=True)
                        client.publish(MQTT_FOOD_LEVEL_TOPIC, level_str, retain=True)
                        
                        print(f"Published Temp({temp_str}), Humid({hum_str}), Level({level_str}%) to MQTT.")
                    except (IndexError, ValueError) as e:
                        print(f"Received data format error: {line} - {e}")
        
        except serial.SerialException:
            print(f"Uno serial connection error. Retrying in 5 seconds.")
            if ser_uno:
                ser_uno.close()
            ser_uno = None
            time.sleep(5)
        except Exception as e:
            print(f"Unknown error in Uno reading thread: {e}")
            time.sleep(5)


if __name__ == "__main__":
    # [수정] DeprecationWarning을 해결하기 위해 최신 콜백 API 버전을 명시합니다.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.on_connect = on_connect
    client.on_message = on_message
    
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
    except Exception as e:
        print(f"Could not connect to MQTT Broker: {e}")
        exit()

    uno_thread = threading.Thread(target=read_from_uno_and_publish, args=(client,), daemon=True)
    uno_thread.start()

    print("MQTT-to-Arduino relay is running...")
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("Exiting program.")
        if ser_uno:
            ser_uno.close()
        if ser_xiao:
            ser_xiao.close()
