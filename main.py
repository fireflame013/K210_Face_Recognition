import sensor
import image
import lcd
import KPU as kpu
import time
from Maix import FPIOA, GPIO
import gc
from fpioa_manager import fm
from board import board_info
import utime
import json
import uos

# 加载模型
task_fd = kpu.load("/sd/FaceDetection.smodel")
task_ld = kpu.load("/sd/FaceLandmarkDetection.smodel")
task_fe = kpu.load("/sd/FeatureExtraction.smodel")

# 人脸数据库文件
FACE_DB_FILE = "/sd/face_db.json"
REGISTER_DIR = "/sd/register"

clock = time.clock()

fm.register(board_info.BOOT_KEY, fm.fpioa.GPIOHS0)
key_gpio = GPIO(GPIO.GPIOHS0, GPIO.IN)
start_processing = False

BOUNCE_PROTECTION = 50


def set_key_state(*_):
    global start_processing
    start_processing = True
    utime.sleep_ms(BOUNCE_PROTECTION)


key_gpio.irq(set_key_state, GPIO.IRQ_RISING, GPIO.WAKEUP_NOT_SUPPORT)

lcd.init()
sensor.reset()
sensor.set_pixformat(sensor.RGB565)
sensor.set_framesize(sensor.QVGA)
sensor.set_hmirror(1)
sensor.set_vflip(1)
sensor.run(1)
anchor = (1.889, 2.5245, 2.9465, 3.94056, 3.99987, 5.3658, 5.155437,
          6.92275, 6.718375, 9.01025)  # anchor for face detect
dst_point = [(44, 59), (84, 59), (64, 82), (47, 105),
             (81, 105)]  # standard face key point position
a = kpu.init_yolo2(task_fd, 0.5, 0.3, 5, anchor)
img_lcd = image.Image()
img_face = image.Image(size=(128, 128))
a = img_face.pix_to_ai()
record_ftr = []
record_ftrs = []
names = []

ACCURACY = 75  # 降低阈值，适应换场景


def align_and_extract(face_img):
    """人脸对齐+特征提取"""
    try:
        fmap = kpu.forward(task_ld, face_img)
        plist = fmap[:]
        le = (int(plist[0] * 128 - 10), int(plist[1] * 128))
        re = (int(plist[2] * 128), int(plist[3] * 128))
        nose = (int(plist[4] * 128), int(plist[5] * 128))
        lm = (int(plist[6] * 128), int(plist[7] * 128))
        rm = (int(plist[8] * 128), int(plist[9] * 128))
        src_point = [le, re, nose, lm, rm]
        T = image.get_affine_transform(src_point, dst_point)
        a = image.warp_affine_ai(face_img, img_face, T)
        a = img_face.ai_to_pix()
        fmap = kpu.forward(task_fe, img_face)
        feature = kpu.face_encode(fmap[:])
        return feature
    except:
        return None


def load_face_db():
    """从SD卡加载人脸数据库"""
    global record_ftrs, names
    try:
        with open(FACE_DB_FILE, "r") as f:
            data = json.load(f)
        record_ftrs = []
        names = []
        for person in data.get("faces", []):
            record_ftrs.append(bytes(person["feature"]))
            names.append(person["name"])
        print("Loaded %d faces from SD card" % len(record_ftrs))
    except Exception as e:
        print("No face DB or error: %s" % str(e))
        record_ftrs = []
        names = []


def save_face_db():
    """保存人脸数据库到SD卡"""
    global record_ftrs, names
    try:
        data = {"faces": []}
        for i, ftr in enumerate(record_ftrs):
            person = {
                "name": names[i],
                "feature": list(ftr)
            }
            data["faces"].append(person)
        with open(FACE_DB_FILE, "w") as f:
            json.dump(data, f)
        print("Saved %d faces to SD card" % len(record_ftrs))
    except Exception as e:
        print("Save error: %s" % str(e))


