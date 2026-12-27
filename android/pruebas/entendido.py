"""Toca «Entendido» si la app avisa que el visor web es viejo, o «Esperar» si se colgó otra app del emulador."""
import os
import re
import sys

x = sys.stdin.read()
if "karaoke" in x.lower() and re.search(r"(FXstars|Karaoke)[^\"]*(isn't|no) respond", x):
    sys.exit("LA APP NO RESPONDE")               # eso no se tapa
m = re.search(r'text="(?i:entendido|wait|esperar)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
if m:
    a, b, c, d = map(int, m.groups())
    os.system(f"adb shell input tap {(a + c) // 2} {(b + d) // 2}")
    print("cartel cerrado:", ", ".join(t for t in re.findall(r'text="([^"]{6,90})"', x)[:2]))
