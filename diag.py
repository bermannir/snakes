# Types the keys A K U O (shin lamed vav final-mem) into the running exe under a Hebrew layout.
import base64, ctypes, subprocess, sys, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL("user32", use_last_error=True)
u.LoadKeyboardLayoutW.restype = ctypes.c_void_p
u.GetKeyboardLayout.restype = ctypes.c_void_p
u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
u.FindWindowW.restype = wintypes.HWND
def tap(vk):
    sc = u.MapVirtualKeyW(vk, 0)
    u.keybd_event(vk, sc, 0, 0); time.sleep(.06); u.keybd_event(vk, sc, 2, 0); time.sleep(.12)
def shot(tag):
    im = ImageGrab.grab(); im.thumbnail((800, 640)); im.convert("RGB").save("s.jpg", quality=60)
    b = base64.b64encode(open("s.jpg", "rb").read()).decode()
    for i in range(0, len(b), 200): print(f"IMG{tag}:" + b[i:i+200])
TITLE = "Snakes - \u05e0\u05d7\u05e9\u05d9\u05dd"
subprocess.Popen(["dist/Snakes.exe"]); time.sleep(35)
h = u.FindWindowW(None, TITLE); print("hwnd", h, "unicode window", u.IsWindowUnicode(h))
u.keybd_event(0x12, 0, 0, 0); u.SetForegroundWindow(h); u.keybd_event(0x12, 0, 2, 0); time.sleep(1)
r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
u.SetCursorPos((r.left + r.right)//2, r.top + 12); u.mouse_event(2,0,0,0,0); u.mouse_event(4,0,0,0,0); time.sleep(1)
print("foreground ok", u.GetForegroundWindow() == h)
tid = u.GetWindowThreadProcessId(h, None)
for k in (0x41, 0x42): tap(k)
time.sleep(.5); shot("E")
for _ in range(2): tap(8)
hkl = u.LoadKeyboardLayoutW("0000040D", 1); print("layout", hex(hkl or 0))
u.PostMessageW(h, 0x50, 0, ctypes.c_int64(hkl or 0).value); time.sleep(2)
print("window layout now", hex(u.GetKeyboardLayout(tid) or 0))
for k in (0x41, 0x4B, 0x55, 0x4F): tap(k)
time.sleep(1); shot("H")
