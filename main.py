"""
AI Study Assistant - Windows Demo
全局快捷键呼出悬浮菜单 → 截图+白板标注 → 对话框 → API调用 → 返回回答
"""

import sys
import os
import threading
import base64
import json
from datetime import datetime

import requests
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtCore import Qt, QPoint, QRect, QBuffer, QIODevice, pyqtSignal
from PyQt5.QtGui import QPixmap, QImage, QPainter, QPen, QColor, QBrush, QScreen, QGuiApplication
import mss
import keyboard


# ============== 配置区 ==============
# 支持通过环境变量覆盖，避免把密钥硬编码进源码 / 提交到 Git。
API_KEY = os.environ.get("AISA_API_KEY", "your-api-key-here")
API_ENDPOINT = os.environ.get(
    "AISA_API_ENDPOINT", "https://openrouter.ai/api/v1/chat/completions"
)
MODEL = os.environ.get("AISA_MODEL", "anthropic/claude-3.5-sonnet")
# ====================================


def qimage_to_base64_png(img: QImage) -> str:
    """将 QImage 编码为 base64 PNG 字符串。

    QImage.save 只接受文件名或 QIODevice，不能直接写入 io.BytesIO，
    因此这里使用 QBuffer 在内存中完成编码。
    """
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    img.save(buffer, "PNG")
    return base64.b64encode(bytes(buffer.data())).decode()


