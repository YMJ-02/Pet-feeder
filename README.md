# 🐾 AI 반려동물 관찰 스마트 급식기 (Pet Feeder with AI Vision)

이 프로젝트는 **라즈베리파이**와 **아두이노**를 연동하고, **YOLO 객체 감지 기술**과 **Home Assistant(홈 어시스턴트)**를 활용하여 만든 지능형 자동 급식 시스템입니다. Pi 카메라를 통해 반려동물의 종류(강아지/고양이)를 실시간으로 식별하고, 사료의 잔량과 주변 온습도를 측정하여 최적의 사육 환경을 조성합니다. 모든 기능은 홈 어시스턴트 대시보드를 통해 원격으로 제어 및 모니터링이 가능합니다.



### ✨ 주요 기능

* [cite_start]**AI 객체 감지**: YOLOv11 모델을 사용하여 Pi 카메라 영상에서 **강아지와 고양이를 실시간으로 식별**합니다[cite: 1, 4].
* **지능형 급식 및 경고**:
    * [cite_start]**자동 급식**: 홈 어시스턴트에서 설정한 시간에 맞춰 목표 무게만큼 정확히 사료를 공급합니다[cite: 3, 5, 6].
    * [cite_start]**비인가 접근 경고**: 고양이가 밥그릇에 접근하거나, 급식 시간이 아닌데 강아지가 접근하면 **부저로 경고음**을 울립니다[cite: 3, 5, 6].
* **다중 센서 모니터링**:
    * [cite_start]**사료 잔량**: 초음파 센서가 사료통의 남은 양을 **백분율(%)**로 측정합니다[cite: 3].
    * [cite_start]**무게 측정**: 로드셀 센서가 배급될 사료의 무게를 정밀하게 측정합니다[cite: 3].
    * [cite_start]**온습도**: DHT11 센서가 사료 보관 장소의 **온도와 습도**를 측정합니다[cite: 3].
* **원격 제어 및 모니터링**:
    * [cite_start]**실시간 영상 스트리밍**: Flask 웹 서버를 통해 외부에서 실시간으로 반려동물의 모습을 확인할 수 있습니다[cite: 4].
    * [cite_start]**홈 어시스턴트 연동**: MQTT 프로토콜을 이용해 모든 센서 데이터(온습도, 사료 잔량)를 홈 어시스턴트 대시보드에 표시하고, 원격으로 급식 명령을 내릴 수 있습니다[cite: 3, 5].

### ⚙️ 시스템 아키텍처

이 시스템은 각 하드웨어가 명확한 역할을 분담하여 유기적으로 동작합니다.

1.  **AI 및 통신 허브 (라즈베리파이)**:
    * [cite_start]`yolo_stream2.py`: Pi 카메라로 영상을 받아 YOLO 모델로 반려동물을 식별하고, 결과를 MQTT `yolo/pet_detected` 토픽으로 발행합니다[cite: 4].
    * [cite_start]`WARN_FEED_arduino.py`: 홈 어시스턴트로부터 오는 MQTT 명령(`yolo/warn`, `yolo/feed`)을 수신하여 아두이노로 시리얼 명령을 전달하고, 아두이노로부터 받은 센서 값을 다시 MQTT 토픽으로 발행하는 **중간다리 역할**을 합니다[cite: 3].

2.  **센서 및 하드웨어 제어 (아두이노)**:
    * [cite_start]`BUZZER_SERVO_HT_WEIGHT_LEVEL_V3.ino`: 라즈베리파이로부터 시리얼 명령을 받아 **서보 모터(급식)**와 **부저(경고)**를 직접 제어합니다[cite: 6]. [cite_start]또한 5초 간격으로 온습도, 사료 잔량 센서 값을 읽어 라즈베리파이로 전송합니다[cite: 6].

3.  **중앙 자동화 및 UI (홈 어시스턴트)**:
    * [cite_start]`automations.yaml`: MQTT로 들어온 반려동물 감지 이벤트를 기반으로 **자동화 규칙**(예: 특정 시간에 급식, 고양이 감지 시 경고)을 실행하고, 라즈베리파이로 제어 명령을 보냅니다[cite: 5].



### 🛠️ 설치 및 설정

#### 1. 아두이노 설정

1.  [cite_start]`BUZZER_SERVO_HT_WEIGHT_LEVEL_V3.ino` 파일을 아두이노에 업로드합니다[cite: 6].
2.  [cite_start]하드웨어를 아래 핀 번호에 맞게 연결합니다[cite: 6]:
    * **서보 모터**: D9
    * **부저**: D8
    * **DHT11 (온습도)**: D2
    * **HX711 (무게 센서)**: DOUT - D6, SCK - D7
    * **초음파 센서**: TRIG - D10, ECHO - D11

---
#### 2. 라즈베리파이 설정

라즈베리파이 터미널에서 다음 과정을 진행합니다.

1.  **시스템 및 패키지 준비**:
    ```bash
    # OS 최신화
    sudo apt-get update && sudo apt-get upgrade -y

    # 필수 패키지 설치
    sudo apt-get install python3 python3-pip python3-venv git screen python3-picamera2 python3-opencv
    ```
    [cite_start][cite: 1]
2.  **파이썬 라이브러리 설치**:
    ```bash
    pip install --break-system-packages ultralytics opencv-python paho-mqtt flask pyserial
    ```
    [cite_start][cite: 1]
3.  [cite_start]**YOLO 모델 다운로드**: Python 환경에서 아래 코드를 최초 1회 실행하여 모델 파일을 다운로드합니다[cite: 1].
    ```python
    from ultralytics import YOLO
    YOLO("yolo11n.pt")
    ```

---
#### 3. 홈 어시스턴트 설정

1.  [cite_start]**MQTT 통합 구성요소**를 설치하고 활성화합니다[cite: 1].
2.  [cite_start]`automations.yaml` 파일에 프로젝트에 맞는 자동화 규칙(고양이 감지 시 경고, 정시 급식 등)을 추가합니다[cite: 1, 5].
3.  대시보드에 MQTT 센서(온도, 습도, 사료 잔량)와 급식을 위한 버튼을 추가하여 UI를 구성합니다.

### 🚀 실행 방법

1.  **아두이노**에 전원을 연결하여 하드웨어 제어 준비를 마칩니다.
2.  **라즈베리파이**에서 두 개의 터미널을 열고 각각 아래의 스크립트를 실행합니다.
    * **터미널 1 (AI 객체 감지 및 스트리밍)**:
        ```bash
        python3 yolo_stream2.py
        ```
        [cite_start][cite: 1]
    * [cite_start]**터미널 2 (MQTT-시리얼 통신)**: `screen`을 사용하여 백그라운드에서 실행하는 것을 권장합니다[cite: 1].
        ```bash
        screen -S serial_relay
        python3 WARN_FEED_arduino.py
        # screen 종료: Ctrl+A, D
        ```
3.  **홈 어시스턴트** 대시보드에 접속하여 센서 값이 정상적으로 들어오는지 확인하고, 원격 제어 기능을 테스트합니다.
4.  [cite_start]웹 브라우저에서 `http://<라즈베리파이_IP>:8091/mjpeg`에 접속하여 실시간 카메라 스트리밍을 확인할 수 있습니다[cite: 1, 4].
