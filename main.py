import json
import os
import threading

import certifi
import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

try:
    from plyer import tts
except ImportError:
    tts = None

MODEL = "gemini-3.8-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
SYSTEM = ("Ты Джарвис, вежливый и остроумный помощник. "
          "Отвечай по-русски, кратко, без разметки.")
CYAN = (0.25, 0.8, 0.95, 1)


class JarvisApp(App):
    def build(self):
        Window.clearcolor = (0.03, 0.07, 0.12, 1)
        Window.softinput_mode = "below_target"
        self.path = os.path.join(self.user_data_dir, "key.json")
        self.history = []

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        self.key = TextInput(hint_text="API-ключ Gemini", password=True,
                             multiline=False, size_hint_y=None, height=dp(44))
        self.key.text = self.load_key()
        root.add_widget(self.key)

        self.chat = Label(text="Джарвис: К вашим услугам.", size_hint_y=None,
                          font_size=sp(16), halign="left", valign="top")
        self.chat.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
        self.chat.bind(texture_size=lambda w, s: setattr(w, "height", s[1]))
        self.scroll = ScrollView()
        self.scroll.add_widget(self.chat)
        root.add_widget(self.scroll)

        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(6))
        self.entry = TextInput(hint_text="Сообщение", multiline=False)
        self.entry.bind(on_text_validate=self.send)
        self.button = Button(text="Отправить", size_hint_x=None, width=dp(110),
                             background_color=CYAN)
        self.button.bind(on_release=self.send)
        row.add_widget(self.entry)
        row.add_widget(self.button)
        root.add_widget(row)
        return root

    def load_key(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)["key"]
        except (OSError, ValueError, KeyError):
            return ""

    def add(self, text):
        self.chat.text += "\n\n" + text
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def send(self, *args):
        question = self.entry.text.strip()
        key = self.key.text.strip()
        if self.button.disabled or not question:
            return
        if not key:
            self.add("Вставьте API-ключ в верхнее поле.")
            return
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"key": key}, f)
        self.entry.text = ""
        self.button.disabled = True
        self.add("Вы: " + question)
        message = {"role": "user", "parts": [{"text": question}]}
        messages = self.history[-20:] + [message]
        threading.Thread(target=self.ask, args=(key, messages), daemon=True).start()

    def ask(self, key, messages):
        try:
            r = requests.post(
                URL,
                headers={"x-goog-api-key": key},
                json={"system_instruction": {"parts": [{"text": SYSTEM}]},
                      "contents": messages},
                timeout=60,
                verify=certifi.where(),
            )
            if r.status_code != 200:
                raise RuntimeError(f"код {r.status_code}: {r.text[:300]}")
            parts = r.json()["candidates"][0]["content"]["parts"]
            answer = "".join(p.get("text", "") for p in parts
                             if not p.get("thought")).strip()
            Clock.schedule_once(lambda dt: self.done(messages, answer))
        except Exception as error:
            text = f"Ошибка: {error}"
            Clock.schedule_once(lambda dt: self.fail(text))

    def done(self, messages, answer):
        self.history = messages + [{"role": "model", "parts": [{"text": answer}]}]
        self.add("Джарвис: " + answer)
        self.button.disabled = False
        if tts:
            try:
                tts.speak(answer[:1500])
            except Exception:
                self.add("(Озвучка на этом устройстве не сработала.)")

    def fail(self, text):
        self.add(text)
        self.button.disabled = False


if __name__ == "__main__":
    JarvisApp().run()
