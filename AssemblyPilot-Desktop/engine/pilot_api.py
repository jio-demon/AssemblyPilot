import base64
import ctypes
import http.client
from ipaddress import ip_address, ip_network
import json
import socket
import threading
import time
from urllib.parse import urlsplit

from analysis import read, save


LAN_NETWORKS = tuple(ip_network(prefix) for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"))


def allows_http(host):
    if host == "localhost":
        return True
    try:
        address = ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or any(address in network for network in LAN_NETWORKS)


def protect(value, address, decrypt=False):
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("pointer", ctypes.c_void_p)]

    def blob(data):
        return Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data), ctypes.c_void_p))

    crypt = ctypes.windll.crypt32
    transform = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    result = Blob()
    if not transform(ctypes.byref(blob(value)), None, ctypes.byref(blob(address.encode())),
                     None, None, 1, ctypes.byref(result)):
        raise ValueError("Windows 凭据保护失败，请重新输入密钥")
    try:
        return ctypes.string_at(result.pointer, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.pointer))


def endpoint(address):
    address = address.strip().rstrip("/")
    parsed = urlsplit(address)
    if not parsed.hostname or parsed.scheme not in ("http", "https"):
        raise ValueError("请填写完整接口地址，例如 http://192.168.1.100:11434/v1")
    if (parsed.username is not None or "?" in address or "#" in address or
            "\\" in address or any(ord(char) <= 32 for char in address)):
        raise ValueError("接口地址不能包含凭据、查询串、片段或空白字符，请单独填写 API Key")
    if parsed.scheme == "http" and not allows_http(parsed.hostname):
        raise ValueError("HTTP 仅支持本机和局域网私有 IP，公网地址和其他域名请使用 HTTPS")
    if parsed.port == 0:
        raise ValueError("端口无效")
    if not parsed.path:
        address += "/v1"
    return address if address.endswith(("/chat/completions","/responses")) else address+"/chat/completions"


