# K210 人脸识别门禁

基于嘉楠堪智 K210 的离线人脸识别方案，接入 Home Assistant。

## 硬件

- **开发板**: MaixBit (K210, 1 TOPS 算力)
- **摄像头**: K210 板载摄像头
- **输出**: GPIOHS1 高脉冲信号（可触发继电器/门禁）

## 功能

- **离线人脸识别**: 无需联网，模型本地运行
- **按压 BOOT_KEY 注册人脸**: 每次按压采集 5 张照片，取平均特征
- **掉电保存**: 人脸数据库持久化到 SD 卡 (`/sd/face_db.json`)
- **GPIO 输出**: 识别成功后 GPIOHS1 输出 1 秒高脉冲

## 文件结构

```
k210-face-recognition/
├── main.py          # 主程序（MaixPy）
├── find_models.py   # 模型文件下载辅助脚本
├── README.md        # 本文件
└── SD卡/
    ├── face_db.json              # 人脸数据库（运行时生成）
    ├── FaceDetection.smodel      # 人脸检测模型
    ├── FaceLandmarkDetection.smodel  # 五点关键点检测模型
    ├── FeatureExtraction.smodel # 特征提取模型
    └── register/                # 离线注册目录（放照片自动注册）
```

## 模型文件

从 MaixHub 下载，存入 SD 卡根目录：

| 文件 | 说明 |
|------|------|
| `FaceDetection.smodel` | 人脸检测 |
| `FaceLandmarkDetection.smodel` | 5点关键点 |
| `FeatureExtraction.smodel` | 128维特征向量提取 |

下载: https://www.maixhub.com/ （搜索"人脸识别"）

## 使用方法

### 1. 烧录 MaixPy IDE

下载 MaixPy IDE，连接 MaixBit，烧录固件。

### 2. 放入模型文件

将三个 `.smodel` 文件复制到 SD 卡根目录。

### 3. 修改 WiFi（可选，如需 MQTT）

`main.py` 开头 `WIFI_SSID` / `WIFI_PASS` 配置 WiFi，MQTT 相关配置在 `config.py` 中。

### 4. 注册人脸

按压 BOOT_KEY，屏幕显示"请放置人脸"后放入目标人脸，再次按压完成注册。注册信息保存到 `/sd/face_db.json`。

### 5. 离线注册模式

在 SD 卡根目录创建 `/sd/register/` 文件夹，文件夹名即人员姓名，文件夹内放入该人员的照片（建议不同光照/角度 5 张），上电自动注册。

## GPIO 输出

识别成功后，GPIOHS1 输出高电平脉冲（3.3V，1秒），可接继电器或直接触发门禁。

如需接入 Home Assistant，可配合 ESP32 或树莓派做 MQTT 上报。

## 作者

代码由 **大蓝**（AI助手）与 **fireflame013** 共同完成。