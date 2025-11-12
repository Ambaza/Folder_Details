"""
Folder Lister Desktop App (Tkinter)

Features:
- Select a folder and display its full tree (subfolders + files)
- Filter by file extensions (comma-separated, e.g. .py, .txt)
- Show file size and modification time
- Export results to CSV or JSON
- Copy flat file list to clipboard

Requirements: Python 3.8+ (no external packages)
Run: python folder_lister.py
"""

import os
import sys
import csv
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime


def format_size(n):
    # human-readable file size
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024.0:
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} PB"


class FolderListerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Folder Lister")
        self.geometry("900x600")

        self.selected_folder = None
        self.file_exts = []  # normalized exts like ['.py', '.txt']
        self.include_hidden = tk.BooleanVar(value=False)

        self._build_ui()

    def _build_ui(self):
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", padx=6, pady=6)

        btn_browse = ttk.Button(toolbar, text="Select folder", command=self.select_folder)
        btn_browse.pack(side="left")

        ttk.Label(toolbar, text="  Filter ext(s):").pack(side="left")
        self.ext_entry = ttk.Entry(toolbar, width=25)
        self.ext_entry.pack(side="left")
        self.ext_entry.insert(0, ".py,.txt")

        btn_apply = ttk.Button(toolbar, text="Apply filter & List", command=self.refresh)
        btn_apply.pack(side="left", padx=(6, 0))

        ttk.Checkbutton(toolbar, text="Include hidden files/folders", variable=self.include_hidden).pack(side="left", padx=8)

        btn_export_csv = ttk.Button(toolbar, text="Export CSV", command=self.export_csv)
        btn_export_csv.pack(side="right")

        btn_export_json = ttk.Button(toolbar, text="Export JSON", command=self.export_json)
        btn_export_json.pack(side="right", padx=(0, 6))

        btn_copy = ttk.Button(toolbar, text="Copy flat list", command=self.copy_flat_list)
        btn_copy.pack(side="right", padx=(0, 6))

        # Treeview
        columns = ("type", "size", "modified", "fullpath")
        self.tree = ttk.Treeview(self, columns=columns, show="tree headings")
        self.tree.heading("#0", text="Name", anchor="w")
        self.tree.heading("type", text="Type")
        self.tree.heading("size", text="Size")
        self.tree.heading("modified", text="Modified")
        # hide fullpath column (for internal use)
        self.tree.column("fullpath", width=0, stretch=False)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscroll=vsb.set, xscroll=hsb.set)

        self.tree.pack(fill="both", expand=True, side="left")
        vsb.pack(fill="y", side="left")
        hsb.pack(fill="x", side="bottom")

        # status bar
        self.status = ttk.Label(self, text="No folder selected.")
        self.status.pack(fill="x", side="bottom")

        # bind double click to open file location
        self.tree.bind("<Double-1>", self.on_double_click)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.selected_folder = Path(folder)
            self.status.config(text=f"Selected: {self.selected_folder}")
            self.refresh()

    def parse_exts(self):
        raw = self.ext_entry.get().strip()
        if not raw:
            return []
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        exts = []
        for p in parts:
            if not p.startswith("."):
                p = "." + p
            exts.append(p.lower())
        return exts

    def refresh(self):
        if not self.selected_folder:
            messagebox.showinfo("No folder", "Please select a folder first.")
            return
        self.file_exts = self.parse_exts()
        include_hidden = self.include_hidden.get()

        # clear tree
        for i in self.tree.get_children(""):
            self.tree.delete(i)

        # build tree nodes using os.walk
        root_id = self.tree.insert("", "end", text=self.selected_folder.name, values=("folder", "", "", str(self.selected_folder)))
        id_map = {str(self.selected_folder): root_id}

        total_files = 0
        total_dirs = 1

        for dirpath, dirnames, filenames in os.walk(self.selected_folder):
            # optionally skip hidden directories
            if not include_hidden:
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]
                filenames = [f for f in filenames if not f.startswith(".")]

            parent_path = str(Path(dirpath))
            parent_id = id_map.get(parent_path)
            if parent_id is None:
                # create missing parent chain
                parent_rel = Path(dirpath).relative_to(self.selected_folder)
                cur_parent = self.selected_folder
                cur_id = root_id
                for part in parent_rel.parts:
                    cur_parent = cur_parent / part
                    cur_parent_str = str(cur_parent)
                    if cur_parent_str not in id_map:
                        nid = self.tree.insert(cur_id, "end", text=part, values=("folder", "", "", cur_parent_str))
                        id_map[cur_parent_str] = nid
                        cur_id = nid
                    else:
                        cur_id = id_map[cur_parent_str]
                parent_id = cur_id

            # add subdirectories
            for d in dirnames:
                full = str(Path(dirpath) / d)
                if full not in id_map:
                    nid = self.tree.insert(parent_id, "end", text=d, values=("folder", "", "", full))
                    id_map[full] = nid
                    total_dirs += 1

            # add files (apply extension filter if provided)
            for f in filenames:
                if self.file_exts:
                    if Path(f).suffix.lower() not in self.file_exts:
                        continue
                full = Path(dirpath) / f
                try:
                    st = full.stat()
                    size = format_size(st.st_size)
                    mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    size = ""
                    mtime = ""
                self.tree.insert(parent_id, "end", text=f, values=("file", size, mtime, str(full)))
                total_files += 1

        self.status.config(text=f"Listed {total_dirs} folders and {total_files} files (filtered by extensions: {', '.join(self.file_exts) or 'none'})")

    def get_flat_file_list(self):
        # collect fullpaths for all file nodes in tree
        files = []
        for node in self.tree.get_children(""):
            files.extend(self._collect_files_recursive(node))
        return files

    def _collect_files_recursive(self, node):
        results = []
        for child in self.tree.get_children(node):
            vals = self.tree.item(child, "values")
            if not vals:
                continue
            typ = vals[0]
            if typ == "file":
                results.append({
                    "name": self.tree.item(child, "text"),
                    "fullpath": vals[3],
                    "size": vals[1],
                    "modified": vals[2],
                })
            elif typ == "folder":
                # recurse
                results.extend(self._collect_files_recursive(child))
        return results

    def export_csv(self):
        if not self.selected_folder:
            messagebox.showinfo("No folder", "Please select a folder first.")
            return
        files = self.get_flat_file_list()
        if not files:
            messagebox.showinfo("Nothing to export", "No files matched the filter.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=["name", "fullpath", "size", "modified"])
                writer.writeheader()
                for row in files:
                    writer.writerow(row)
            messagebox.showinfo("Exported", f"Exported {len(files)} files to {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def export_json(self):
        if not self.selected_folder:
            messagebox.showinfo("No folder", "Please select a folder first.")
            return
        files = self.get_flat_file_list()
        if not files:
            messagebox.showinfo("Nothing to export", "No files matched the filter.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding='utf-8') as f:
                json.dump(files, f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Exported", f"Exported {len(files)} files to {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def copy_flat_list(self):
        files = self.get_flat_file_list()
        if not files:
            messagebox.showinfo("Nothing to copy", "No files matched the filter.")
            return
        lines = [r['fullpath'] for r in files]
        text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", f"Copied {len(lines)} file paths to clipboard.")

    def on_double_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        vals = self.tree.item(item, "values")
        if not vals:
            return
        if vals[0] == "file":
            path = vals[3]
            # attempt to open file location in file explorer
            try:
                if sys.platform.startswith('win'):
                    os.startfile(os.path.dirname(path))
                elif sys.platform.startswith('darwin'):
                    os.system(f'open "{os.path.dirname(path)}"')
                else:
                    os.system(f'xdg-open "{os.path.dirname(path)}"')
            except Exception:
                pass


if __name__ == "__main__":
    app = FolderListerApp()
    app.mainloop()
