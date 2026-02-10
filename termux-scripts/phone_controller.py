"""
Open-AutoGLM 混合方案 - 手机控制器（自动降级逻辑）
版本: 2.0.0

变更说明（v2.0）:
- 新增 API 服务端模式：AI API 调用通过服务端代理完成
- 设备 Token 认证替代本地 API Key
- 保留本地设备控制（无障碍服务 / LADB）

支持的架构:
  客户端(Termux) → AutoGLM API Server(持有Key) → AI API
  客户端(Termux) → Android AutoGLM Helper(localhost:8080) → 设备操作

支持两种控制模式:
1. 无障碍服务模式 (优先) - 通过 AutoGLM Helper APP
2. LADB 模式 (备用) - 通过 ADB 连接

AI API 调用方式:
1. 服务端代理模式 (优先) - 通过 AutoGLM API Server
2. 本地直连模式 (备用) - 使用本地环境变量中的 Key
"""

import os
import subprocess
import requests
import base64
import time
import json
import logging
from typing import Optional, Tuple, Dict, Any
from PIL import Image
from io import BytesIO

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('PhoneController')


class AutoGLMAPIClient:
    """AutoGLM API 服务端客户端 - 代理所有 AI API 调用"""

    def __init__(self, server_url: str, device_token: str):
        """
        初始化 API 客户端

        Args:
            server_url: AutoGLM API Server 地址，如 http://your-server:9000
            device_token: 设备令牌，注册设备时获取
        """
        self.server_url = server_url.rstrip('/')
        self.device_token = device_token
        self.headers = {
            "Authorization": f"Bearer {device_token}",
            "Content-Type": "application/json",
        }
        self._verified = False

    def verify(self) -> bool:
        """验证服务端连接和设备令牌"""
        try:
            resp = requests.get(
                f"{self.server_url}/api/v1/devices/me",
                headers=self.headers,
                timeout=10
            )
            if resp.status_code == 200:
                info = resp.json()
                logger.info(f"服务端认证成功: 设备 '{info.get('name', 'unknown')}' (ID: {info.get('id', '?')})")
                self._verified = True
                return True
            else:
                logger.error(f"服务端认证失败: HTTP {resp.status_code} - {resp.text}")
                return False
        except requests.ConnectionError:
            logger.error(f"无法连接到服务端: {self.server_url}")
            return False
        except Exception as e:
            logger.error(f"服务端验证失败: {e}")
            return False

    def chat_completion(self, messages: list, model: str = None,
                        temperature: float = 0.7, max_tokens: int = 4096,
                        stream: bool = False, **kwargs) -> dict:
        """
        通过服务端代理调用 AI 聊天补全

        Args:
            messages: OpenAI 格式的消息列表
            model: 模型名称（可选，不填使用服务端默认）
            temperature: 温度参数
            max_tokens: 最大 token 数
            stream: 是否流式返回
            **kwargs: 额外参数

        Returns:
            AI API 原始响应
        """
        body = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        if model:
            body["model"] = model
        if kwargs:
            body["extra"] = kwargs

        try:
            resp = requests.post(
                f"{self.server_url}/api/v1/ai/chat/completions",
                headers=self.headers,
                json=body,
                timeout=120
            )

            if resp.status_code == 200:
                return resp.json()
            else:
                logger.error(f"AI API 调用失败: HTTP {resp.status_code} - {resp.text}")
                raise Exception(f"AI API 错误: {resp.text}")

        except requests.ConnectionError:
            raise Exception(f"无法连接到 API 服务端: {self.server_url}")
        except requests.Timeout:
            raise Exception("AI API 请求超时")

    def simple_completion(self, instruction: str,
                          screenshot_base64: str = None,
                          system_prompt: str = None) -> dict:
        """
        简化的 AI 调用 - 发送指令和可选截图

        Args:
            instruction: 用户指令
            screenshot_base64: Base64 编码的截图（可选）
            system_prompt: 系统提示（可选）

        Returns:
            AI API 响应
        """
        body = {
            "instruction": instruction,
        }
        if screenshot_base64:
            body["screenshot_base64"] = screenshot_base64
        if system_prompt:
            body["system_prompt"] = system_prompt

        try:
            resp = requests.post(
                f"{self.server_url}/api/v1/ai/simple",
                headers=self.headers,
                json=body,
                timeout=120
            )

            if resp.status_code == 200:
                return resp.json()
            else:
                logger.error(f"简化 AI 调用失败: HTTP {resp.status_code} - {resp.text}")
                raise Exception(f"AI API 错误: {resp.text}")

        except requests.ConnectionError:
            raise Exception(f"无法连接到 API 服务端: {self.server_url}")

    def create_task(self, instruction: str) -> dict:
        """在服务端创建任务记录"""
        try:
            resp = requests.post(
                f"{self.server_url}/api/v1/tasks/",
                headers=self.headers,
                json={"instruction": instruction},
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json()
            else:
                logger.warning(f"创建任务失败: {resp.text}")
                return {}
        except Exception as e:
            logger.warning(f"创建任务失败: {e}")
            return {}

    def update_task(self, task_id: str, status: str = None,
                    result: str = None, steps: str = None):
        """更新任务状态"""
        body = {}
        if status:
            body["status"] = status
        if result:
            body["result"] = result
        if steps:
            body["steps"] = steps

        try:
            requests.put(
                f"{self.server_url}/api/v1/tasks/{task_id}",
                headers=self.headers,
                json=body,
                timeout=10
            )
        except Exception as e:
            logger.warning(f"更新任务失败: {e}")

    def get_usage(self) -> dict:
        """获取 API 使用统计"""
        try:
            resp = requests.get(
                f"{self.server_url}/api/v1/ai/usage",
                headers=self.headers,
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    def update_device_status(self, status: str):
        """更新设备在线状态"""
        try:
            requests.put(
                f"{self.server_url}/api/v1/devices/me/status",
                headers=self.headers,
                json={"status": status},
                timeout=5
            )
        except Exception:
            pass


class PhoneController:
    """手机控制器 - 支持自动降级和服务端代理"""

    # 控制模式
    MODE_ACCESSIBILITY = "accessibility"  # 无障碍服务模式
    MODE_LADB = "ladb"  # LADB 模式
    MODE_NONE = "none"  # 无可用模式

    def __init__(self, helper_url: str = "http://localhost:8080",
                 server_url: str = None, device_token: str = None):
        """
        初始化手机控制器

        Args:
            helper_url: AutoGLM Helper 的 URL（本地设备控制）
            server_url: AutoGLM API Server 的 URL（服务端代理）
            device_token: 设备令牌（服务端认证）
        """
        self.helper_url = helper_url
        self.mode = self.MODE_NONE
        self.adb_device = None

        # 初始化 API 客户端（服务端模式）
        self.api_client: Optional[AutoGLMAPIClient] = None

        # 优先从环境变量读取服务端配置
        _server_url = server_url or os.environ.get("AUTOGLM_SERVER_URL", "")
        _device_token = device_token or os.environ.get("AUTOGLM_DEVICE_TOKEN", "")

        if _server_url and _device_token:
            self.api_client = AutoGLMAPIClient(_server_url, _device_token)
            if self.api_client.verify():
                logger.info(f"✅ 服务端模式已启用: {_server_url}")
                self.api_client.update_device_status("online")
            else:
                logger.warning("⚠️ 服务端连接失败，将尝试本地模式")
                self.api_client = None
        elif _server_url:
            logger.warning("⚠️ 已配置服务端地址但缺少设备令牌 (AUTOGLM_DEVICE_TOKEN)")
        else:
            logger.info("未配置服务端地址，使用本地模式")

        # 自动检测可用的设备控制模式
        self._detect_mode()

    def _detect_mode(self):
        """检测可用的控制模式"""
        logger.info("检测可用的控制模式...")

        # 1. 尝试无障碍服务模式
        if self._try_accessibility_service():
            self.mode = self.MODE_ACCESSIBILITY
            logger.info(f"✅ 使用无障碍服务模式 ({self.helper_url})")
            return

        # 2. 降级到 LADB 模式
        if self._try_ladb():
            self.mode = self.MODE_LADB
            logger.warning(f"⚠️ 降级到 LADB 模式 (设备: {self.adb_device})")
            return

        # 3. 都不可用
        self.mode = self.MODE_NONE
        logger.error("❌ 无可用控制方式")
        raise Exception(
            "无法连接到手机控制服务！\n"
            "请确保:\n"
            "1. AutoGLM Helper 已运行并开启无障碍权限\n"
            "2. 或者 LADB 已配对并运行\n"
        )

    def _try_accessibility_service(self) -> bool:
        """尝试连接无障碍服务"""
        try:
            response = requests.get(
                f"{self.helper_url}/status",
                timeout=3
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('accessibility_enabled'):
                    return True
                else:
                    logger.warning("AutoGLM Helper 运行中，但无障碍服务未开启")
                    return False

            return False
        except Exception as e:
            logger.debug(f"无障碍服务连接失败: {e}")
            return False

    def _try_ladb(self) -> bool:
        """尝试连接 LADB"""
        try:
            # 检查 adb 是否可用
            result = subprocess.run(
                ['adb', 'devices'],
                capture_output=True,
                text=True,
                timeout=3
            )

            if result.returncode != 0:
                logger.debug("ADB 命令不可用")
                return False

            # 解析设备列表
            lines = result.stdout.strip().split('\n')[1:]  # 跳过标题行
            devices = [line.split('\t')[0] for line in lines if '\tdevice' in line]

            if not devices:
                logger.debug("未找到已连接的 ADB 设备")
                return False

            # 使用第一个设备
            self.adb_device = devices[0]
            logger.info(f"找到 ADB 设备: {self.adb_device}")

            # 测试连接
            test_result = subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'echo', 'test'],
                capture_output=True,
                timeout=3
            )

            return test_result.returncode == 0

        except Exception as e:
            logger.debug(f"LADB 连接失败: {e}")
            return False

    def is_server_mode(self) -> bool:
        """是否启用了服务端代理模式"""
        return self.api_client is not None

    def get_mode(self) -> str:
        """获取当前控制模式"""
        return self.mode

    def get_mode_info(self) -> Dict[str, Any]:
        """获取完整的模式信息"""
        return {
            "control_mode": self.mode,
            "server_mode": self.is_server_mode(),
            "helper_url": self.helper_url,
            "server_url": self.api_client.server_url if self.api_client else None,
        }

    # ==========================
    # AI API 调用（通过服务端代理）
    # ==========================

    def ai_chat(self, messages: list, **kwargs) -> dict:
        """
        调用 AI 聊天补全

        优先通过服务端代理，降级到本地 API Key

        Args:
            messages: OpenAI 格式的消息列表
            **kwargs: 额外参数

        Returns:
            AI API 响应
        """
        if self.api_client:
            return self.api_client.chat_completion(messages, **kwargs)
        else:
            # 降级到本地模式（使用本地环境变量中的 Key）
            return self._local_ai_chat(messages, **kwargs)

    def ai_simple(self, instruction: str, screenshot: Image.Image = None,
                  system_prompt: str = None) -> dict:
        """
        简化的 AI 调用

        Args:
            instruction: 用户指令
            screenshot: PIL.Image 截图（可选）
            system_prompt: 系统提示（可选）

        Returns:
            AI API 响应
        """
        screenshot_b64 = None
        if screenshot:
            buffer = BytesIO()
            screenshot.save(buffer, format="JPEG", quality=80)
            screenshot_b64 = base64.b64encode(buffer.getvalue()).decode()

        if self.api_client:
            return self.api_client.simple_completion(
                instruction, screenshot_b64, system_prompt
            )
        else:
            return self._local_ai_simple(instruction, screenshot_b64, system_prompt)

    def _local_ai_chat(self, messages: list, **kwargs) -> dict:
        """本地模式 AI 调用（使用环境变量中的 Key）"""
        api_key = os.environ.get("PHONE_AGENT_API_KEY", "")
        base_url = os.environ.get("PHONE_AGENT_BASE_URL", "https://api.grsai.com/v1")
        model = kwargs.pop("model", None) or os.environ.get("PHONE_AGENT_MODEL", "gpt-4-vision-preview")

        if not api_key:
            raise Exception(
                "未配置 AI API！\n"
                "请选择以下方式之一:\n"
                "1. 配置服务端: 设置 AUTOGLM_SERVER_URL 和 AUTOGLM_DEVICE_TOKEN\n"
                "2. 本地模式: 设置 PHONE_AGENT_API_KEY 环境变量"
            )

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        body = {
            "model": model,
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 4096),
        }

        resp = requests.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=body,
            timeout=120
        )

        if resp.status_code == 200:
            return resp.json()
        else:
            raise Exception(f"AI API 错误: HTTP {resp.status_code} - {resp.text}")

    def _local_ai_simple(self, instruction: str, screenshot_b64: str = None,
                         system_prompt: str = None) -> dict:
        """本地模式简化 AI 调用"""
        messages = []

        _system = system_prompt or (
            "你是一个手机自动化助手。根据用户的指令和当前屏幕截图，"
            "分析屏幕内容并给出下一步操作。请以 JSON 格式返回操作指令。"
        )
        messages.append({"role": "system", "content": _system})

        if screenshot_b64:
            messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": instruction},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{screenshot_b64}"
                        }
                    }
                ]
            })
        else:
            messages.append({"role": "user", "content": instruction})

        return self._local_ai_chat(messages, temperature=0.3, max_tokens=2048)

    # ==========================
    # 设备控制（本地）
    # ==========================

    def screenshot(self) -> Optional[Image.Image]:
        """
        截取屏幕

        Returns:
            PIL.Image 对象，失败返回 None
        """
        if self.mode == self.MODE_ACCESSIBILITY:
            return self._screenshot_accessibility()
        elif self.mode == self.MODE_LADB:
            return self._screenshot_ladb()
        else:
            logger.error("无可用的截图方式")
            return None

    def _screenshot_accessibility(self) -> Optional[Image.Image]:
        """通过无障碍服务截图"""
        try:
            response = requests.get(
                f"{self.helper_url}/screenshot",
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    # 解码 Base64 图片
                    image_data = base64.b64decode(data['image'])
                    image = Image.open(BytesIO(image_data))
                    logger.debug(f"截图成功 (无障碍): {image.size}")
                    return image

            logger.error(f"截图失败: HTTP {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"截图失败 (无障碍): {e}")
            return None

    def _screenshot_ladb(self) -> Optional[Image.Image]:
        """通过 LADB 截图"""
        try:
            # 截图到设备
            subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'screencap', '-p', '/sdcard/autoglm_screenshot.png'],
                check=True,
                timeout=5
            )

            # 拉取到本地
            local_path = '/tmp/autoglm_screenshot.png'
            subprocess.run(
                ['adb', '-s', self.adb_device, 'pull', '/sdcard/autoglm_screenshot.png', local_path],
                check=True,
                timeout=5
            )

            # 打开图片
            image = Image.open(local_path)
            logger.debug(f"截图成功 (LADB): {image.size}")

            # 清理临时文件
            subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'rm', '/sdcard/autoglm_screenshot.png'],
                timeout=3
            )

            return image

        except Exception as e:
            logger.error(f"截图失败 (LADB): {e}")
            return None

    def tap(self, x: int, y: int) -> bool:
        """
        执行点击操作

        Args:
            x: X 坐标
            y: Y 坐标

        Returns:
            是否成功
        """
        if self.mode == self.MODE_ACCESSIBILITY:
            return self._tap_accessibility(x, y)
        elif self.mode == self.MODE_LADB:
            return self._tap_ladb(x, y)
        else:
            logger.error("无可用的点击方式")
            return False

    def _tap_accessibility(self, x: int, y: int) -> bool:
        """通过无障碍服务点击"""
        try:
            response = requests.post(
                f"{self.helper_url}/tap",
                json={'x': x, 'y': y},
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                success = data.get('success', False)
                logger.debug(f"点击 ({x}, {y}): {success}")
                return success

            return False

        except Exception as e:
            logger.error(f"点击失败 (无障碍): {e}")
            return False

    def _tap_ladb(self, x: int, y: int) -> bool:
        """通过 LADB 点击"""
        try:
            result = subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'input', 'tap', str(x), str(y)],
                check=True,
                timeout=3
            )

            logger.debug(f"点击 ({x}, {y}): True")
            return True

        except Exception as e:
            logger.error(f"点击失败 (LADB): {e}")
            return False

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: int = 300) -> bool:
        """
        执行滑动操作

        Args:
            x1: 起点 X 坐标
            y1: 起点 Y 坐标
            x2: 终点 X 坐标
            y2: 终点 Y 坐标
            duration: 持续时间 (毫秒)

        Returns:
            是否成功
        """
        if self.mode == self.MODE_ACCESSIBILITY:
            return self._swipe_accessibility(x1, y1, x2, y2, duration)
        elif self.mode == self.MODE_LADB:
            return self._swipe_ladb(x1, y1, x2, y2, duration)
        else:
            logger.error("无可用的滑动方式")
            return False

    def _swipe_accessibility(self, x1: int, y1: int, x2: int, y2: int, duration: int) -> bool:
        """通过无障碍服务滑动"""
        try:
            response = requests.post(
                f"{self.helper_url}/swipe",
                json={'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2, 'duration': duration},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                success = data.get('success', False)
                logger.debug(f"滑动 ({x1},{y1}) -> ({x2},{y2}): {success}")
                return success

            return False

        except Exception as e:
            logger.error(f"滑动失败 (无障碍): {e}")
            return False

    def _swipe_ladb(self, x1: int, y1: int, x2: int, y2: int, duration: int) -> bool:
        """通过 LADB 滑动"""
        try:
            result = subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'input', 'swipe',
                 str(x1), str(y1), str(x2), str(y2), str(duration)],
                check=True,
                timeout=5
            )

            logger.debug(f"滑动 ({x1},{y1}) -> ({x2},{y2}): True")
            return True

        except Exception as e:
            logger.error(f"滑动失败 (LADB): {e}")
            return False

    def input_text(self, text: str) -> bool:
        """
        输入文字

        Args:
            text: 要输入的文字

        Returns:
            是否成功
        """
        if self.mode == self.MODE_ACCESSIBILITY:
            return self._input_accessibility(text)
        elif self.mode == self.MODE_LADB:
            return self._input_ladb(text)
        else:
            logger.error("无可用的输入方式")
            return False

    def _input_accessibility(self, text: str) -> bool:
        """通过无障碍服务输入"""
        try:
            response = requests.post(
                f"{self.helper_url}/input",
                json={'text': text},
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                success = data.get('success', False)
                logger.debug(f"输入文字: {success}")
                return success

            return False

        except Exception as e:
            logger.error(f"输入失败 (无障碍): {e}")
            return False

    def _input_ladb(self, text: str) -> bool:
        """通过 LADB 输入"""
        try:
            # ADB input text 不支持中文，需要使用其他方法
            # 这里简化处理，仅支持英文
            escaped_text = text.replace(' ', '%s')
            result = subprocess.run(
                ['adb', '-s', self.adb_device, 'shell', 'input', 'text', escaped_text],
                check=True,
                timeout=5
            )

            logger.debug(f"输入文字: True")
            return True

        except Exception as e:
            logger.error(f"输入失败 (LADB): {e}")
            return False


# 测试代码
if __name__ == '__main__':
    print("=" * 50)
    print("  PhoneController 测试 (v2.0)")
    print("=" * 50)

    try:
        controller = PhoneController()
        print(f"\n控制模式: {controller.get_mode()}")
        print(f"服务端模式: {controller.is_server_mode()}")
        print(f"模式信息: {json.dumps(controller.get_mode_info(), indent=2, ensure_ascii=False)}")

        # 测试截图
        print("\n--- 测试截图 ---")
        img = controller.screenshot()
        if img:
            print(f"截图成功: {img.size}")
        else:
            print("截图失败")

        # 测试点击
        print("\n--- 测试点击 ---")
        success = controller.tap(500, 500)
        print(f"点击结果: {success}")

        # 测试 AI 调用（如果服务端已配置）
        if controller.is_server_mode():
            print("\n--- 测试 AI 调用（服务端代理） ---")
            try:
                result = controller.ai_chat([
                    {"role": "user", "content": "你好，请简单回复以测试连接"}
                ], max_tokens=50)
                content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                print(f"AI 回复: {content}")
            except Exception as e:
                print(f"AI 调用失败: {e}")

            # 测试 API 使用统计
            usage = controller.api_client.get_usage()
            print(f"API 使用统计: {json.dumps(usage, indent=2)}")

    except Exception as e:
        print(f"错误: {e}")