class OverlayWindow(QtWidgets.QWidget):
    """透明悬浮层 - 支持截图+画板"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint | 
            Qt.WindowStaysOnTopHint | 
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        
        # 全屏覆盖
        screen = QGuiApplication.primaryScreen()
        rect = screen.geometry()
        self.setGeometry(rect)
        
        # 截图
        self.screenshot = None
        self.annotated_screenshot = None
        
        # 画板模式
        self.drawing_mode = False
        self.brush_color = QColor(255, 80, 80, 220)  # 红色半透明
        self.brush_size = 4
        self.pixmap = None
        self.last_point = QPoint()
        self.circles = []  # 存储圆形标注 (center, radius)
        
        # 问答历史
        self.chat_history = []  # [(role, content), ...]
        
        self.capture_screenshot()
        
    def capture_screenshot(self):
        """截取当前屏幕"""
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            img = sct.grab(monitor)
            img_bytes = img.bgra
            img_stride = monitor["width"] * 4
            self.screenshot = QImage(
                img_bytes, monitor["width"], monitor["height"],
                img_stride, QImage.Format_RGB32
            ).copy()
            self.pixmap = QPixmap.fromImage(self.screenshot)
    
    def enter_draw_mode(self):
        """进入画板模式"""
        self.drawing_mode = True
        self.circles = []
        self.update()
    
    def mousePressEvent(self, event):
        if self.drawing_mode and event.button() == Qt.LeftButton:
            self.last_point = event.pos()
            self.current_circle_start = event.pos()
    
    def mouseMoveEvent(self, event):
        if self.drawing_mode and event.buttons() & Qt.LeftButton:
            self.current_circle_end = event.pos()
            self.update()  # 重绘预览圆
    
    def mouseReleaseEvent(self, event):
        if self.drawing_mode and event.button() == Qt.LeftButton:
            # 固定圆形标注
            center = (self.current_circle_start + self.current_circle_end) / 2
            radius = int((self.current_circle_end - self.current_circle_start).manhattanLength() / 2)
            if radius > 5:
                self.circles.append((center, radius))
            self.current_circle_end = None
            self.update()
    
    def paintEvent(self, event):
        """绘制画面"""
        if not self.pixmap:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 先绘制截图
        if self.screenshot:
            # 缩放适应窗口
            img = self.screenshot.scaled(
                self.width(), self.height(),
                Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            x = (self.width() - img.width()) // 2
            y = (self.height() - img.height()) // 2
            painter.drawImage(x, y, img)
        
        # 再叠加半透明遮罩，压暗背景，突出标注与对话框
        painter.setOpacity(0.45)
        painter.fillRect(self.rect(), QBrush(QColor(0, 0, 0)))
        painter.setOpacity(1.0)
        
        # 绘制已确认的圆形
        painter.setPen(QPen(self.brush_color, self.brush_size))
        for center, radius in self.circles:
            painter.drawEllipse(center, radius, radius)
        
        # 绘制预览圆
        if hasattr(self, 'current_circle_start') and hasattr(self, 'current_circle_end') and self.current_circle_end:
            center = (self.current_circle_start + self.current_circle_end) / 2
            radius = int((self.current_circle_end - self.current_circle_start).manhattanLength() / 2)
            if radius > 5:
                painter.drawEllipse(center, radius, radius)
    
    def get_annotated_image(self) -> QImage:
        """获取带标注的截图"""
        img = self.screenshot.copy()
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(255, 80, 80, 255), 4))
        for center, radius in self.circles:
            painter.drawEllipse(center, radius, radius)
        painter.end()
        return img


class ChatDialog(QtWidgets.QWidget):
    """问答对话框"""

    # API 在后台线程调用，通过信号把结果投递回主线程更新 UI，
    # 避免在非 GUI 线程创建/挂载 QWidget（Qt 不允许）。
    _response_ready = pyqtSignal(bool, str)

    def __init__(self, overlay: OverlayWindow, parent=None):
        super().__init__(parent)
        self.overlay = overlay
        self._thinking_label = None
        self._response_ready.connect(self._on_response)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("""
            background-color: rgba(30, 30, 40, 240);
            border-radius: 12px;
            border: 1px solid rgba(100, 100, 120, 0.5);
        """)
        
        # 固定宽度
        self.setFixedWidth(400)
        screen_h = QGuiApplication.primaryScreen().geometry().height()
        self.setFixedHeight(int(screen_h * 0.6))
        
        self.init_ui()
        
    def init_ui(self):
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        
        # 标题栏
        title_bar = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("AI 问答助手")
        title.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        title_bar.addWidget(title)
        title_bar.addStretch()
        
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet("""
            background: rgba(255,80,80,180);
            color: white;
            border: none;
            border-radius: 12px;
            font-size: 16px;
        """)
        close_btn.clicked.connect(self.hide)
        title_bar.addWidget(close_btn)
        layout.addLayout(title_bar)
        
        # 对话区域
        self.chat_area = QtWidgets.QScrollArea()
        self.chat_area.setWidgetResizable(True)
        self.chat_area.setStyleSheet("background: transparent; border: none;")
        self.chat_content = QtWidgets.QWidget()
        self.chat_layout = QtWidgets.QVBoxLayout(self.chat_content)
        self.chat_layout.setAlignment(Qt.AlignTop)
        self.chat_area.setWidget(self.chat_content)
        layout.addWidget(self.chat_area)
        
        # 输入区
        input_layout = QtWidgets.QHBoxLayout()
        
        self.input_box = QtWidgets.QLineEdit()
        self.input_box.setPlaceholderText("输入你的问题，或直接说话...")
        self.input_box.setStyleSheet("""
            background: rgba(60, 60, 80, 200);
            color: white;
            border: 1px solid rgba(100, 100, 120, 0.5);
            border-radius: 8px;
            padding: 8px 12px;
            font-size: 13px;
        """)
        self.input_box.returnPressed.connect(self.send_question)
        input_layout.addWidget(self.input_box)
        
        send_btn = QtWidgets.QPushButton("发送")
        send_btn.setFixedWidth(60)
        send_btn.setStyleSheet("""
            background: rgba(80, 140, 255, 200);
            color: white;
            border: none;
            border-radius: 8px;
            padding: 8px;
            font-size: 13px;
        """)
        send_btn.clicked.connect(self.send_question)
        input_layout.addWidget(send_btn)
        
        layout.addLayout(input_layout)
        self.setLayout(layout)
        
        # 位置：屏幕右侧
        screen = QGuiApplication.primaryScreen().geometry()
        self.move(screen.width() - self.width() - 20, 50)
    
    def add_message(self, role: str, content: str):
        """添加消息到对话区域"""
        msg_box = QtWidgets.QLabel()
        msg_box.setWordWrap(True)
        msg_box.setTextFormat(Qt.PlainText)
        
        if role == "user":
            msg_box.setStyleSheet("""
                background: rgba(80, 140, 255, 200);
                color: white;
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 13px;
            """)
            align = Qt.AlignRight
        else:
            msg_box.setStyleSheet("""
                background: rgba(60, 60, 80, 200);
                color: white;
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 13px;
            """)
            align = Qt.AlignLeft
        
        msg_box.setText(content)
        self.chat_layout.addWidget(msg_box)
        self.chat_layout.setAlignment(msg_box, align)
        self.chat_area.verticalScrollBar().setValue(
            self.chat_area.verticalScrollBar().maximum()
        )
        return msg_box
        
    def send_question(self):
        question = self.input_box.text().strip()
        if not question:
            return
        
        self.add_message("user", question)
        self.input_box.clear()
        
        # 获取带标注的截图
        annotated_img = self.overlay.get_annotated_image()
        img_base64 = qimage_to_base64_png(annotated_img)
        
        # 构造多模态消息：图片 + 文字
        user_msg = {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                },
                {
                    "type": "text",
                    "text": question
                }
            ]
        }
        
        # 添加到历史
        self.overlay.chat_history.append(user_msg)
        
        # 主线程里先显示占位气泡，再启动后台线程请求 API
        self._thinking_label = self.add_message("assistant", "思考中...")
        threading.Thread(target=self._call_api, args=(question,), daemon=True).start()
    
    def _call_api(self, question: str):
        """后台调用API（仅做网络请求，UI 更新通过信号回到主线程）"""
        messages = [
            {"role": "system", "content": """你是一个智能学习助手。用户会在屏幕截图上用红色圆圈标注出自己有疑问的地方。
