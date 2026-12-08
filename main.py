import asyncio
import threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

import discord
import functions


# =========================
# CONFIGURATION
# =========================
BASE_DIR = Path(__file__).resolve().parent
TOKEN_FILE = BASE_DIR / "botToken.txt"

try:
    token_lines = TOKEN_FILE.read_text(encoding="utf-8").splitlines()
    TOKEN = token_lines[0].strip() if token_lines else ""
except FileNotFoundError:
    raise SystemExit("Nie znaleziono botToken.txt. Umieść go obok main.py.")

if not TOKEN:
    raise SystemExit("botToken.txt jest pusty.")

intents = discord.Intents.default()
intents.guilds = True
intents.messages = True
intents.message_content = True

client = discord.Client(intents=intents)

loop = None
channels = {}
selected_channel = None
voice_client = None
connected_voice_channel_id = None


# =========================
# GUI
# =========================
root = tk.Tk()
root.title("Discord Bot Client")
root.geometry("1150x740")
root.minsize(850, 560)
root.configure(bg="#202225")

top = tk.Frame(root, bg="#2f3136")
top.pack(fill="x")

tk.Label(
    top, text="Discord Bot Client", bg="#2f3136", fg="white",
    font=("Arial", 17, "bold")
).pack(side="left", padx=15, pady=12)

status = tk.Label(top, text="Łączenie...", bg="#2f3136", fg="orange")
status.pack(side="right", padx=15)

main = tk.Frame(root, bg="#202225")
main.pack(fill="both", expand=True)

sidebar = tk.Frame(main, bg="#2f3136", width=300)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

tk.Label(
    sidebar, text="SERWERY, KANAŁY I DM", bg="#2f3136", fg="white",
    font=("Arial", 11, "bold")
).pack(pady=(12, 6))

channel_list = tk.Listbox(
    sidebar, bg="#36393f", fg="white", selectbackground="#5865f2",
    font=("Arial", 10), borderwidth=0, highlightthickness=0
)
channel_list.pack(fill="both", expand=True, padx=8, pady=5)

dm_frame = tk.Frame(sidebar, bg="#2f3136")
dm_frame.pack(fill="x", padx=8, pady=8)

tk.Label(
    dm_frame, text="OTWÓRZ DM / KANAŁ PO ID", bg="#2f3136", fg="white",
    font=("Arial", 10, "bold")
).pack(anchor="w")

dm_entry = tk.Entry(
    dm_frame, bg="#40444b", fg="white", insertbackground="white", relief="flat"
)
dm_entry.pack(fill="x", pady=5, ipady=7)

tk.Button(
    dm_frame, text="Otwórz użytkownika / kanał",
    command=lambda: open_conversation(), bg="#5865f2", fg="white",
    activebackground="#4752c4", activeforeground="white", relief="flat"
).pack(fill="x")

voice_frame = tk.Frame(sidebar, bg="#2f3136")
voice_frame.pack(fill="x", padx=8, pady=(0, 10))

tk.Label(
    voice_frame, text="KANAŁY GŁOSOWE", bg="#2f3136", fg="white",
    font=("Arial", 10, "bold")
).pack(anchor="w")

voice_status = tk.Label(
    voice_frame, text="Niepołączono", bg="#2f3136", fg="#b9bbbe"
)
voice_status.pack(anchor="w", pady=(2, 5))

voice_buttons = tk.Frame(voice_frame, bg="#2f3136")
voice_buttons.pack(fill="x")

tk.Button(
    voice_buttons, text="Dołącz", command=lambda: join_voice_channel(),
    bg="#3ba55c", fg="white", relief="flat"
).pack(side="left", fill="x", expand=True, padx=(0, 3))

tk.Button(
    voice_buttons, text="Rozłącz", command=lambda: leave_voice_channel(),
    bg="#ed4245", fg="white", relief="flat"
).pack(side="left", fill="x", expand=True, padx=(3, 0))

content = tk.Frame(main, bg="#36393f")
content.pack(side="right", fill="both", expand=True)

chat_title = tk.Label(
    content, text="Wybierz kanał lub DM", bg="#36393f", fg="white",
    font=("Arial", 14, "bold")
)
chat_title.pack(anchor="w", padx=15, pady=12)

chat = tk.Text(
    content, bg="#36393f", fg="white", font=("Arial", 10),
    wrap="word", state="disabled", borderwidth=0, highlightthickness=0
)
chat.pack(fill="both", expand=True, padx=12)

bottom = tk.Frame(content, bg="#2f3136")
bottom.pack(fill="x", pady=10, padx=10)

entry = tk.Entry(
    bottom, bg="#40444b", fg="white", insertbackground="white",
    font=("Arial", 11), borderwidth=0, relief="flat"
)
entry.pack(side="left", fill="x", expand=True, padx=5, ipady=10)


# =========================
# GUI HELPERS
# =========================
def add_message(text):
    chat.configure(state="normal")
    chat.insert("end", text + "\n")
    chat.see("end")
    chat.configure(state="disabled")


def clear_chat():
    chat.configure(state="normal")
    chat.delete("1.0", "end")
    chat.configure(state="disabled")


