import sys
import os
sys.path.append(os.getcwd())

from my_agent.device.hdc_device import HDCDevice

dev = HDCDevice()
elements = dev.get_ui_elements(1320, 2856)
for t, x, y in elements:
    print(f"[{x}, {y}] {t}")
