# Android 设备快速开始指南

如果你没有鸿蒙设备，可以使用 Android 设备或模拟器！

## 方式一：使用 Android 模拟器（无需真机）

### 1. 安装 Android Studio

```bash
# macOS
brew install --cask android-studio

# 或手动下载：https://developer.android.com/studio
```

### 2. 创建虚拟设备

1. 打开 Android Studio
2. 选择 `More Actions` -> `Virtual Device Manager`
3. 点击 `Create Device`
4. 选择设备型号（推荐 Pixel 5）
5. 选择系统镜像（推荐 Android 13）
6. 完成创建并启动模拟器

### 3. 验证连接

```bash
adb devices
# 应显示：
# emulator-5554   device
```

### 4. 安装 ADB Keyboard（模拟器需要）

```bash
# 下载 ADB Keyboard
curl -L -o ADBKeyboard.apk https://github.com/senzhk/ADBKeyBoard/raw/master/ADBKeyboard.apk

# 安装到模拟器
adb install ADBKeyboard.apk

# 启用 ADB Keyboard
adb shell ime enable com.android.adbkeyboard/.AdbIME
adb shell ime set com.android.adbkeyboard/.AdbIME
```

---

## 方式二：使用 Android 真机

### 1. 开启开发者模式

- 设置 -> 关于手机 -> 连续点击「版本号」7 次

### 2. 开启 USB 调试

- 设置 -> 开发者选项 -> USB 调试

### 3. 连接设备

```bash
# USB 连接后验证
adb devices

# 如果显示 unauthorized，在手机上点击「允许 USB 调试」
```

### 4. 安装 ADB Keyboard

```bash
# 下载并安装
curl -L -o ADBKeyboard.apk https://github.com/senzhk/ADBKeyBoard/raw/master/ADBKeyboard.apk
adb install ADBKeyboard.apk

# 启用
adb shell ime enable com.android.adbkeyboard/.AdbIME
```

---

## 方式三：使用第三方模拟器（最简单）

### 雷电模拟器（推荐）

1. 下载安装：https://www.ldmnq.com/
2. 启动模拟器
3. 进入设置 -> 关于平板电脑 -> 连续点击「版本号」7 次
4. 返回设置 -> 开发者选项 -> 开启 USB 调试
5. 找到雷电模拟器的 ADB 路径（通常在安装目录下）
6. 连接：

```bash
# 雷电模拟器默认端口
adb connect 127.0.0.1:5555

# 或使用雷电自带的 adb
# /Applications/LDPlayer.app/Contents/MacOS/adb devices
```

---

## 使用原项目测试

你的项目已经包含完整的 Android 支持！

### 快速测试

```bash
cd /Users/songjiawen/Desktop/PythonProject/Open-AutoGLM

# 安装依赖
pip install -r requirements.txt
pip install -e .

# 测试连接
python main.py --list-devices

# 使用 DeepSeek 执行任务
python main.py \
  --base-url https://api.deepseek.com/v1 \
  --model deepseek-chat \
  --apikey "your-deepseek-api-key" \
  "打开设置"
```

### Python API

```python
from phone_agent import PhoneAgent
from phone_agent.model import ModelConfig

# 配置模型
model_config = ModelConfig(
    base_url="https://api.deepseek.com/v1",
    model_name="deepseek-chat",
    api_key="your-api-key"
)

# 创建 Agent
agent = PhoneAgent(model_config=model_config)

# 执行任务
result = agent.run("打开计算器，计算 1+1")
print(result)
```

---

## 推荐方案对比

| 方案 | 优点 | 缺点 | 推荐度 |
|------|------|------|--------|
| Android Studio AVD | 官方支持，稳定 | 下载大，启动慢 | ⭐⭐⭐⭐ |
| 雷电模拟器 | 轻量，快速，国内快 | 非官方 | ⭐⭐⭐⭐⭐ |
| Android 真机 | 真实环境 | 需要真机 | ⭐⭐⭐⭐⭐ |

---

## 下一步

1. 选择一种方案安装模拟器或连接真机
2. 验证 `adb devices` 能看到设备
3. 安装 ADB Keyboard
4. 运行测试！

有问题随时问！