def show_error(title, error):
    root.after(0, lambda: messagebox.showerror(title, str(error)))


def submit(coroutine):
    if loop is None or not client.is_ready():
        coroutine.close()
        messagebox.showwarning("Discord", "Bot nie jest jeszcze gotowy.")
        return None
    return asyncio.run_coroutine_threadsafe(coroutine, loop)


async def load_history(channel):
    messages = await functions.get_messages(channel, limit=None)

    def display():
        if selected_channel is None or selected_channel.id != channel.id:
            return
        clear_chat()
        for msg in messages:
            add_message(functions.format_message(msg))

    root.after(0, display)


def channel_label(channel):
    if isinstance(channel, discord.TextChannel):
        return f"{channel.guild.name} / #{channel.name}"
    if isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
        return f"{channel.guild.name} / 🔊 {channel.name}"
    if isinstance(channel, discord.DMChannel):
        return f"DM / {channel.recipient} ({channel.id})"
    if isinstance(channel, discord.GroupChannel):
        return f"DM grupowe ({channel.id})"
    return f"Kanał {channel.id}"


def refresh_dm_list():
    for channel in client.private_channels:
        if isinstance(channel, discord.DMChannel) and channel.recipient:
            label = channel_label(channel)
            channels[label] = channel
            channel_list.insert("end", label)
        elif isinstance(channel, discord.GroupChannel):
            label = channel_label(channel)
            channels[label] = channel
            channel_list.insert("end", label)


def refresh_channels():
    channels.clear()
    channel_list.delete(0, "end")

    for guild in client.guilds:
        for channel in guild.text_channels:
            label = channel_label(channel)
            channels[label] = channel
            channel_list.insert("end", label)

        for channel in guild.voice_channels:
            label = channel_label(channel)
            channels[label] = channel
            channel_list.insert("end", label)

        for channel in guild.stage_channels:
            label = channel_label(channel)
            channels[label] = channel
            channel_list.insert("end", label)

    refresh_dm_list()


def on_channel_select(event=None):
    global selected_channel
    selection = channel_list.curselection()
    if not selection:
        return

    selected = channels.get(channel_list.get(selection[0]))
    if selected is None:
        return

    selected_channel = selected

    if isinstance(selected, discord.TextChannel):
        chat_title.config(text=f"#{selected.name} | {selected.guild.name}")
        clear_chat()
        submit(load_history(selected))
    elif isinstance(selected, discord.DMChannel):
        chat_title.config(text=f"DM: {selected.recipient}")
        clear_chat()
        submit(load_history(selected))
    elif isinstance(selected, discord.GroupChannel):
        chat_title.config(text="DM grupowe")
        clear_chat()
        submit(load_history(selected))
    elif isinstance(selected, (discord.VoiceChannel, discord.StageChannel)):
        chat_title.config(text=f"🔊 {selected.name} | {selected.guild.name}")
        clear_chat()
        add_message("To kanał głosowy.")
        add_message("Kliknij „Dołącz”, aby bot wszedł na ten kanał.")
        add_message("Bot może dołączyć do kanału, ale nie może używać mikrofonu jak zwykły użytkownik.")


# =========================
# OPEN DM OR CHANNEL BY ID
# =========================
def open_conversation():
    target_id = dm_entry.get().strip()
    if not target_id.isdigit():
        messagebox.showerror("Nieprawidłowe ID", "ID musi składać się wyłącznie z cyfr.")
        return

    numeric_id = int(target_id)

    async def resolve_target():
        target = None
        try:
            target = client.get_channel(numeric_id)
            if target is None:
                target = await client.fetch_channel(numeric_id)
        except (discord.NotFound, discord.Forbidden):
            target = None

        if not isinstance(target, (discord.TextChannel, discord.DMChannel, discord.GroupChannel)):
            user = await client.fetch_user(numeric_id)
            target = await user.create_dm()

        def update_gui():
            global selected_channel
            selected_channel = target
            chat_title.config(text=channel_label(target))
            clear_chat()
            label = channel_label(target)
            if label not in channels:
                channels[label] = target
                channel_list.insert("end", label)

        root.after(0, update_gui)
        await load_history(target)

    future = submit(resolve_target())
    if future:
        def done(f):
            try:
                f.result()
            except Exception as error:
                show_error("Nie udało się otworzyć rozmowy", error)
        future.add_done_callback(done)


# =========================
# TEXT AND EMOJI
# =========================
def send_text_message():
    if selected_channel is None or not isinstance(
        selected_channel, (discord.TextChannel, discord.DMChannel, discord.GroupChannel)
    ):
        messagebox.showwarning("Discord", "Wybierz kanał tekstowy lub DM.")
        return

    text = entry.get().strip()
    if not text:
        return

    channel = selected_channel
    entry.delete(0, "end")
    future = submit(functions.send_text(channel, text))
    if future:
        def done(f):
            try:
                message = f.result()
                root.after(0, lambda: add_message(functions.format_message(message)))
            except Exception as error:
                show_error("Nie udało się wysłać wiadomości", error)
        future.add_done_callback(done)


