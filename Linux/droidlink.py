
import tkinter as tk
from tkinter import filedialog, messagebox
import subprocess
import threading
import time
import os
import shlex
from datetime import datetime

PACKAGE = "com.example.myapplicatiodroidlink"
REQUEST_ACTION = PACKAGE + ".REQUEST_CONNECT"

BG = "#0b1020"
PANEL = "#151e30"
PANEL2 = "#1c2940"
BLUE = "#168cff"
CYAN = "#22baff"
GREEN = "#39dc79"
RED = "#ff555f"
WHITE = "#edf3ff"
MUTED = "#9eafca"

scrcpy_process = None
busy = False
transfer_busy = False


def adb(*args, timeout=10):
    return subprocess.run(
        ["adb", *args],
        capture_output=True,
        text=True,
        timeout=timeout
    )


def log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")

    def update():
        events.config(state="normal")
        events.insert("end", f"{timestamp}  {message}\n")
        events.see("end")
        events.config(state="disabled")

    root.after(0, update)


def set_status(text, color=CYAN):
    root.after(0, lambda: status_label.config(text=text, fg=color))


def get_device():
    result = adb("devices")

    for line in result.stdout.strip().splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            return parts[0]

    return None


def refresh_device():
    def worker():
        try:
            device = get_device()

            if device:
                result = adb(
                    "-s", device,
                    "shell", "getprop", "ro.product.model"
                )
                model = result.stdout.strip() or "Telefon Android"

                root.after(0, lambda: device_label.config(text=model))
                root.after(
                    0,
                    lambda: usb_label.config(
                        text="USB: POŁĄCZONO", fg=GREEN
                    )
                )
                log("Wykryto telefon: " + model)
            else:
                root.after(
                    0,
                    lambda: device_label.config(
                        text="Nie wykryto telefonu"
                    )
                )
                root.after(
                    0,
                    lambda: usb_label.config(text="USB: BRAK", fg=RED)
                )
                log("Nie wykryto telefonu")

        except Exception as error:
            log("Błąd: " + str(error))

    threading.Thread(target=worker, daemon=True).start()


def connect():
    global busy

    if busy:
        return

    busy = True
    connect_button.config(state="disabled")

    threading.Thread(
        target=connection_worker,
        daemon=True
    ).start()


def connection_worker():
    global busy, scrcpy_process

    try:
        device = get_device()

        if not device:
            set_status("Nie wykryto telefonu", RED)
            log("Brak telefonu USB")
            return

        model_result = adb(
            "-s", device,
            "shell", "getprop", "ro.product.model"
        )
        model = model_result.stdout.strip() or "Telefon Android"

        log("Wykryto: " + model)
        set_status("Wysyłam prośbę o zgodę...", CYAN)

        adb(
            "-s", device,
            "shell", "run-as", PACKAGE,
            "rm", "-f", "files/response.txt"
        )

        result = adb(
            "-s", device,
            "shell", "am", "start",
            "-n", PACKAGE + "/.MainActivity",
            "-a", REQUEST_ACTION
        )

        if result.returncode != 0:
            set_status("Błąd wysyłania prośby", RED)
            log("Nie udało się otworzyć aplikacji Android")
            return

        log("Wysłano prośbę o zgodę")
        set_status("Czekam na decyzję telefonu...", CYAN)

        for _ in range(60):
            result = adb(
                "-s", device,
                "shell", "run-as", PACKAGE,
                "cat", "files/response.txt"
            )

            response = result.stdout.strip()

            if response == "YES":
                if get_device() != device:
                    set_status("Telefon odłączony", RED)
                    return

                log("Zgoda udzielona")
                set_status("Uruchamiam scrcpy...", GREEN)

                scrcpy_process = subprocess.Popen([
                    "scrcpy",
                    "-s", device,
                    "--mouse=uhid",
                    "--keyboard=uhid"
                ])

                set_status("TELEFON POŁĄCZONY", GREEN)
                log("Sterowanie myszką i klawiaturą aktywne")

                scrcpy_process.wait()

                scrcpy_process = None
                set_status("Połączenie zakończone", MUTED)
                log("Zamknięto scrcpy")
                return

            if response == "NO":
                set_status("Połączenie odrzucone", RED)
                log("Użytkownik odmówił połączenia")
                return

            time.sleep(1)

        set_status("Brak odpowiedzi — anulowano", RED)
        log("Upłynął czas oczekiwania")

    except Exception as error:
        set_status("Wystąpił błąd", RED)
        log("Błąd: " + str(error))

    finally:
        busy = False
        root.after(
            0,
            lambda: connect_button.config(state="normal")
        )