class Service:
    def __init__(self, root):
        self.file = root/"service.json"
        self.config = read(self.file) if self.file.is_file() else dict(address="https://api.openai.com/v1/chat/completions", model="")

    def public(self):
        return dict(address=self.config["address"], model=self.config["model"], configured=bool(self.config.get("secret")),
                    mode=self.config.get("mode","auto"))

    def configure(self, request):
        if request.get("clear"):
            self.file.unlink(missing_ok=True)
            self.__init__(self.file.parent)
            return
        config = self.settings(request)
        save(self.file, config)
        self.config = config

    def settings(self, request):
        address = endpoint(request["address"])
        model = request["model"].strip()
        key = request.get("key","").strip()
        mode = request.get("mode","auto")
        if not model or len(model)>200 or mode not in ("auto","text","tool"):
            raise ValueError("模型名称或返回格式无效")
        if key:
            if not key.isascii() or not key.isprintable() or len(key)>4096 or key in address or key in model:
                raise ValueError("请检查密钥格式，地址和模型名称中不能包含密钥")
            secret = base64.b64encode(protect(key.encode(), address)).decode()
        elif address == self.config["address"] and self.config.get("secret"):
            secret = self.config["secret"]
        else:
            raise ValueError("首次配置或更换地址需要输入该服务的 API Key")
        return dict(address=address, model=model, secret=secret, mode=mode)

    def ask(self, system, content, check, timeout=90):
        if not self.config.get("secret"):
            raise ValueError("请先在 AI 服务中配置地址、API Key 和模型")
        address = endpoint(self.config["address"])
        parsed = urlsplit(address)
        key = protect(base64.b64decode(self.config["secret"]), address, True).decode()
        responses = parsed.path.endswith("/responses")
        mode = self.config["mode"]
        payload = dict(model=self.config["model"])
        if responses:
            payload.update(instructions=system, input=content, store=False)
        else:
            payload.update(messages=[dict(role="system",content=system),dict(role="user",content=content)])
        if mode == "auto":
            if responses:
                payload["text"] = dict(format=dict(type="json_object"))
            else:
                payload["response_format"] = dict(type="json_object")
        if mode == "tool":
            if responses:
                raise ValueError("工具模式请使用 Chat Completions 地址")
            schema = dict(type="object", properties=dict(summary=dict(type="string"),patch=dict(type="object"),
                          parts=dict(type="array",items=dict(type="string")),openings=dict(type="object"),
                          changes=dict(type="array",items=dict(type="object"))), required=["summary"])
            payload.update(tools=[dict(type="function",function=dict(name="propose",parameters=schema))],
                           tool_choice=dict(type="function", function=dict(name="propose")))
        for attempt in range(2):
            check()
            body = json.dumps(payload,ensure_ascii=False,allow_nan=False).encode()
            if key.encode() in body:
                raise ValueError("请求中包含密钥，已阻止发送")
            if len(body)>4_000_000:
                raise ValueError("工程上下文过大，请减少附加资料")
            transport = http.client.HTTPSConnection if parsed.scheme=="https" else http.client.HTTPConnection
            connection = transport(parsed.hostname, parsed.port, timeout=timeout)
            result = {}
            done = threading.Event()

            def run():
                try:
                    connection.request("POST",parsed.path,body,{"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                    response = connection.getresponse()
                    result.update(status=response.status, raw=response.read(2_000_001))
                except TimeoutError:
                    result["error"] = "服务响应超时"
                except Exception:
                    result["error"] = "无法连接服务，请核对地址、网络和证书"
                finally:
                    connection.close()
                    done.set()

            deadline = time.monotonic()+timeout
            threading.Thread(target=run,daemon=True).start()
            try:
                while not done.wait(.08):
                    check()
                    if time.monotonic()>=deadline:
                        raise ValueError("服务响应超时")
            finally:
                if not done.is_set() and connection.sock:
                    try:
                        connection.sock.shutdown(socket.SHUT_RDWR)
                    except (OSError, AttributeError):
                        pass
            check()
            if "error" in result:
                raise ValueError(result["error"])
            status = result["status"]
            if status in (400,422) and mode=="auto" and not attempt and any(
                    field in result["raw"].lower() for field in (b"response_format",b"json_object",b"text.format")):
                payload.pop("response_format",None)
                payload.pop("text",None)
                continue
            if status!=200:
                raise ValueError(f"HTTP {status} · "+{401:"认证失败",403:"访问被拒绝",404:"模型或接口不存在",
                    429:"限流或额度不足",400:"模型或请求参数不兼容"}.get(status,"服务请求失败，未跟随重定向"))
            try:
                if len(result["raw"])>2_000_000:
                    raise ValueError
                reply = json.loads(result["raw"])
                if responses:
                    if reply.get("status","completed")!="completed":
                        raise ValueError
                    text = "".join(part["text"] for item in reply["output"] for part in item.get("content",[])
                                   if part["type"]=="output_text")
                else:
                    choice = reply["choices"][0]
                    message = choice["message"]
                    if choice.get("finish_reason") not in ("stop","tool_calls",None) or message.get("refusal"):
                        raise ValueError
                    if mode=="tool":
                        call, = message["tool_calls"]
                        if call["function"]["name"]!="propose":
                            raise ValueError
                        text = call["function"]["arguments"]
                    else:
                        text = message["content"]
                text = text.strip()
                if text.startswith("```"):
                    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                reply = json.loads(text)
                if not isinstance(reply,dict) or key in json.dumps(reply,ensure_ascii=False,allow_nan=False):
                    raise ValueError
                return reply, ("文本 JSON" if attempt or mode=="text" else "工具参数" if mode=="tool" else "JSON 对象")
            except (KeyError, ValueError, TypeError, IndexError, AttributeError):
                raise ValueError("模型未返回完整、安全的 JSON 对象，请检查模型能力或切换返回格式") from None
