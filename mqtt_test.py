import paho.mqtt.client as mqtt

MQTT_BROKER = "192.168.0.21"
MQTT_PORT = 1883
MQTT_USERNAME = "totoro"
MQTT_PASSWORD = "20010823!"

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Y")
        client.publish("yolo/test", "raspberrypi connected")
    else:
        print("N, code:", rc)

client = mqtt.Client()
client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
client.on_connect = on_connect

client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

import time
time.sleep(2)
client.loop_stop()