def auto_register():
    """自动注册模式：扫描/sd/register/各文件夹，进行离线注册"""
    global record_ftrs, names
    try:
        if not REGISTER_DIR in uos.listdir("/sd"):
            print("No register folder")
            return
    except:
        print("SD card error")
        return

    print("Auto register mode...")
    folders = []
    try:
        for item in uos.listdir(REGISTER_DIR):
            path = REGISTER_DIR + "/" + item
            if uos.stat(path)[0] == 0x4000:  # directory
                folders.append(item)
    except Exception as e:
        print("Scan error: %s" % str(e))
        return

    if len(folders) == 0:
        print("No subfolders found")
        return

    record_ftrs = []
    names = []
    new_ftrs = []
    new_names = []

    for folder in folders:
        folder_path = REGISTER_DIR + "/" + folder
        try:
            files = uos.listdir(folder_path)
        except:
            continue

        # 只处理jpg/png图片
        img_files = [f for f in files if f.endswith(".jpg") or f.endswith(".png")]
        if len(img_files) == 0:
            continue

        print("Processing %s, %d photos..." % (folder, len(img_files)))
        ftr_list = []

        for fname in img_files:
            fpath = folder_path + "/" + fname
            try:
                img = image.Image(fpath)
                code = kpu.run_yolo2(task_fd, img)
                if code:
                    i = code[0]
                    face_cut = img.cut(i.x(), i.y(), i.w(), i.h())
                    face_cut_128 = face_cut.resize(128, 128)
                    a = face_cut_128.pix_to_ai()
                    feature = align_and_extract(face_cut_128)
                    if feature:
                        ftr_list.append(feature)
                        print("  OK: %s" % fname)
                    del face_cut_128
                else:
                    print("  Skip: %s (no face)" % fname)
            except Exception as e:
                print("  Error: %s" % str(e))
                continue

        if len(ftr_list) > 0:
            # 多张照片取平均
            avg = [0] * 128
            for f in ftr_list:
                for j in range(128):
                    avg[j] += f[j]
            for j in range(128):
                avg[j] = int(avg[j] / len(ftr_list))
            new_ftrs.append(bytes(avg))
            new_names.append(folder)
            print("  %s registered (%d photos)" % (folder, len(ftr_list)))

    if len(new_ftrs) > 0:
        record_ftrs = new_ftrs
        names = new_names
        save_face_db()
        print("Auto register done: %d people" % len(record_ftrs))
    else:
        print("No valid faces found")


# 启动时：先尝试自动注册，再加载数据库
auto_register()
load_face_db()

while (1):
    img = sensor.snapshot()
    clock.tick()
    code = kpu.run_yolo2(task_fd, img)
    if code:
        for i in code:
            a = img.draw_rectangle(i.rect())
            face_cut = img.cut(i.x(), i.y(), i.w(), i.h())
            face_cut_128 = face_cut.resize(128, 128)
            a = face_cut_128.pix_to_ai()
            feature = align_and_extract(face_cut_128)
            if feature is None:
                del face_cut_128
                continue
            scores = []
            for j in range(len(record_ftrs)):
                score = kpu.face_compare(record_ftrs[j], feature)
                scores.append(score)
            max_score = 0
            index = 0
            for k in range(len(scores)):
                if max_score < scores[k]:
                    max_score = scores[k]
                    index = k
            if max_score > ACCURACY:
                a = img.draw_string(i.x(), i.y(), ("%s:%2.1f" % (
                    names[index], max_score)), color=(0, 255, 0), scale=2)
            else:
                a = img.draw_string(i.x(), i.y(), ("X:%2.1f" % (
                    max_score)), color=(255, 0, 0), scale=2)
            if start_processing:
                record_ftr = feature
                record_ftrs.append(record_ftr)
                # 新录入的人暂时用"New"命名
                names.append("New%d" % (len(names) + 1))
                save_face_db()
                start_processing = False

            del face_cut_128
            break
    fps = clock.fps()
    print("%2.1f fps" % fps)
    a = img.draw_string(5, 0, ("FPS:%2.1f" % fps), color=(0, 255, 255), scale=2)
    a = lcd.display(img)
    gc.collect()