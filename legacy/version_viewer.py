#!/usr/bin/env python3
"""Read the repository's release snapshots in a Tk desktop window."""
import platform
from pathlib import Path


def read_snapshots(directory):
    rows = []
    for channel in ("stable", "mainline", "longterm"):
        try:
            version = (directory / f"{channel}.txt").read_text(encoding="utf-8").strip()
        except OSError:
            version = ""
        rows.append((channel, version or "无记录"))
    return rows


def main():
    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    window.title("Linux 内核版本快照")
    page = ttk.Frame(window, padding=16)
    page.grid(sticky="nsew")
    rows = read_snapshots(Path(__file__).resolve().parents[1] / "txt")
    for counter, (name, value) in enumerate([*rows, ("本机内核", platform.release())]):
        ttk.Label(page, text=name).grid(row=counter, column=0, padx=8, pady=4, sticky="w")
        ttk.Label(page, text=value).grid(row=counter, column=1, padx=8, pady=4, sticky="w")
    window.mainloop()


if __name__ == "__main__":
    main()