def disconnect():
    global scrcpy_process

    if scrcpy_process and scrcpy_process.poll() is None:
        scrcpy_process.terminate()
        scrcpy_process = None
        set_status("Rozłączono", MUTED)
        log("Użytkownik rozłączył telefon")
    else:
        set_status("Brak aktywnego połączenia", MUTED)


# -----------------------------------
# WYBÓR PLIKU LUB FOLDERU NA TELEFONIE
# -----------------------------------

def remote_picker(mode):
    device = get_device()

    if not device:
        messagebox.showerror("DroidLink", "Nie wykryto telefonu.")
        return None

    current_path = "/sdcard"
    selected_path = {"value": None}

    window = tk.Toplevel(root)
    window.title("Przeglądaj telefon")
    window.geometry("520x470")
    window.configure(bg=BG)
    window.transient(root)
    window.grab_set()

    tk.Label(
        window,
        text="Wybierz folder na telefonie" if mode == "folder"
        else "Wybierz plik z telefonu",
        bg=BG,
        fg=WHITE,
        font=("Arial", 15, "bold")
    ).pack(pady=(15, 5))

    path_label = tk.Label(
        window,
        text=current_path,
        bg=BG,
        fg=CYAN,
        font=("Arial", 10)
    )
    path_label.pack(pady=5)

    listing = tk.Listbox(
        window,
        bg=PANEL,
        fg=WHITE,
        selectbackground=BLUE,
        font=("Arial", 11),
        relief="flat"
    )
    listing.pack(fill="both", expand=True, padx=15, pady=10)

    entries = []

    def load_directory():
        nonlocal current_path

        path_label.config(text=current_path)
        listing.delete(0, "end")
        entries.clear()

        try:
            command = (
                "ls -1Ap -- " + shlex.quote(current_path)
            )

            result = adb(
                "-s", device,
                "shell", command
            )

            if result.returncode != 0:
                messagebox.showerror(
                    "Błąd",
                    result.stderr or "Nie można odczytać folderu."
                )
                return

            if current_path != "/":
                entries.append(("..", "folder"))
                listing.insert("end", "📁  ..")

            folders = []
            files = []

            for name in result.stdout.splitlines():
                if not name or name in (".", ".."):
                    continue

                if name.endswith("/"):
                    folders.append(name[:-1])
                else:
                    files.append(name)

            for name in sorted(folders, key=str.lower):
                entries.append((name, "folder"))
                listing.insert("end", "📁  " + name)

            for name in sorted(files, key=str.lower):
                entries.append((name, "file"))
                listing.insert("end", "📄  " + name)

        except Exception as error:
            messagebox.showerror("Błąd", str(error))

    def get_selected():
        selection = listing.curselection()

        if not selection:
            return None

        return entries[selection[0]]

    def double_click(event):
        nonlocal current_path

        item = get_selected()

        if not item:
            return

        name, kind = item

        if name == "..":
            current_path = os.path.dirname(current_path.rstrip("/")) or "/"
            load_directory()

        elif kind == "folder":
            current_path = current_path.rstrip("/") + "/" + name
            load_directory()

        elif mode == "file":
            selected_path["value"] = current_path.rstrip("/") + "/" + name
            window.destroy()

    def choose():
        item = get_selected()

        if mode == "folder":
            selected_path["value"] = current_path
            window.destroy()

        elif item:
            name, kind = item

            if kind == "file":
                selected_path["value"] = current_path.rstrip("/") + "/" + name
                window.destroy()
            else:
                messagebox.showinfo(
                    "DroidLink",
                    "Otwórz folder dwukrotnym kliknięciem."
                )
        else:
            messagebox.showinfo(
                "DroidLink",
                "Najpierw zaznacz plik."
            )

    listing.bind("<Double-Button-1>", double_click)

    bottom = tk.Frame(window, bg=BG)
    bottom.pack(fill="x", padx=15, pady=(0, 15))

    tk.Button(
        bottom,
        text="Wybierz",
        command=choose,
        bg=BLUE,
        fg="white",
        relief="flat",
        font=("Arial", 11, "bold"),
        pady=9
    ).pack(side="left", fill="x", expand=True, padx=(0, 5))

    tk.Button(
        bottom,
        text="Anuluj",
        command=window.destroy,
        bg=PANEL2,
        fg=WHITE,
        relief="flat",
        font=("Arial", 11, "bold"),
        pady=9
    ).pack(side="left", fill="x", expand=True, padx=(5, 0))

    load_directory()
    root.wait_window(window)

    return selected_path["value"]


