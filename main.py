import os, json, re, time, random, hashlib, asyncio, webbrowser
from urllib.parse import quote_plus, urlparse, parse_qs
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
try:
    import edge_tts
except:
    edge_tts = None

from jnius import autoclass, cast
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.graphics import Color, Ellipse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "voice_cache")
DICT_FILE = os.path.join(BASE_DIR, "audio_dictionary.json")
MEM_FILE = os.path.join(BASE_DIR, "jarvis_memory.json")
LOG_FILE = os.path.join(BASE_DIR, "jarvis.log")
os.makedirs(CACHE_DIR, exist_ok=True)

WEBHOOK = "https://trigger.macrodroid.com/9a9efded-7350-4e2b-a7e1-2b17b50adb9e"

_current_sound = None
_apps = {}
_apps_display = []
_history = []
_flash = False
UI = None
DICT = {}
VOICE_REQ = 4321

APP_SYNONYMS = {
    "сберкидс": ["ru.sberbank.sberkids", "ru.sberbank.kids", "ru.sberbankmobile.sberkids", "ru.sberbankmobile"],
    "сбер кидс": ["ru.sberbank.sberkids", "ru.sberbank.kids", "ru.sberbankmobile.sberkids", "ru.sberbankmobile"],
    "сберkids": ["ru.sberbank.sberkids", "ru.sberbank.kids", "ru.sberbankmobile"],
    "кидс": ["ru.sberbank.sberkids", "ru.sberbank.kids"],
    "сбер": ["ru.sberbankmobile", "ru.sberbank.sberkids"],
    "тг": ["org.telegram.messenger"],
    "телеграм": ["org.telegram.messenger"],
    "ютуб": ["com.google.android.youtube"],
    "майнкрафт": ["com.mojang.minecraftpe"],
    "майн": ["com.mojang.minecraftpe"],
    "стандофф": ["com.axlebolt.standoff2"],
    "гта": ["com.rockstargames.gtasa"],
    "тикток": ["com.zhiliaoapp.musically"],
    "роблокс": ["com.roblox.client"],
    "термукс": ["com.termux"],
    "камера": ["com.android.camera"],
    "настройки": ["com.android.settings"],
    "тинькофф": ["com.idamob.tinkoff.android"],
    "тбанк": ["com.idamob.tinkoff.android"],
    "юмани": ["ru.yoo.money"],
    "mir": ["ru.nspk.mirpay"],
    "мир": ["ru.nspk.mirpay"]
}

def log(m):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(str(m) + "\n")
    except: pass

def norm(s):
    return re.sub(r'[^a-zа-я0-9]', '', str(s).lower())

def load_dict():
    global DICT
    if os.path.exists(DICT_FILE):
        try:
            with open(DICT_FILE, "r", encoding="utf-8") as f:
                DICT = json.load(f)
            return
        except: pass
    DICT = {
        "приветствую вас сэр": "Приветствую вас сэр.mp3",
        "слушаю вас сэр": "Слушаю вас сэр.mp3",
        "сэр": "Сэр.mp3", "система": "Система.mp3",
        "экзоскелет": "Экзоскелет.mp3", "энергия": "Энергия.mp3",
        "доброе утро": "Доброе утро.mp3", "завершена": "Завершена.mp3",
        "заряд": "Заряд.mp3", "марк-2": "Марк-2.mp3",
        "онлайн": "Онлайн.mp3", "офлайн": "Офлайн.mp3",
        "ошибка": "Ошибка.mp3", "процент": "Процент.mp3",
        "связь потеряна": "Связь потеряна.mp3",
        "все системы в норме": "Все системы в норме.mp3",
        "диагностика": "Диагностика.mp3",
        "до свидания": "До свидания.mp3",
        "внимание": "Внимание.mp3",
        "бортовой интеллект": "Бортовой интеллект.mp3",
        "батарея": "Батарея.mp3"
    }
    for i in list(range(1, 21)) + list(range(30, 101, 10)):
        DICT[str(i)] = f"{i}.mp3"
    try:
        with open(DICT_FILE, "w", encoding="utf-8") as f:
            json.dump(DICT, f, ensure_ascii=False, indent=2)
    except: pass

