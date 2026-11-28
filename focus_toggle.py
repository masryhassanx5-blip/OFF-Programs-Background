"""
Photoshop Focus Toggle
دوسة أولى: يقفل البرامج المفتوحة والشغالة في الخلفية
دوسة تانية: يفتحها تاني
التشغيل:  pip install psutil   ثم   python focus_toggle.py
"""
import ctypes
import json
import os
import subprocess
import sys
import time
import tkinter as tk
from ctypes import wintypes

import psutil

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "closed_apps.json")

# برامج عمرها ما تتقفل
PROTECTED = {
    "photoshop.exe", "explorer.exe", "python.exe", "pythonw.exe", "cmd.exe",
    "powershell.exe", "windowsterminal.exe", "taskmgr.exe", "dwm.exe",
    "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
    "textinputhost.exe", "applicationframehost.exe", "ctfmon.exe", "sihost.exe",
    "runtimebroker.exe", "systemsettings.exe", "focus_toggle.exe",
}
# أي اسم فيه الكلمات دي يتحمي (أدوبي، درايفرات، قلم الرسم، ...)
PROTECTED_WORDS = ("adobe", "photoshop", "nvidia", "intel", "amd", "realtek",
                   "defender", "antivirus", "wacom", "huion", "xp-pen")
# برامج بتشتغل في الخلفية من غير نافذة وبتتقفل برضو
EXTRA_BACKGROUND = {
    "onedrive.exe", "dropbox.exe", "discord.exe", "spotify.exe", "teams.exe",
    "steam.exe", "skype.exe", "googledrivefs.exe", "epicgameslauncher.exe",
}

user32 = ctypes.windll.user32
WM_CLOSE = 0x0010
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def is_protected(name: str) -> bool:
    n = name.lower()
    return n in PROTECTED or any(w in n for w in PROTECTED_WORDS)


def visible_windows():
    """يرجّع {pid: [hwnd, ...]} لكل البرامج اللي ليها نافذة ظاهرة."""
    result = {}

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            result.setdefault(pid.value, []).append(hwnd)
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return result


def close_apps():
    me = os.getpid()
    windows = visible_windows()
    saved, to_close, to_kill = [], [], []

    for proc in psutil.process_iter(["pid", "name", "exe", "cmdline", "cwd"]):
        try:
            info = proc.info
            name = info["name"] or ""
            if info["pid"] == me or not info["exe"] or is_protected(name):
                continue
            if proc.username() != psutil.Process(me).username():
                continue  # سيبك من عمليات النظام
            has_window = info["pid"] in windows
            is_extra = name.lower() in EXTRA_BACKGROUND
            if not (has_window or is_extra):
                continue
            cmd = info["cmdline"] or [info["exe"]]
            if any(a.startswith("--type=") for a in cmd):
                continue  # عمليات فرعية (زي كروم) بتتفتح لوحدها
            saved.append({"cmd": cmd, "cwd": info["cwd"]})
            (to_close if has_window else to_kill).append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    # إقفال لطيف: لو فيه ملف مش متسيف البرنامج هيسألك وهيفضل مفتوح
    for proc in to_close:
        for hwnd in windows.get(proc.pid, []):
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    for proc in to_kill:
        try:
            proc.terminate()
        except psutil.Error:
            pass

    time.sleep(2)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False)
    return len(saved)


def restore_apps():
    if not os.path.exists(STATE_FILE):
        return 0
    with open(STATE_FILE, encoding="utf-8") as f:
        saved = json.load(f)
    count = 0
    for item in saved:
        try:
            subprocess.Popen(item["cmd"], cwd=item.get("cwd") or None)
            count += 1
        except Exception:
            pass
    os.remove(STATE_FILE)
    return count


class App:
    def __init__(self, root):
        self.root = root
        root.title("Focus")
        root.geometry("260x150")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        self.closed = os.path.exists(STATE_FILE)
        self.btn = tk.Button(root, font=("Segoe UI", 14, "bold"), fg="white",
                             command=self.toggle)
        self.btn.pack(expand=True, fill="both", padx=15, pady=(15, 5))
        self.status = tk.Label(root, font=("Segoe UI", 9))
        self.status.pack(pady=(0, 10))
        self.refresh()

    def refresh(self, msg=""):
        if self.closed:
            self.btn.config(text="▶ رجّع البرامج", bg="#2e8b57")
        else:
            self.btn.config(text="⏹ اقفل البرامج", bg="#c0392b")
        self.status.config(text=msg)

    def toggle(self):
        self.btn.config(state="disabled", text="استنى...")
        self.root.update()
        if self.closed:
            n = restore_apps()
            self.closed = False
            self.btn.config(state="normal")
            self.refresh(f"اتفتح {n} برنامج")
        else:
            n = close_apps()
            self.closed = True
            self.btn.config(state="normal")
            self.refresh(f"اتقفل {n} برنامج")


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("البرنامج ده للويندوز بس")
    root = tk.Tk()
    App(root)
    root.mainloop()