# -----------------------------------
# PRZESYŁANIE PLIKÓW
# -----------------------------------

def transfer_finished(message, success):
    global transfer_busy

    transfer_busy = False

    transfer_buttons.config(state="normal")

    if success:
        log(message)
        set_status("Przesyłanie zakończone", GREEN)
        messagebox.showinfo("DroidLink", message)
    else:
        log(message)
        set_status("Błąd przesyłania", RED)
        messagebox.showerror("DroidLink", message)


def start_transfer(command, success_message):
    global transfer_busy

    if transfer_busy:
        return

    device = get_device()

    if not device:
        messagebox.showerror(
            "DroidLink",
            "Najpierw podłącz telefon przez USB."
        )
        return

    transfer_busy = True
    transfer_buttons.config(state="disabled")
    set_status("Przesyłam plik...", CYAN)
    log("Rozpoczęto przesyłanie pliku")

    def worker():
        try:
            result = subprocess.run(
                ["adb", "-s", device] + command,
                capture_output=True,
                text=True
            )

            if result.returncode == 0:
                root.after(
                    0,
                    lambda: transfer_finished(
                        success_message, True
                    )
                )
            else:
                error = result.stderr.strip() or result.stdout.strip()
                root.after(
                    0,
                    lambda: transfer_finished(
                        "Nie udało się przesłać pliku: " + error,
                        False
                    )
                )

        except Exception as error:
            root.after(
                0,
                lambda: transfer_finished(
                    "Błąd: " + str(error), False
                )
            )

    threading.Thread(target=worker, daemon=True).start()


def send_file():
    local_file = filedialog.askopenfilename(
        title="Wybierz plik z komputera"
    )

    if not local_file:
        return

    remote_folder = remote_picker("folder")

    if not remote_folder:
        return

    remote_file = remote_folder.rstrip("/") + "/" + os.path.basename(local_file)

    start_transfer(
        ["push", local_file, remote_file],
        "Plik wysłany na telefon:\n" + os.path.basename(local_file)
    )


def receive_file():
    remote_file = remote_picker("file")

    if not remote_file:
        return

    local_folder = filedialog.askdirectory(
        title="Wybierz folder na komputerze"
    )

    if not local_folder:
        return

    start_transfer(
        ["pull", remote_file, local_folder],
        "Plik pobrany na komputer:\n" + os.path.basename(remote_file)
    )


# -----------------------------------
# INTERFEJS
# -----------------------------------

root = tk.Tk()
root.title("DroidLink")
root.geometry("850x700")
root.minsize(750, 620)
root.configure(bg=BG)

header = tk.Frame(root, bg=PANEL, height=75)
header.pack(fill="x")
header.pack_propagate(False)

tk.Label(
    header,
    text="🤖  DroidLink",
    bg=PANEL,
    fg=WHITE,
    font=("Arial", 23, "bold")
).pack(side="left", padx=25, pady=15)

tk.Label(
    header,
    text="STEROWANIE TELEFONEM PRZEZ USB",
    bg=PANEL,
    fg=CYAN,
    font=("Arial", 9, "bold")
).pack(side="right", padx=25)

content = tk.Frame(root, bg=BG)
content.pack(fill="both", expand=True, padx=22, pady=20)

status_panel = tk.Frame(content, bg=PANEL)
status_panel.pack(fill="x", pady=(0, 15))

tk.Label(
    status_panel,
    text="STATUS POŁĄCZENIA",
    bg=PANEL,
    fg=MUTED,
    font=("Arial", 10, "bold")
).pack(anchor="w", padx=20, pady=(15, 5))

status_label = tk.Label(
    status_panel,
    text="DroidLink gotowy",
    bg=PANEL,
    fg=GREEN,
    font=("Arial", 19, "bold")
)
status_label.pack(anchor="w", padx=20, pady=(0, 17))

device_panel = tk.Frame(content, bg=PANEL)
device_panel.pack(fill="x", pady=(0, 15))