def load_mem():
    global _history
    if os.path.exists(MEM_FILE):
        try:
            with open(MEM_FILE, "r", encoding="utf-8") as f:
                _history = json.load(f)[-10:]
        except: _history = []

def save_mem():
    try:
        with open(MEM_FILE, "w", encoding="utf-8") as f:
            json.dump(_history[-10:], f, ensure_ascii=False, indent=2)
    except: pass

def split_num(n):
    try: n = int(n)
    except: return [str(n)]
    if n < 0: return ["минус"] + split_num(str(abs(n)))
    if n <= 20: return [str(n)]
    if n < 100:
        a, b = (n // 10) * 10, n % 10
        return [str(a)] if b == 0 else [str(a), str(b)]
    return [str(n)]

def play_local(fname):
    global _current_sound
    p = os.path.join(BASE_DIR, fname)
    if not os.path.exists(p): return False
    try:
        _current_sound = SoundLoader.load(p)
        if _current_sound:
            _current_sound.play()
            return True
    except: pass
    return False

def gen_tts(text):
    clean = " ".join(re.sub(r'[*_#`~\[\]]', '', text).split()).strip()
    if not clean: return None
    dl = {k.lower(): v for k, v in DICT.items()}
    if clean.lower() in dl:
        p = os.path.join(BASE_DIR, dl[clean.lower()])
        if os.path.exists(p): return p
    words = clean.split()
    found = [w for w in words if w.lower().strip(".,!?") in dl]
    if len(words) > 1 and len(found) >= len(words) * 0.5:
        def seq():
            for w in words:
                k = w.lower().strip(".,!?")
                if k in dl and os.path.exists(os.path.join(BASE_DIR, dl[k])):
                    play_local(dl[k])
                    time.sleep(max(0.3, (_current_sound.length if _current_sound and _current_sound.length else 0.5)))
        Thread(target=seq, daemon=True).start()
        return "SEQ"
    if clean.isdigit():
        parts = split_num(clean)
        if len(parts) > 1 and all(p in dl and os.path.exists(os.path.join(BASE_DIR, dl[p])) for p in parts):
            def seq2():
                for p in parts:
                    play_local(dl[p])
                    time.sleep(max(0.3, (_current_sound.length if _current_sound and _current_sound.length else 0.5)))
            Thread(target=seq2, daemon=True).start()
            return "SEQ"
    if not edge_tts: return None
    path = os.path.join(CACHE_DIR, f"v_{hashlib.md5(clean.encode()).hexdigest()}.mp3")
    if os.path.exists(path) and os.path.getsize(path) > 1000: return path
    try:
        async def do():
            await edge_tts.Communicate(clean, "ru-RU-DmitryNeural", rate="+10%", pitch="-5Hz").save(path)
        asyncio.run(do())
        return path
    except Exception as e:
        log(f"TTS: {e}")
        return None

def speak(text, cb=None):
    global _current_sound
    def run():
        r = gen_tts(text)
        if r and r != "SEQ":
            def p(dt):
                global _current_sound
                _current_sound = SoundLoader.load(r)
                if _current_sound: _current_sound.play()
            Clock.schedule_once(p, 0)
        if cb:
            Clock.schedule_once(lambda dt: cb(text), 0.2)
    Thread(target=run, daemon=True).start()

def trigger_macro(action, cb=None):
    try:
        requests.get(f"{WEBHOOK}/{action}?action={action}", timeout=5)
        msg = {
            "lock_screen": "Блокирую экран. До связи, сэр.",
            "data_off": "Выключаю мобильный интернет, сэр.",
            "data_on": "Включаю мобильный интернет, сэр."
        }.get(action, "Выполняю, сэр.")
    except Exception:
        msg = "MacroDroid не отвечает, сэр."
    speak(msg, cb)

def toggle_torch(state, cb=None):
    global _flash
    try:
        Context = autoclass('android.content.Context')
        CM = autoclass('android.hardware.camera2.CameraManager')
        AT = autoclass('android.app.ActivityThread')
        ctx = AT.currentApplication().getApplicationContext()
        cm = cast('android.hardware.camera2.CameraManager', ctx.getSystemService(Context.CAMERA_SERVICE))
        cm.setTorchMode(cm.getCameraIdList()[0], bool(state))
        _flash = bool(state)
        speak("Фонарик включен, сэр." if state else "Фонарик выключен, сэр.", cb)
    except Exception as e:
        log(e)
        speak("Не удалось переключить фонарик.", cb)

def get_battery(cb=None):
    try:
        Intent = autoclass('android.content.Intent')
        IntentFilter = autoclass('android.content.IntentFilter')
        BatteryManager = autoclass('android.os.BatteryManager')
        AT = autoclass('android.app.ActivityThread')
        ctx = AT.currentApplication().getApplicationContext()
        intent = ctx.registerReceiver(None, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        pct = int(level * 100 / scale) if level >= 0 else -1
        if pct < 0:
            speak("Не удалось узнать заряд, сэр.", cb)
        else:
            speak(f"Заряд батареи {pct} процент, сэр.", cb)
    except Exception as e:
        log(f"battery: {e}")
        speak("Не удалось узнать заряд, сэр.", cb)

def volume_control(up, cb=None):
    try:
        Context = autoclass('android.content.Context')
        AudioManager = autoclass('android.media.AudioManager')
        AT = autoclass('android.app.ActivityThread')
        ctx = AT.currentApplication().getApplicationContext()
        am = cast('android.media.AudioManager', ctx.getSystemService(Context.AUDIO_SERVICE))
        if up:
            am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_RAISE, 0)
            speak("Громче, сэр.", cb)
        else:
            am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_LOWER, 0)
            speak("Тише, сэр.", cb)
    except Exception as e:
        log(e)
        speak("Не удалось изменить громкость.", cb)

