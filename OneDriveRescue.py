# -*- coding: utf-8 -*-
"""
OneDrive Rescue - conservative local inventory and pinning helper.
Windows 10/11, Python 3.9+. Uses only the standard library.
It does NOT unlink accounts, delete files, edit OneDrive settings, or disable sync.
"""
import os
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

APP_TITLE = "OneDrive Rescue"
# Windows FILE_ATTRIBUTE_RECALL_ON_OPEN / FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
RECALL_FLAGS = 0x00040000 | 0x00400000
FILE_ATTRIBUTE_DIRECTORY = 0x10

def default_roots():
    candidates = []
    user = Path.home()
    for p in (user / "OneDrive", user / "OneDrive - Personal"):
        if p.exists() and p.is_dir():
            candidates.append(p)
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "OneDrive"
    # The executable folder is not the synced data folder; do not scan it.
    return list(dict.fromkeys(candidates))

def is_cloud_placeholder(path: Path) -> bool:
    try:
        attrs = path.stat(follow_symlinks=False).st_file_attributes
        return bool(attrs & RECALL_FLAGS)
    except (OSError, AttributeError):
        return False

def scan_tree(root: Path, progress=None):
    placeholders = []
    total_bytes = 0
    count = 0
    for current, dirs, files in os.walk(root, followlinks=False):
        # Skip reparse-point directories to avoid traversing junctions.
        kept = []
        for name in dirs:
            p = Path(current) / name
            try:
                if not (p.stat(follow_symlinks=False).st_file_attributes & 0x400):
                    kept.append(name)
            except OSError:
                continue
        dirs[:] = kept
        for name in files:
            p = Path(current) / name
            count += 1
            if is_cloud_placeholder(p):
                try:
                    size = p.stat(follow_symlinks=False).st_size
                except OSError:
                    size = 0
                total_bytes += size
                placeholders.append((p, size))
        if progress and count % 250 == 0:
            progress(count, len(placeholders), total_bytes)
    return placeholders, count, total_bytes