tk.Label(
    device_panel,
    text="URZĄDZENIE",
    bg=PANEL,
    fg=MUTED,
    font=("Arial", 10, "bold")
).pack(anchor="w", padx=20, pady=(15, 5))

device_label = tk.Label(
    device_panel,
    text="Nie wykryto telefonu",
    bg=PANEL,
    fg=WHITE,
    font=("Arial", 16, "bold")
)
device_label.pack(anchor="w", padx=20, pady=5)

usb_label = tk.Label(
    device_panel,
    text="USB: SPRAWDZANIE",
    bg=PANEL,
    fg=CYAN,
    font=("Arial", 10, "bold")
)
usb_label.pack(anchor="w", padx=20, pady=(3, 15))

buttons = tk.Frame(content, bg=BG)
buttons.pack(fill="x", pady=10)

connect_button = tk.Button(
    buttons,
    text="POŁĄCZ",
    command=connect,
    bg=BLUE,
    fg="white",
    font=("Arial", 13, "bold"),
    relief="flat",
    cursor="hand2",
    pady=13
)
connect_button.pack(side="left", fill="x", expand=True, padx=(0, 7))

tk.Button(
    buttons,
    text="ROZŁĄCZ",
    command=disconnect,
    bg=PANEL2,
    fg=WHITE,
    font=("Arial", 13, "bold"),
    relief="flat",
    cursor="hand2",
    pady=13
).pack(side="left", fill="x", expand=True, padx=7)

tk.Button(
    buttons,
    text="ODŚWIEŻ",
    command=refresh_device,
    bg=PANEL2,
    fg=CYAN,
    font=("Arial", 11, "bold"),
    relief="flat",
    cursor="hand2",
    pady=13
).pack(side="left", fill="x", expand=True, padx=(7, 0))


# PANEL PRZESYŁANIA

transfer_panel = tk.Frame(content, bg=PANEL, padx=15, pady=12)
transfer_panel.pack(fill="x", pady=10)

tk.Label(
    transfer_panel,
    text="PRZESYŁANIE PLIKÓW",
    bg=PANEL,
    fg=CYAN,
    font=("Arial", 11, "bold")
).pack(anchor="w", pady=(0, 10))

transfer_buttons = tk.Frame(transfer_panel, bg=PANEL)
transfer_buttons.pack(fill="x")

tk.Button(
    transfer_buttons,
    text="📤  WYŚLIJ NA TELEFON",
    command=send_file,
    bg=BLUE,
    fg="white",
    font=("Arial", 11, "bold"),
    relief="flat",
    cursor="hand2",
    pady=12
).pack(side="left", fill="x", expand=True, padx=(0, 5))

tk.Button(
    transfer_buttons,
    text="📥  POBIERZ Z TELEFONU",
    command=receive_file,
    bg=PANEL2,
    fg=CYAN,
    font=("Arial", 11, "bold"),
    relief="flat",
    cursor="hand2",
    pady=12
).pack(side="left", fill="x", expand=True, padx=(5, 0))


info = tk.Frame(content, bg=PANEL, padx=15, pady=12)
info.pack(fill="x", pady=12)

tk.Label(
    info,
    text="✓ ADB — komunikacja USB\n"
         "✓ scrcpy — obraz telefonu\n"
         "✓ Mysz i klawiatura — sterowanie\n"
         "✓ Zgoda użytkownika — TAK / NIE\n"
         "✓ Przesyłanie plików — komputer ↔ telefon",
    bg=PANEL,
    fg=GREEN,
    justify="left",
    font=("Arial", 10)
).pack(anchor="w")

log_panel = tk.Frame(content, bg=PANEL)
log_panel.pack(fill="both", expand=True, pady=(5, 0))

tk.Label(
    log_panel,
    text="DZIENNIK ZDARZEŃ",
    bg=PANEL,
    fg=CYAN,
    font=("Arial", 10, "bold")
).pack(anchor="w", padx=15, pady=10)

events = tk.Text(
    log_panel,
    bg="#080d18",
    fg=WHITE,
    insertbackground=WHITE,
    font=("Monospace", 9),
    height=6,
    relief="flat",
    wrap="word",
    padx=12,
    pady=10,
    state="disabled"
)
events.pack(fill="both", expand=True, padx=10, pady=(0, 10))

log("Uruchomiono DroidLink")
log("Gotowy do połączenia przez USB")

refresh_device()
root.mainloop()