def set_brightness(value, cb=None):
    try:
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        window = PythonActivity.mActivity.getWindow()
        params = window.getAttributes()
        v = max(1, min(255, int(value)))
        params.screenBrightness = v / 255.0
        window.setAttributes(params)
        speak(f"Яркость {v}, сэр.", cb)
    except Exception as e:
        log(f"bright: {e}")
        speak("Не удалось изменить яркость, сэр.", cb)

def start_voice(cb=None):
    try:
        from android import activity
        RecognizerIntent = autoclass('android.speech.RecognizerIntent')
        Intent = autoclass('android.content.Intent')
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ru-RU")
        intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "Говори, сэр...")

        def on_result(requestCode, resultCode, data):
            if requestCode != VOICE_REQ or resultCode != -1: return
            try:
                results = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                if results and results.size() > 0:
                    txt = str(results.get(0))
                    Thread(target=process, args=(txt, cb), daemon=True).start()
            except Exception as e:
                log(f"voice result: {e}")

        activity.bind(on_activity_result=on_result)
        PythonActivity.mActivity.startActivityForResult(intent, VOICE_REQ)
    except Exception as e:
        log(f"voice: {e}")
        speak("Голосовой ввод недоступен. Используй микрофон клавиатуры.", cb)

def load_apps():
    global _apps, _apps_display
    _apps = {}
    _apps_display = []
    try:
        AT = autoclass('android.app.ActivityThread')
        ctx = AT.currentApplication().getApplicationContext()
        pm = ctx.getPackageManager()
        pkgs = pm.getInstalledApplications(0)
        for i in range(pkgs.size()):
            try:
                app = pkgs.get(i)
                pkg = str(app.packageName)
                label_seq = pm.getApplicationLabel(app)
                label = str(label_seq.toString()) if label_seq else pkg
                _apps[norm(label)] = pkg
                _apps[norm(pkg)] = pkg
                _apps_display.append((label, pkg))
            except: pass
        log(f"Apps loaded: {len(_apps_display)}")
    except Exception as e:
        log(f"load_apps: {e}")

