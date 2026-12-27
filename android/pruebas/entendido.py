"""Toca «Entendido» si la app está mostrando el aviso de visor web viejo."""
import os
import re
import sys

m = re.search(r'text="(?i:entendido)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', sys.stdin.read())
if m:
    a, b, c, d = map(int, m.groups())
    os.system(f"adb shell input tap {(a + c) // 2} {(b + d) // 2}")
    print("aviso de visor web viejo: cerrado")