def human(n):
    units = ("B", "KB", "MB", "GB", "TB")
    value = float(n)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}"
        value /= 1024

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("760x510")
        self.minsize(680, 450)
        self.root = None
        self.placeholders = []
        self.busy = False
        self._ui()
        roots = default_roots()
        if roots:
            self.root = roots[0]
            self.path_var.set(str(self.root))
        self._refresh_disk()

    def _ui(self):
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="OneDrive Rescue", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(outer, text="بررسی امن فایل‌ها و نگه‌داشتن نسخه محلی؛ بدون حذف یا قطع اتصال حساب",
                  font=("Segoe UI", 10)).pack(anchor="w", pady=(2, 12))
        row = ttk.Frame(outer)
        row.pack(fill="x")
        self.path_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="انتخاب پوشه", command=self.choose).pack(side="left", padx=(8, 0))
        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=10)
        self.scan_btn = ttk.Button(buttons, text="۱) بررسی فایل‌ها", command=self.scan)
        self.scan_btn.pack(side="left")
        self.pin_btn = ttk.Button(buttons, text="۲) دریافت فایل‌ها و نگه‌داشتن محلی", command=self.pin)
        self.pin_btn.pack(side="left", padx=8)
        self.disk_btn = ttk.Button(buttons, text="تازه‌سازی فضای دیسک", command=self._refresh_disk)
        self.disk_btn.pack(side="left")
        self.status = tk.StringVar(value="ابتدا پوشه OneDrive را انتخاب و بررسی کنید.")
        ttk.Label(outer, textvariable=self.status, wraplength=700).pack(anchor="w", pady=6)
        self.summary = tk.StringVar(value="هنوز اسکن انجام نشده است.")
        ttk.Label(outer, textvariable=self.summary, justify="left").pack(anchor="w", pady=4)
        self.log = tk.Text(outer, height=13, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, pady=(8, 8))
        ttk.Label(outer, text="نکته: دریافت فایل‌های فقط‌آنلاین به اینترنت و فضای دیسک کافی نیاز دارد. "
                  "این ابزار همگام‌سازی را قطع نمی‌کند و هیچ فایلی را حذف نمی‌کند.",
                  foreground="#8a4b08", wraplength=700).pack(anchor="w")

    def write(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def choose(self):
        p = filedialog.askdirectory(title="پوشه داده OneDrive را انتخاب کنید")
        if p:
            self.root = Path(p)
            self.path_var.set(p)
            self.placeholders = []
            self.summary.set("مسیر تغییر کرد؛ دوباره اسکن کنید.")

    def _refresh_disk(self):
        p = self.root or Path.home()
        try:
            usage = shutil.disk_usage(p if p.exists() else Path.home())
            self.status.set(f"فضای خالی درایو انتخاب‌شده: {human(usage.free)}")
        except OSError:
            self.status.set("فضای دیسک قابل خواندن نبود.")

    def scan(self):
        if self.busy:
            return
        raw = self.path_var.get().strip().strip('"')
        if not raw or not Path(raw).is_dir():
            messagebox.showwarning(APP_TITLE, "یک پوشه معتبر OneDrive انتخاب کنید.")
            return
        self.root = Path(raw)
        self.busy = True
        self.scan_btn.configure(state="disabled")
        self.status.set("در حال بررسی؛ ممکن است برای پوشه‌های بزرگ کمی طول بکشد...")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self):
        try:
            items, count, total = scan_tree(self.root)
            self.placeholders = items
            self.after(0, lambda: self._scan_done(items, count, total))
        except Exception as e:
            self.after(0, lambda: self._error(str(e)))

    def _scan_done(self, items, count, total):
        self.busy = False
        self.scan_btn.configure(state="normal")
        free = shutil.disk_usage(self.root).free
        self.summary.set(
            f"فایل‌های بررسی‌شده: {count:,}\n"
            f"فایل‌های دارای ویژگی دریافت از فضای ابری: {len(items):,}\n"
            f"حجم منطقی این فایل‌ها: {human(total)}\n"
            f"فضای خالی درایو: {human(free)}\n"
            f"برآورد اولیه: {'فضا ظاهراً کافی است' if total <= free else 'فضا کافی نیست؛ دریافت کامل را شروع نکنید'}"
        )
        self.status.set("بررسی تمام شد. عدد حجم ممکن است برای بعضی placeholderها دقیق نباشد.")
        self.write(f"اسکن: {self.root} | placeholderها: {len(items)} | حجم منطقی: {human(total)}")
        self._refresh_disk()

    def pin(self):
        if self.busy:
            return
        if not self.root or not self.root.is_dir():
            messagebox.showwarning(APP_TITLE, "ابتدا پوشه OneDrive را انتخاب و اسکن کنید.")
            return
        if not self.placeholders:
            messagebox.showinfo(APP_TITLE, "ابتدا اسکن کنید؛ فایل نیازمند دریافت شناسایی نشده است.")
            return
        total = sum(size for _, size in self.placeholders)
        free = shutil.disk_usage(self.root).free
        if total > free:
            messagebox.showerror(APP_TITLE,
                f"فضای خالی کافی نیست.\nحجم منطقی موردنیاز: {human(total)}\nفضای خالی: {human(free)}\n"
                "برای جلوگیری از پرشدن دیسک، عملیات شروع نشد.")
            return
        ok = messagebox.askyesno(APP_TITLE,
            f"قرار است برای {len(self.placeholders):,} فایل درخواست نگه‌داری محلی ثبت شود.\n"
            f"حجم منطقی: {human(total)}\n\n"
            "OneDrive باید در حال اجرا و متصل به اینترنت باشد. ممکن است مصرف اینترنت و زمان زیادی لازم باشد.\n"
            "ادامه می‌دهید؟")
        if not ok:
            return
        self.busy = True
        self.pin_btn.configure(state="disabled")
        self.status.set("در حال ثبت درخواست نگه‌داری محلی برای فایل‌ها...")
        threading.Thread(target=self._pin_worker, daemon=True).start()

    def _pin_worker(self):
        done = 0
        failed = []
        for path, _ in self.placeholders:
            try:
                result = subprocess.run(
                    ["attrib", "+P", "-U", str(path)],
                    capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )
                if result.returncode != 0:
                    failed.append((path, (result.stderr or result.stdout or "attrib failed").strip()))
            except Exception as e:
                failed.append((path, str(e)))
            done += 1
            if done % 25 == 0:
                self.after(0, lambda d=done: self.status.set(f"ثبت درخواست: {d:,} از {len(self.placeholders):,}"))
        self.after(0, lambda: self._pin_done(done, failed))

    def _pin_done(self, done, failed):
        self.busy = False
        self.pin_btn.configure(state="normal")
        self.status.set(f"درخواست‌ها تمام شد: {done-len(failed):,} موفق، {len(failed):,} ناموفق. دریافت واقعی ممکن است ادامه داشته باشد.")
        self.write(f"درخواست نگه‌داری محلی ثبت شد؛ خطاها: {len(failed)}")
        for path, err in failed[:20]:
            self.write(f"خطا: {path} — {err}")
        messagebox.showinfo(APP_TITLE,
            "درخواست نگه‌داری محلی ثبت شد.\nاین به معنی پایان دانلود نیست. OneDrive را باز و آنلاین نگه دارید؛ "
            "بعداً دوباره اسکن کنید و وضعیت فایل‌ها را در Explorer بررسی کنید.")

    def _error(self, msg):
        self.busy = False
        self.scan_btn.configure(state="normal")
        self.pin_btn.configure(state="normal")
        self.status.set("خطا در عملیات.")
        messagebox.showerror(APP_TITLE, msg)

if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("This utility is for Windows only.")
    App().mainloop()