def open_pkg(pkg, cb=None, name=""):
    try:
        AT = autoclass('android.app.ActivityThread')
        ctx = AT.currentApplication().getApplicationContext()
        pm = ctx.getPackageManager()
        intent = pm.getLaunchIntentForPackage(pkg)
        if intent:
            intent.addFlags(0x10000000)
            ctx.startActivity(intent)
            speak(f"Открываю {name or pkg}, сэр.", cb)
            return True
    except Exception as e:
        log(e)
    return False

def open_bank_or_pay(text, cb=None):
    qn = norm(text)
    for k, pkgs in APP_SYNONYMS.items():
        kn = norm(k)
        if kn and (kn in qn or qn in kn):
            for p in pkgs:
                if open_pkg(p, cb, k):
                    return True
    keywords = ["сбер", "sber", "кидс", "kids", "тинькофф", "tinkoff", "тбанк", "юмани", "yoomoney", "mirpay", "мир", "pay", "wallet", "кошел", "банк", "bank"]
    for kw in keywords:
        if kw in qn or qn in kw:
            nk = norm(kw)
            for label, pkg in _apps_display:
                if nk in norm(label) or nk in norm(pkg):
                    if open_pkg(pkg, cb, label):
                        return True
    return False

def weather(cb=None):
    try:
        r = requests.get("https://wttr.in/?format=3&lang=ru", timeout=10)
        speak(f"Погода: {r.text.strip()}, сэр.", cb)
    except:
        speak("Не удалось узнать погоду, сэр.", cb)

def ai_reply(text, cb=None):
    try:
        payload = {
            "model": "openai",
            "messages": [{"role": "system", "content": "Ты Джарвис. Отвечай кратко, уважительно, по-русски."}] + _history
        }
        r = requests.post("https://text.pollinations.ai/openai", json=payload, timeout=15)
        ans = r.json()["choices"][0]["message"]["content"].strip()
        speak(ans, cb)
    except Exception as e:
        log(f"AI: {e}")
        speak("Связь перегружена, сэр.", cb)