def open_emoji_picker():
    if selected_channel is None or not isinstance(
        selected_channel, (discord.TextChannel, discord.DMChannel, discord.GroupChannel)
    ):
        messagebox.showwarning("Emoji", "Najpierw wybierz kanał tekstowy lub DM.")
        return

    win = tk.Toplevel(root)
    win.title("Wybierz emoji")
    win.geometry("330x300")
    win.configure(bg="#2f3136")

    emojis = [
        "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣",
        "🙂", "😉", "😊", "😍", "🥰", "😘", "😎", "🤔",
        "🙄", "😭", "😡", "🤯", "🥳", "🤖", "👀", "👍",
        "👎", "👏", "🙏", "🔥", "❤️", "💀", "✨", "🎉",
        "💯", "⭐", "☑️", "❌", "🚀", "🎮", "🐱", "🍿"
    ]

    grid = tk.Frame(win, bg="#2f3136")
    grid.pack(fill="both", expand=True, padx=8, pady=8)

    def choose(emoji):
        current = entry.get()
        entry.insert("end", emoji)
        win.destroy()
        entry.focus_set()

    for i, emoji in enumerate(emojis):
        tk.Button(
            grid, text=emoji, font=("Segoe UI Emoji", 16), width=3,
            command=lambda e=emoji: choose(e),
            bg="#40444b", fg="white", relief="flat"
        ).grid(row=i // 6, column=i % 6, padx=2, pady=2)


# =========================
# VOICE CHANNELS
# =========================
def join_voice_channel():
    global voice_client, connected_voice_channel_id

    selected = selected_channel
    if not isinstance(selected, (discord.VoiceChannel, discord.StageChannel)):
        messagebox.showinfo("Kanał głosowy", "Najpierw wybierz kanał głosowy z listy po lewej.")
        return

    async def connect():
        global voice_client, connected_voice_channel_id
        existing = discord.utils.get(client.voice_clients, guild=selected.guild)
        if existing and existing.is_connected():
            if existing.channel.id == selected.id:
                return existing
            await existing.move_to(selected)
            voice_client = existing
        else:
            voice_client = await selected.connect()

        connected_voice_channel_id = selected.id
        root.after(0, lambda: voice_status.config(
            text=f"Połączono: {selected.guild.name} / {selected.name}", fg="#43b581"
        ))
        return voice_client

    future = submit(connect())
    if future:
        def done(f):
            try:
                f.result()
            except Exception as error:
                show_error(
                    "Nie udało się dołączyć do kanału",
                    f"{error}\n\nSprawdź, czy bot ma uprawnienia „Połącz” i czy zainstalowano obsługę voice."
                )
        future.add_done_callback(done)


def leave_voice_channel():
    async def disconnect():
        global voice_client, connected_voice_channel_id
        for vc in list(client.voice_clients):
            if vc.is_connected():
                await vc.disconnect(force=True)
        voice_client = None
        connected_voice_channel_id = None
        root.after(0, lambda: voice_status.config(text="Niepołączono", fg="#b9bbbe"))

    future = submit(disconnect())
    if future:
        def done(f):
            try:
                f.result()
            except Exception as error:
                show_error("Błąd rozłączania", error)
        future.add_done_callback(done)


# =========================
# DISCORD EVENTS
# =========================
@client.event
async def on_ready():
    global loop
    loop = asyncio.get_running_loop()
    bot_name = str(client.user)
    root.after(0, lambda: status.config(text=f"Połączono jako {bot_name}", fg="#43b581"))
    root.after(0, refresh_channels)


@client.event
async def on_message(message):
    current = selected_channel
    if current is not None and message.channel.id == current.id:
        root.after(0, lambda: add_message(functions.format_message(message)))


@client.event
async def on_guild_channel_create(channel):
    root.after(0, refresh_channels)


@client.event
async def on_guild_channel_delete(channel):
    root.after(0, refresh_channels)


# =========================
# BUTTONS AND STARTUP
# =========================
tk.Button(
    bottom, text="Wyślij", command=send_text_message,
    bg="#5865f2", fg="white", activebackground="#4752c4",
    activeforeground="white", relief="flat"
).pack(side="right", padx=3, ipadx=8, ipady=5)

tk.Button(
    bottom, text="😀 Emoji", command=open_emoji_picker,
    bg="#40444b", fg="white", activebackground="#36393f",
    activeforeground="white", relief="flat"
).pack(side="right", padx=3, ipadx=5, ipady=5)

channel_list.bind("<<ListboxSelect>>", on_channel_select)
entry.bind("<Return>", lambda event: send_text_message())
dm_entry.bind("<Return>", lambda event: open_conversation())


def run_bot():
    try:
        client.run(TOKEN)
    except discord.LoginFailure:
        root.after(0, lambda: status.config(text="Nieprawidłowy token", fg="red"))
        root.after(0, lambda: messagebox.showerror(
            "Discord", "Token bota jest nieprawidłowy. Sprawdź botToken.txt."
        ))
    except Exception as error:
        root.after(0, lambda: status.config(text="Błąd połączenia", fg="red"))
        show_error("Błąd Discord", error)


threading.Thread(target=run_bot, daemon=True).start()
root.mainloop()
