import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
import os
import sys
import tkinter as tk
import threading
import time
from PIL import Image, ImageTk
import auto_save_monkey

def resource_path(relative_path):
    base_path = getattr(sys, '_MEIPASS', os.path.abspath("."))
    return os.path.join(base_path, relative_path)

class AnimatedToggleSwitch(tk.Canvas):
    def __init__(self, parent, command=None, width=180, height=70):
        super().__init__(parent, width=width, height=height, bg="#1e1e1e", highlightthickness=0)
        self.command = command
        self.width = width
        self.height = height
        self.is_on = False
        self.animating = False

        self.border_w = 3  # Thickness of the pitch-black (#000000) border
        self.pad = 6 + self.border_w
        self.knob_d = height - (self.pad * 2)
        self.min_x = self.pad
        self.max_x = width - self.knob_d - self.pad
        self.current_x = float(self.min_x)

        self.frame_delay_ms = 8
        self.duration_sec = 0.25

        self.color_stops = [
            (235, 35, 35),   # Red
            (255, 140, 0),   # Orange
            (240, 215, 0),   # Yellow
            (30, 185, 65)    # Green
        ]

        self.setup_canvas()
        self.bind("<Button-1>", self.on_click)

    def get_interpolated_color(self, progress):
        if progress <= 0.0:
            r, g, b = self.color_stops[0]
        elif progress >= 1.0:
            r, g, b = self.color_stops[-1]
        else:
            scaled = progress * (len(self.color_stops) - 1)
            idx = int(scaled)
            frac = scaled - idx
            c1 = self.color_stops[idx]
            c2 = self.color_stops[idx + 1]
            r = int(c1[0] + (c2[0] - c1[0]) * frac)
            g = int(c1[1] + (c2[1] - c1[1]) * frac)
            b = int(c1[2] + (c2[2] - c1[2]) * frac)
        return f"#{r:02x}{g:02x}{b:02x}"

    def draw_pill(self, x1, y1, x2, y2, color):
        """Draws a seamless capsule shape with no internal seams."""
        h = y2 - y1
        r = h / 2
        self.create_oval(x1, y1, x1 + h, y2, fill=color, outline="")
        self.create_oval(x2 - h, y1, x2, y2, fill=color, outline="")
        self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=color, outline="")

    def setup_canvas(self):
        b = self.border_w

        # 1. Outer pitch-black (#000000) border pill
        self.draw_pill(0, 0, self.width, self.height, "#000000")

        # 2. Inner dark gray (#3a3a3a) track pill
        self.draw_pill(b, b, self.width - b, self.height - b, "#3a3a3a")

        self.label_id = self.create_text(
            self.width * 0.66, self.height / 2,
            text="OFF", fill="#f0f0f0", font=("Arial", 18, "bold")
        )

        self.knob_id = self.create_oval(
            self.current_x, self.pad,
            self.current_x + self.knob_d, self.pad + self.knob_d,
            fill=self.get_interpolated_color(0.0), outline="#000000", width=2
        )

    def on_click(self, event=None):
        if self.animating:
            return
        self.is_on = not self.is_on
        self.animating = True
        self.start_time = time.perf_counter()
        self.start_x = self.current_x
        self.target_x = float(self.max_x if self.is_on else self.min_x)
        self.animate_step()
        if self.command:
            self.command(self.is_on)

    def animate_step(self):
        elapsed = time.perf_counter() - self.start_time
        t = min(elapsed / self.duration_sec, 1.0)
        eased_t = 1 - pow(1 - t, 3)

        new_x = self.start_x + (self.target_x - self.start_x) * eased_t
        dx = new_x - self.current_x
        self.current_x = new_x

        self.move(self.knob_id, dx, 0)

        track_progress = (self.current_x - self.min_x) / (self.max_x - self.min_x)
        self.itemconfig(self.knob_id, fill=self.get_interpolated_color(track_progress))

        if track_progress < 0.5:
            self.coords(self.label_id, self.width * 0.66, self.height / 2)
            self.itemconfig(self.label_id, text="OFF")
        else:
            self.coords(self.label_id, self.width * 0.34, self.height / 2)
            self.itemconfig(self.label_id, text="ON")

        if t < 1.0:
            self.after(self.frame_delay_ms, self.animate_step)
        else:
            self.animating = False

class MonkeyWindowsApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Monkey Windows")
        self.root.geometry("280x120")
        self.root.configure(bg="#1e1e1e")
        self.root.attributes('-topmost', True)
        self.root.resizable(False, False)

        ico_path = resource_path("monkey.ico")
        if os.path.exists(ico_path):
            img = Image.open(ico_path)
            self.app_icon = ImageTk.PhotoImage(img)
            self.root.iconphoto(True, self.app_icon)

        self.is_on = False

        self.switch = AnimatedToggleSwitch(self.root, command=self.on_toggle)
        self.switch.pack(expand=True)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.mainloop()

    def on_toggle(self, state):
        self.is_on = state
        if self.is_on:
            self.worker_thread = threading.Thread(
                target=auto_save_monkey.run_watcher,
                args=(lambda: self.is_on,),
                daemon=True
            )
            self.worker_thread.start()

    def on_close(self):
        self.is_on = False
        self.root.destroy()

if __name__ == "__main__":
    MonkeyWindowsApp()