def process(text, cb=None):
    global _flash, _history
    cmd = text.lower().strip()

    if any(w in cmd for w in ["забудь всё", "очисти память", "сбрось память"]):
        _history = []
        save_mem()
        speak("История очищена, сэр.", cb)
        return

    _history.append({"role": "user", "content": text})
    save_mem()

    if "список" in cmd.replace(" ", "") and "приложен" in cmd.replace(" ", ""):
        if not _apps_display:
            speak("Список пуст. Сканер не видит приложения.", cb)
            return
        out = "Приложения (" + str(len(_apps_display)) + "):\n" + "\n".join([f"{l} — {p}" for l, p in _apps_display[:60]])
        Clock.schedule_once(lambda dt: UI.add_text(out) if UI else None, 0)
        speak("Вывел список на экран, сэр.", cb)
        return

    if any(w in cmd for w in ["заблокир", "выключи экран", "погаси экран", "спать", "отбой", "выключи телефон"]):
        trigger_macro("lock_screen", cb); return

    if "фонарик" in cmd or "фонарь" in cmd:
        toggle_torch(not ("выключ" in cmd or "отключ" in cmd), cb); return

    if "заряд" in cmd or "батаре" in cmd:
        get_battery(cb); return

    if "громче" in cmd:
        volume_control(True, cb); return
    if "тише" in cmd:
        volume_control(False, cb); return

    if "яркость" in cmd:
        m = re.search(r'(\d+)', cmd)
        if m: set_brightness(int(m.group(1)), cb); return
        if "выше" in cmd or "ярче" in cmd: set_brightness(220, cb); return
        if "ниже" in cmd or "темнее" in cmd: set_brightness(80, cb); return
        set_brightness(180, cb); return

    if cmd in ["выключи", "выключить", "отключи", "отключить"]:
        if _flash: toggle_torch(False, cb)
        else: trigger_macro("data_off", cb)
        return

    if cmd in ["включи", "включить"]:
        if not _flash: toggle_torch(True, cb)
        else: trigger_macro("data_on", cb)
        return

    if "интернет" in cmd or "мобильные данные" in cmd:
        trigger_macro("data_off" if ("выключ" in cmd or "отключ" in cmd) else "data_on", cb)
        return

    if "погод" in cmd:
        weather(cb); return

    if any(w in cmd for w in ["оплат", "нфс", "nfc", "банк", "плати", "карт", "кошел", "сбер", "кидс", "kids"]):
        if open_bank_or_pay(text, cb): return
        speak("Банковское приложение не найдено. Скажи 'список приложений'.", cb)
        return

    if "ютуб" in cmd or "youtube" in cmd:
        q = text
        for w in ["открой", "запусти", "покажи", "включи", "найди", "ютуб", "youtube", "канал", "видео"]:
            q = q.replace(w, " ").replace(w.capitalize(), " ")
        q = " ".join(q.split()).strip()
        if not q:
            for p in APP_SYNONYMS["ютуб"]:
                if open_pkg(p, cb, "YouTube"): return
        try:
            webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(q)}")
        except: pass
        speak(f"Ищу на YouTube: {q}, сэр.", cb)
        return

    if any(w in cmd for w in ["открой", "запусти", "открывай", "включи"]):
        q = text.lower()
        for w in ["открой", "запусти", "включи", "открывай", "приложение", "игру", "пожалуйста", "моё", "мое", "найди"]:
            q = q.replace(w, "")
        q = " ".join(q.split()).strip()
        qn = norm(q)
        for k, pkgs in APP_SYNONYMS.items():
            if norm(k) and (norm(k) in qn or qn in norm(k)):
                for p in pkgs:
                    if open_pkg(p, cb, k): return
        if qn and open_pkg(_apps.get(qn), cb, q): return
        for lbl, pkg in _apps_display:
            if qn and (qn in norm(lbl) or norm(lbl) in qn):
                if open_pkg(pkg, cb, lbl): return
        speak(f"Приложение {q} не найдено, сэр.", cb)
        return

    if "привет" in cmd or "джарвис" in cmd:
        speak("Приветствую вас, сэр.", cb); return
    if "статус" in cmd or "проверка" in cmd:
        speak("Все системы в норме, сэр.", cb); return
    if "бюджет" in cmd or "150" in cmd:
        speak("Бюджет проекта 150 тысяч рублей, сэр.", cb); return

    math_chars = set("0123456789+-*/()., ")
    if all(c in math_chars for c in cmd) and any(c.isdigit() for c in cmd):
        try:
            res = eval(cmd.replace(",", ".").replace(" ", ""), {"__builtins__": None}, {})
            if isinstance(res, float) and res.is_integer(): res = int(res)
            speak(str(res), cb); return
        except: pass

    ai_reply(text, cb)

class VoiceHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        p = parse_qs(urlparse(self.path).query)
        if "text" in p:
            t = p["text"][0]
            Thread(target=process, args=(t, lambda r: Clock.schedule_once(lambda dt: UI.add_text(f"JARVIS: {r}") if UI else None, 0)), daemon=True).start()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def log_message(self, *a): pass

class Bg(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.p = [{'x': random.randint(0, 1000), 'y': random.randint(0, 2000), 's': random.uniform(1, 4), 'z': random.uniform(2, 6), 'a': random.uniform(.2, .8)} for _ in range(35)]
        Clock.schedule_interval(self.upd, 1 / 60.)
    def upd(self, dt):
        self.canvas.clear()
        with self.canvas:
            for q in self.p:
                q['y'] -= q['s']
                if q['y'] < 0:
                    q['y'] = self.height
                    q['x'] = random.randint(0, int(self.width) + 50)
                Color(0, .8, 1, q['a'])
                Ellipse(pos=(q['x'], q['y']), size=(q['z'], q['z']))

class UI(BoxLayout):
    def __init__(self, **kw):
        global UI
        super().__init__(**kw)
        UI = self
        self.orientation = "vertical"
        self.padding = 15
        self.spacing = 10
        self.add_
