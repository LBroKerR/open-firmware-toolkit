import re
import tkinter as tk

ANSI_RE = re.compile(r"\x1b\[((?:\d|;)+)m")

class AnsiText(tk.Text):
    def __init__(self, master, bg: str, fg: str, muted: str, **kwargs):
        super().__init__(
            master,
            wrap="word",
            bg=bg,
            fg=fg,
            insertbackground=fg,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1f2937",
            highlightcolor="#1f2937",
            **kwargs
        )

        self._fg = fg
        self._muted = muted

        self.tag_configure("c_white", foreground=fg)
        self.tag_configure("c_gray", foreground=muted)
        self.tag_configure("c_red", foreground="#f7768e")
        self.tag_configure("c_green", foreground="#9ece6a")
        self.tag_configure("c_yellow", foreground="#e0af68")
        self.tag_configure("c_blue", foreground="#7aa2f7")
        self.tag_configure("c_magenta", foreground="#bb9af7")
        self.tag_configure("c_cyan", foreground="#7dcfff")

    def append_ansi(self, text: str):
        idx = 0
        current_tag = "c_white"

        for m in ANSI_RE.finditer(text):
            start, end = m.span()
            if start > idx:
                self.insert("end", text[idx:start], (current_tag,))

            for c in m.group(1).split(";"):
                try:
                    n = int(c)
                except ValueError:
                    continue

                if n == 0:
                    current_tag = "c_white"
                elif n in (30, 90):
                    current_tag = "c_gray"
                elif n in (31, 91):
                    current_tag = "c_red"
                elif n in (32, 92):
                    current_tag = "c_green"
                elif n in (33, 93):
                    current_tag = "c_yellow"
                elif n in (34, 94):
                    current_tag = "c_blue"
                elif n in (35, 95):
                    current_tag = "c_magenta"
                elif n in (36, 96):
                    current_tag = "c_cyan"
                elif n in (37, 97):
                    current_tag = "c_white"

            idx = end

        if idx < len(text):
            self.insert("end", text[idx:], (current_tag,))

        self.see("end")