请仔细看图，理解标注区域的内容，然后回答用户的问题。
回答要清晰、有条理，如果涉及代码请标注语言。
如果不确定答案，可以说明，但尽量给出有用的解释。"""}
        ]
        messages.extend(self.overlay.chat_history)
        
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": MODEL,
            "messages": messages,
            "max_tokens": 1500
        }
        
        try:
            response = requests.post(
                API_ENDPOINT,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                answer = result["choices"][0]["message"]["content"]
                self._response_ready.emit(True, answer)
            else:
                self._response_ready.emit(
                    False, f"API错误: {response.status_code}\n{response.text[:200]}"
                )
        except Exception as e:
            self._response_ready.emit(False, f"请求失败: {str(e)}")
    
    def _on_response(self, ok: bool, text: str):
        """主线程槽：移除占位气泡并渲染最终回答"""
        if self._thinking_label is not None:
            self.chat_layout.removeWidget(self._thinking_label)
            self._thinking_label.deleteLater()
            self._thinking_label = None
        
        if ok:
            self.overlay.chat_history.append({"role": "assistant", "content": text})
        self.add_message("assistant", text)


class MenuWindow(QtWidgets.QWidget):
    """悬浮菜单"""
    
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.overlay = None
        self.chat_dialog = None
        self.setWindowFlags(
            Qt.FramelessWindowHint | 
            Qt.WindowStaysOnTopHint | 
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 固定大小悬浮球
        self.setFixedSize(60, 60)
        
        # 圆角按钮样式
        self.setStyleSheet("""
            background: rgba(80, 140, 255, 220);
            border-radius: 30px;
            border: 2px solid rgba(255, 255, 255, 100);
        """)
        
        screen = QGuiApplication.primaryScreen().geometry()
        self.move(screen.width() - 90, screen.height() // 2 - 30)
        
        self.is_expanded = False
        
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.toggle_menu()
        elif event.button() == Qt.RightButton:
            self.hide()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(80, 140, 255, 220)))
        painter.drawEllipse(self.rect())
        
        # 绘制图标
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        painter.setFont(QtGui.QFont("Arial", 20))
        painter.drawText(self.rect(), Qt.AlignCenter, "?" if not self.is_expanded else "×")
    
    def toggle_menu(self):
        if self.is_expanded:
            self.hide_expanded()
        else:
            self.show_expanded()
        self.is_expanded = not self.is_expanded
        self.update()
    
    def show_expanded(self):
        if self.overlay:
            self.overlay.close()
        
        self.overlay = OverlayWindow()
        self.overlay.show()
        
        # 显示聊天对话框
        if self.chat_dialog is None:
            self.chat_dialog = ChatDialog(self.overlay)
        self.chat_dialog.show()
    
    def hide_expanded(self):
        if self.overlay:
            self.overlay.close()
            self.overlay = None
        if self.chat_dialog:
            self.chat_dialog.hide()


def setup_global_hotkey(app, menu: MenuWindow):
    """设置全局快捷键"""
    
    def show_menu():
        menu.show()
        menu.activateWindow()
    
    # Ctrl+Shift+A 呼出菜单
    keyboard.add_hotkey('ctrl+shift+a', show_menu)
    
    # Ctrl+Shift+D 进入画板模式
    def enter_draw():
        if menu.overlay:
            menu.overlay.enter_draw_mode()
    
    keyboard.add_hotkey('ctrl+shift+d', enter_draw)
    
    # Escape 退出画板/隐藏
    def escape_handler():
        if menu.overlay and menu.overlay.drawing_mode:
            menu.overlay.drawing_mode = False
        elif menu.overlay:
            menu.hide_expanded()
            menu.is_expanded = False
            menu.update()
    
    keyboard.add_hotkey('escape', escape_handler)


def main():
    app = QtWidgets.QApplication(sys.argv)
    
    # 隐藏任务栏图标
    app.setQuitOnLastWindowClosed(False)
    
    menu = MenuWindow(app)
    menu.show()
    
    # 设置全局快捷键（在无 root / 无输入设备的环境下降级为仅悬浮球）
    hotkeys_ok = True
    try:
        setup_global_hotkey(app, menu)
    except Exception as e:
        hotkeys_ok = False
        print(f"[warn] 全局快捷键不可用: {e}")
        print("[warn] 仍可通过点击悬浮球使用截图/标注/问答功能。")
    
    print("=" * 50)
    print("AI Study Assistant 已启动")
    if hotkeys_ok:
        print("快捷键:")
        print("  Ctrl+Shift+A  - 呼出悬浮菜单")
        print("  Ctrl+Shift+D  - 进入画板模式(圈注问题)")
        print("  Escape        - 退出画板/隐藏")
    print("=" * 50)
    print("请确保已配置 API_KEY 和 API_ENDPOINT")
    print()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
