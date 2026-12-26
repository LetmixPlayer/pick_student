import os
import sys
import ctypes
import random
import tkinter as tk
from tkinter import filedialog, messagebox


# ---------------- 配色 ----------------
BG = "#FFFFFF"
CARD = "#FFFFFF"
PRIMARY = "#2563EB"
PRIMARY_HOVER = "#1D4ED8"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#64748B"
BORDER = "#E2E8F0"


def enable_dpi_awareness():
    """必须在创建 tk.Tk() 之前调用"""
    if sys.platform != "win32":
        return
    try:
        # 1 = System DPI Aware，对 Tkinter 最稳
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_start_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def load_students(path):
    if not path or not os.path.exists(path):
        return [], "未找到名单文件"
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                names = [line.strip() for line in f if line.strip()]
            if names:
                return names, None
            return [], "文件是空的"
        except UnicodeDecodeError:
            continue
        except Exception as e:
            return [], f"读取失败：{e}"
    return [], "文件编码无法识别"


class StudentPickerApp:
    def __init__(self, root):
        self.root = root

        # ---- DPI 缩放 ----
        self.dpi = root.winfo_fpixels("1i")
        if self.dpi <= 0:
            self.dpi = 96.0
        self.scale = max(1.0, self.dpi / 96.0)
        root.tk.call("tk", "scaling", self.dpi / 72.0)

        self.students = []
        self.remaining = []
        self.drawn = []
        self.current_path = None
        self.is_drawing = False
        self._anim_count = 0
        self._anim_target = None

        root.title("课堂随机点名")
        root.geometry(f"{self.S(560)}x{self.S(640)}")
        root.minsize(self.S(520), self.S(600))
        root.configure(bg=BG)
        root.resizable(False, False)

        self.build_ui()
        self.auto_load()

        root.bind("<space>", lambda e: self.start_draw())
        root.bind("<Return>", lambda e: self.start_draw())
        root.bind("<r>", lambda e: self.reset())
        root.bind("<R>", lambda e: self.reset())

    def S(self, px):
        """按 DPI 缩放像素值"""
        return int(round(px * self.scale))

    # ---------------- UI ----------------
    def build_ui(self):
        S = self.S

        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=S(20), pady=(S(16), S(8)))

        tk.Label(
            header, text="课堂随机点名",
            font=("Microsoft YaHei UI", 18, "bold"),
            bg=BG, fg=TEXT_DARK
        ).pack(side="left")

        self.file_btn = tk.Button(
            header, text="选择名单",
            font=("Microsoft YaHei UI", 9),
            bg="#E2E8F0", fg="#334155",
            activebackground="#CBD5E1", activeforeground="#334155",
            relief="flat", bd=0,
            padx=S(12), pady=S(6),
            cursor="hand2", command=self.choose_file
        )
        self.file_btn.pack(side="right")

        self.reload_btn = tk.Button(
            header, text="重新加载",
            font=("Microsoft YaHei UI", 9),
            bg="#E2E8F0", fg="#334155",
            activebackground="#CBD5E1", activeforeground="#334155",
            relief="flat", bd=0,
            padx=S(12), pady=S(6),
            cursor="hand2", command=self.auto_load
        )
        self.reload_btn.pack(side="right", padx=(0, S(8)))

        card = tk.Frame(
            self.root, bg=CARD,
            highlightbackground=BORDER, highlightthickness=1
        )
        card.pack(fill="both", expand=True, padx=S(20), pady=(S(8), S(12)))

        top_bar = tk.Frame(card, bg=CARD)
        top_bar.pack(fill="x", padx=S(24), pady=(S(18), 0))

        self.badge_var = tk.StringVar(value="未加载名单")
        self.badge = tk.Label(
            top_bar, textvariable=self.badge_var,
            font=("Microsoft YaHei UI", 9),
            bg="#EFF6FF", fg=PRIMARY,
            padx=S(10), pady=S(4)
        )
        self.badge.pack(side="left")

        self.progress_var = tk.StringVar(value="0 / 0")
        tk.Label(
            top_bar, textvariable=self.progress_var,
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=CARD, fg=TEXT_MUTED
        ).pack(side="right")

        display = tk.Frame(card, bg=CARD)
        display.pack(fill="both", expand=True, padx=S(24), pady=(S(10), S(10)))

        self.result_var = tk.StringVar(value="准备就绪")
        self.result_label = tk.Label(
            display, textvariable=self.result_var,
            font=("Microsoft YaHei UI", 44, "bold"),
            bg=CARD, fg=TEXT_DARK,
            wraplength=S(460), justify="center"
        )
        self.result_label.pack(expand=True)

        self.bar_h = max(6, S(8))
        self.progress_canvas = tk.Canvas(
            card, height=self.bar_h, bg="#E2E8F0",
            highlightthickness=0, bd=0
        )
        self.progress_canvas.pack(fill="x", padx=S(24), pady=(0, S(16)))
        self.progress_bar = self.progress_canvas.create_rectangle(
            0, 0, 0, self.bar_h, fill=PRIMARY, width=0
        )

        controls = tk.Frame(card, bg=CARD)
        controls.pack(fill="x", padx=S(24), pady=(0, S(18)))

        self.draw_btn = tk.Button(
            controls, text="抽 一 个  (空格)",
            font=("Microsoft YaHei UI", 13, "bold"),
            bg=PRIMARY, fg="white",
            activebackground=PRIMARY_HOVER, activeforeground="white",
            relief="flat", bd=0,
            padx=S(26), pady=S(12),
            cursor="hand2", command=self.start_draw
        )
        self.draw_btn.pack(side="left", fill="x", expand=True)
        self.draw_btn.bind("<Enter>", lambda e: self._btn_hover(True))
        self.draw_btn.bind("<Leave>", lambda e: self._btn_hover(False))

        self.no_repeat_var = tk.BooleanVar(value=True)
        self.chk = tk.Checkbutton(
            controls, text="不重复", variable=self.no_repeat_var,
            font=("Microsoft YaHei UI", 10),
            bg=CARD, fg=TEXT_DARK,
            activebackground=CARD, selectcolor=CARD,
            cursor="hand2", command=self.update_progress
        )
        self.chk.pack(side="left", padx=(S(14), S(8)))

        self.reset_btn = tk.Button(
            controls, text="重置",
            font=("Microsoft YaHei UI", 10),
            bg="#E2E8F0", fg="#334155",
            activebackground="#CBD5E1", activeforeground="#334155",
            relief="flat", bd=0,
            padx=S(16), pady=S(11),
            cursor="hand2", command=self.reset
        )
        self.reset_btn.pack(side="left")

        history_frame = tk.Frame(self.root, bg=BG)
        history_frame.pack(fill="x", padx=S(20), pady=(0, S(16)))

        head = tk.Frame(history_frame, bg=BG)
        head.pack(fill="x")
        tk.Label(
            head, text="已抽记录",
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=BG, fg=TEXT_DARK
        ).pack(side="left")

        self.history_count_var = tk.StringVar(value="0 人")
        tk.Label(
            head, textvariable=self.history_count_var,
            font=("Microsoft YaHei UI", 9),
            bg=BG, fg=TEXT_MUTED
        ).pack(side="right")

        self.history_box = tk.Text(
            history_frame, height=4,
            font=("Microsoft YaHei UI", 10),
            bg=CARD, fg=TEXT_DARK,
            relief="flat", bd=0,
            highlightbackground=BORDER, highlightthickness=1,
            padx=S(10), pady=S(8), wrap="word",
            state="disabled"
        )
        self.history_box.pack(fill="x", pady=(S(6), 0))

        tk.Label(
            self.root,
            text="快捷键：空格/回车 抽一个 · R 重置",
            font=("Microsoft YaHei UI", 8),
            bg=BG, fg=TEXT_MUTED
        ).pack(side="bottom", pady=(0, S(8)))

    def _btn_hover(self, enter):
        if self.is_drawing or not self.students:
            return
        self.draw_btn.configure(bg=PRIMARY_HOVER if enter else PRIMARY)

    # ---------------- 数据加载 ----------------
    def auto_load(self):
        candidates = [
            os.path.join(get_start_dir(), "students.txt"),
            os.path.join(os.getcwd(), "students.txt"),
        ]
        for p in candidates:
            if os.path.exists(p):
                self.load_file(p)
                return
        self.badge_var.set("未找到 students.txt")
        self.result_var.set("请选择名单")
        self.result_label.configure(fg=TEXT_MUTED)
        self.update_progress()

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="选择学生名单",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
        )
        if path:
            self.load_file(path)

    def load_file(self, path):
        names, err = load_students(path)
        if err:
            messagebox.showwarning("加载失败", err)
            return
        self.current_path = path
        self.students = names
        self.remaining = names.copy()
        self.drawn = []
        self.result_var.set("准备就绪")
        self.result_label.configure(fg=TEXT_DARK)
        self.badge_var.set(f"已加载 {len(names)} 人")
        self.update_history()
        self.update_progress()

    # ---------------- 抽取 ----------------
    def start_draw(self):
        if self.is_drawing:
            return
        if not self.students:
            messagebox.showinfo("提示", "还没加载名单，请先选择 students.txt")
            return

        pool = self.remaining if self.no_repeat_var.get() else self.students
        if not pool:
            messagebox.showinfo("提示", "所有人都抽过了，点“重置”重新开始")
            return

        self.is_drawing = True
        self.draw_btn.configure(state="disabled", bg="#93C5FD")
        self._anim_target = random.choice(pool)
        self._anim_count = 50
        self._animate()

    def _animate(self):
        if self._anim_count > 0:
            pool = self.remaining if self.no_repeat_var.get() else self.students
            if not pool:
                pool = self.students
            self.result_var.set(random.choice(pool))
            self.result_label.configure(fg="#60A5FA")
            self._anim_count -= 1
            self.root.after(30, self._animate)
        else:
            name = self._anim_target
            self.result_var.set(name)
            self.result_label.configure(fg=PRIMARY)
            if self.no_repeat_var.get():
                try:
                    self.remaining.remove(name)
                except ValueError:
                    pass
            self.drawn.append(name)
            self.update_history()
            self.update_progress()
            self.is_drawing = False
            self.draw_btn.configure(
                state="normal",
                bg=PRIMARY if self.students else "#93C5FD"
            )

    def reset(self):
        if self.is_drawing:
            return
        self.remaining = self.students.copy()
        self.drawn = []
        self.result_var.set("准备就绪")
        self.result_label.configure(fg=TEXT_DARK)
        self.update_history()
        self.update_progress()

    # ---------------- 刷新 ----------------
    def update_progress(self):
        total = len(self.students)
        left = len(self.remaining) if self.no_repeat_var.get() else total
        self.progress_var.set(
            f"剩余 {left} / {total}" if self.no_repeat_var.get() else f"共 {total} 人"
        )

        self.progress_canvas.update_idletasks()
        width = self.progress_canvas.winfo_width()
        if total > 0 and self.no_repeat_var.get():
            ratio = (total - left) / total
        else:
            ratio = 0
        self.progress_canvas.coords(
            self.progress_bar, 0, 0, width * ratio, self.bar_h
        )

    def update_history(self):
        self.history_box.configure(state="normal")
        self.history_box.delete("1.0", tk.END)
        if self.drawn:
            self.history_box.insert(tk.END, "  ".join(self.drawn))
        else:
            self.history_box.insert(tk.END, "暂无记录")
        self.history_box.configure(state="disabled")
        self.history_count_var.set(f"{len(self.drawn)} 人")


if __name__ == "__main__":
    enable_dpi_awareness()
    root = tk.Tk()
    app = StudentPickerApp(root)
    root.mainloop()