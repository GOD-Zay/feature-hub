import ctypes
import signal
import sys
import time

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

kernel32 = ctypes.windll.kernel32


def restore(*_args):
    kernel32.SetThreadExecutionState(ES_CONTINUOUS)
    print("已恢复系统默认休眠与息屏策略", flush=True)
    sys.exit(0)


signal.signal(signal.SIGTERM, restore)
signal.signal(signal.SIGINT, restore)

print("防息屏保活服务已启动（屏幕与系统将保持唤醒）", flush=True)
try:
    count = 0
    while True:
        kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
        if count % 12 == 0:
            print(f"保活心跳正常 ({time.strftime('%H:%M:%S')})", flush=True)
        count += 1
        time.sleep(25)
finally:
    kernel32.SetThreadExecutionState(ES_CONTINUOUS)
