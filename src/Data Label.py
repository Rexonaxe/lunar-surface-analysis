import tkinter as tk
from tkinter import filedialog, messagebox
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageTk, ImageDraw


TILE_SIZE = 50
EXPECTED_IMAGE_SIZE = (1000, 1000)
WINDOW_BG = "#1e1e1e"
PANEL_BG = "#2a2a2a"
TEXT_FG = "#f2f2f2"
ACCENT = "#4caf50"
DANGER = "#e53935"
NEUTRAL = "#607d8b"
WARNING = "#ff9800"
AMBER = "#fbc02d"
SKIP_COLOR = "#90a4ae"

DISPLAY_TO_FOLDER = {
    "safe": "safe",
    "mostly safe": "mostly_safe",
    "mostly unsafe": "mostly_unsafe",
    "unsafe": "unsafe",
}

DISPLAY_ORDER = ["safe", "mostly safe", "mostly unsafe", "unsafe"]
LABEL_COLORS = {
    "safe": "#2ecc71",
    "mostly safe": "#f1c40f",
    "mostly unsafe": "#ff9800",
    "unsafe": "#e74c3c",
    "skipped": SKIP_COLOR,
}


@dataclass
class TileRecord:
    index: int
    row: int
    col: int
    image: Image.Image
    default_name: str


class ImageLabelerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Tile Labeler")
        self.root.configure(bg=WINDOW_BG)
        self.root.minsize(1280, 840)

        self.image_path: Optional[Path] = None
        self.output_dir: Optional[Path] = None
        self.tiles: List[TileRecord] = []
        self.current_index = 0
        self.tile_labels: List[Optional[str]] = []
        self.tile_outputs: List[Optional[Path]] = []
        self.label_counts = {key: 0 for key in DISPLAY_ORDER}
        self.skipped_count = 0

        self.full_image: Optional[Image.Image] = None
        self.overview_image = None
        self.overview_photo = None
        self.preview_image = None
        self.preview_photo = None

        self.tile_preview_base_size = 520
        self.zoom_percent = 100
        self.zoom_step = 25
        self.min_zoom = 25
        self.max_zoom = 800

        self.overview_size = (320, 320)
        self.overview_scale = 1.0
        self.overview_offset = (0, 0)
        self.grid_cols = 0
        self.grid_rows = 0

        self._build_start_screen()
        self._bind_keys()

    def _bind_keys(self):
        # Label hotkeys
        self.root.bind("<s>", lambda _e: self._label_current("safe"))
        self.root.bind("<S>", lambda _e: self._label_current("safe"))
        self.root.bind("<m>", lambda _e: self._label_current("mostly safe"))
        self.root.bind("<M>", lambda _e: self._label_current("mostly safe"))
        self.root.bind("<n>", lambda _e: self._label_current("mostly unsafe"))
        self.root.bind("<N>", lambda _e: self._label_current("mostly unsafe"))
        self.root.bind("<u>", lambda _e: self._label_current("unsafe"))
        self.root.bind("<U>", lambda _e: self._label_current("unsafe"))
        self.root.bind("<k>", lambda _e: self._label_current("skipped"))
        self.root.bind("<K>", lambda _e: self._label_current("skipped"))

        # Alternative hotkeys (1..4) for faster labeling
        self.root.bind("<KeyPress-1>", lambda _e: self._label_current("safe"))
        self.root.bind("<KeyPress-2>", lambda _e: self._label_current("mostly safe"))
        self.root.bind("<KeyPress-3>", lambda _e: self._label_current("mostly unsafe"))
        self.root.bind("<KeyPress-4>", lambda _e: self._label_current("unsafe"))
        self.root.bind("<KeyPress-5>", lambda _e: self._label_current("skipped"))

        # Segment navigation
        self.root.bind("<Left>", lambda _e: self._move_selection(-1, 0))
        self.root.bind("<Right>", lambda _e: self._move_selection(1, 0))
        self.root.bind("<Up>", lambda _e: self._move_selection(0, -1))
        self.root.bind("<Down>", lambda _e: self._move_selection(0, 1))

        # Zoom
        self.root.bind("<plus>", lambda _e: self._zoom_in())
        self.root.bind("<KP_Add>", lambda _e: self._zoom_in())
        self.root.bind("<minus>", lambda _e: self._zoom_out())
        self.root.bind("<KP_Subtract>", lambda _e: self._zoom_out())
        self.root.bind("<Control-MouseWheel>", self._mouse_zoom)

        # Convenience
        self.root.bind("<Escape>", lambda _e: self._reset_zoom())

    def _build_start_screen(self):
        self.start_frame = tk.Frame(self.root, bg=WINDOW_BG)
        self.start_frame.pack(fill="both", expand=True)

        title = tk.Label(
            self.start_frame,
            text="Image Tile Labeler",
            fg=TEXT_FG,
            bg=WINDOW_BG,
            font=("Segoe UI", 24, "bold"),
        )
        title.pack(pady=(40, 10))

        subtitle = tk.Label(
            self.start_frame,
            text=(
                "Load a JPEG image, split it into 50×50 tiles, then label each tile as\n"
                "SAFE, MOSTLY SAFE, MOSTLY UNSAFE, or UNSAFE."
            ),
            fg=TEXT_FG,
            bg=WINDOW_BG,
            font=("Segoe UI", 12),
            justify="center",
        )
        subtitle.pack(pady=(0, 25))

        button = tk.Button(
            self.start_frame,
            text="Choose JPEG image",
            command=self.load_image,
            font=("Segoe UI", 12, "bold"),
            padx=18,
            pady=10,
            bg=ACCENT,
            fg="white",
            activebackground="#43a047",
            activeforeground="white",
            relief="flat",
        )
        button.pack()

        hint = tk.Label(
            self.start_frame,
            text=(
                "Hotkeys: 1/2/3/4/5 or S/M/N/U/K, arrow keys move between tiles, "
                "Ctrl + mouse wheel or + / - = zoom"
            ),
            fg="#cfcfcf",
            bg=WINDOW_BG,
            font=("Segoe UI", 10),
            justify="center",
        )
        hint.pack(pady=(20, 0))

    def load_image(self):
        path = filedialog.askopenfilename(
            title="Select a JPEG image",
            filetypes=[("JPEG images", "*.jpg *.jpeg"), ("All files", "*.*")],
        )
        if not path:
            return

        image_path = Path(path)
        try:
            img = Image.open(image_path).convert("RGB")
        except Exception as exc:
            messagebox.showerror("Error", f"Could not open image:\n{exc}")
            return

        if img.size != EXPECTED_IMAGE_SIZE:
            messagebox.showwarning(
                "Image size warning",
                f"Expected {EXPECTED_IMAGE_SIZE[0]}×{EXPECTED_IMAGE_SIZE[1]}, got {img.size[0]}×{img.size[1]}.\n"
                f"The program will still tile it using 50×50 crops where possible.",
            )

        self.image_path = image_path
        self.full_image = img
        self.output_dir = image_path.parent / f"{image_path.stem}_labeled"
        self._prepare_output_dirs(self.output_dir)
        self.tiles = self._split_into_tiles(img)
        self.grid_cols = EXPECTED_IMAGE_SIZE[0] // TILE_SIZE
        self.grid_rows = EXPECTED_IMAGE_SIZE[1] // TILE_SIZE
        self.tile_labels = [None] * len(self.tiles)
        self.tile_outputs = [None] * len(self.tiles)
        self.current_index = 0
        self.label_counts = {key: 0 for key in DISPLAY_ORDER}
        self.skipped_count = 0
        self.zoom_percent = 100

        self.start_frame.destroy()
        self._build_main_screen()
        self._show_current_tile()
        self._draw_overview()

    def _prepare_output_dirs(self, base_dir: Path):
        base_dir.mkdir(parents=True, exist_ok=True)
        for folder in DISPLAY_TO_FOLDER.values():
            (base_dir / folder).mkdir(parents=True, exist_ok=True)
        (base_dir / "skipped").mkdir(parents=True, exist_ok=True)

    def _split_into_tiles(self, img: Image.Image) -> List[TileRecord]:
        width, height = img.size
        tiles: List[TileRecord] = []
        index = 0
        for row in range(0, height, TILE_SIZE):
            for col in range(0, width, TILE_SIZE):
                if col + TILE_SIZE <= width and row + TILE_SIZE <= height:
                    tile = img.crop((col, row, col + TILE_SIZE, row + TILE_SIZE))
                    index += 1
                    tiles.append(
                        TileRecord(
                            index=index,
                            row=row // TILE_SIZE,
                            col=col // TILE_SIZE,
                            image=tile,
                            default_name=f"tile_{index:04d}.jpg",
                        )
                    )
        return tiles

    def _build_main_screen(self):
        self.main_frame = tk.Frame(self.root, bg=WINDOW_BG)
        self.main_frame.pack(fill="both", expand=True, padx=12, pady=12)

        left = tk.Frame(self.main_frame, bg=PANEL_BG, bd=0, relief="flat")
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        right = tk.Frame(self.main_frame, bg=PANEL_BG, bd=0, relief="flat", width=360)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self.image_label = tk.Label(left, bg="#111111")
        self.image_label.pack(fill="both", expand=True, padx=12, pady=12)

        nav_bar = tk.Frame(left, bg=PANEL_BG)
        nav_bar.pack(fill="x", padx=12, pady=(0, 12))

        self.prev_btn = tk.Button(
            nav_bar,
            text="Previous",
            command=self._previous_tile,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg=NEUTRAL,
            fg="white",
            activebackground="#455a64",
            activeforeground="white",
            relief="flat",
        )
        self.prev_btn.pack(side="left")

        self.zoom_out_btn = tk.Button(
            nav_bar,
            text="Zoom -",
            command=self._zoom_out,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg="#455a64",
            fg="white",
            activebackground="#546e7a",
            activeforeground="white",
            relief="flat",
        )
        self.zoom_out_btn.pack(side="left", padx=(10, 0))

        self.zoom_in_btn = tk.Button(
            nav_bar,
            text="Zoom +",
            command=self._zoom_in,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg="#455a64",
            fg="white",
            activebackground="#546e7a",
            activeforeground="white",
            relief="flat",
        )
        self.zoom_in_btn.pack(side="left", padx=10)

        self.reset_zoom_btn = tk.Button(
            nav_bar,
            text="Reset zoom",
            command=self._reset_zoom,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg="#455a64",
            fg="white",
            activebackground="#546e7a",
            activeforeground="white",
            relief="flat",
        )
        self.reset_zoom_btn.pack(side="left")

        self.safe_btn = tk.Button(
            nav_bar,
            text="SAFE",
            command=lambda: self._label_current("safe"),
            font=("Segoe UI", 11, "bold"),
            padx=16,
            pady=8,
            bg=ACCENT,
            fg="white",
            activebackground="#43a047",
            activeforeground="white",
            relief="flat",
        )
        self.safe_btn.pack(side="left", padx=10)

        self.mostly_safe_btn = tk.Button(
            nav_bar,
            text="MOSTLY SAFE",
            command=lambda: self._label_current("mostly safe"),
            font=("Segoe UI", 11, "bold"),
            padx=16,
            pady=8,
            bg=AMBER,
            fg="black",
            activebackground="#f9a825",
            activeforeground="black",
            relief="flat",
        )
        self.mostly_safe_btn.pack(side="left", padx=(0, 10))

        self.mostly_unsafe_btn = tk.Button(
            nav_bar,
            text="MOSTLY UNSAFE",
            command=lambda: self._label_current("mostly unsafe"),
            font=("Segoe UI", 11, "bold"),
            padx=16,
            pady=8,
            bg=WARNING,
            fg="black",
            activebackground="#fb8c00",
            activeforeground="black",
            relief="flat",
        )
        self.mostly_unsafe_btn.pack(side="left", padx=(0, 10))

        self.unsafe_btn = tk.Button(
            nav_bar,
            text="UNSAFE",
            command=lambda: self._label_current("unsafe"),
            font=("Segoe UI", 11, "bold"),
            padx=16,
            pady=8,
            bg=DANGER,
            fg="white",
            activebackground="#d32f2f",
            activeforeground="white",
            relief="flat",
        )
        self.unsafe_btn.pack(side="left")

        self.skip_btn = tk.Button(
            nav_bar,
            text="Skip",
            command=lambda: self._label_current("skipped"),
            font=("Segoe UI", 11, "bold"),
            padx=18,
            pady=8,
            bg="#757575",
            fg="white",
            activebackground="#616161",
            activeforeground="white",
            relief="flat",
        )
        self.skip_btn.pack(side="left", padx=10)

        self.next_btn = tk.Button(
            nav_bar,
            text="Next",
            command=self._next_tile,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg=NEUTRAL,
            fg="white",
            activebackground="#455a64",
            activeforeground="white",
            relief="flat",
        )
        self.next_btn.pack(side="right")

        info_title = tk.Label(right, text="Statistics", fg=TEXT_FG, bg=PANEL_BG, font=("Segoe UI", 16, "bold"))
        info_title.pack(anchor="w", padx=16, pady=(16, 8))

        self.current_info_var = tk.StringVar(value="Current tile: -")
        self.remaining_info_var = tk.StringVar(value="Remaining: -")
        self.progress_info_var = tk.StringVar(value="Labeled: 0")
        self.zoom_info_var = tk.StringVar(value="Zoom: 100%")
        self.safe_info_var = tk.StringVar(value="SAFE: 0")
        self.mostly_safe_info_var = tk.StringVar(value="MOSTLY SAFE: 0")
        self.mostly_unsafe_info_var = tk.StringVar(value="MOSTLY UNSAFE: 0")
        self.unsafe_info_var = tk.StringVar(value="UNSAFE: 0")
        self.skipped_info_var = tk.StringVar(value="Skipped: 0")
        self.total_info_var = tk.StringVar(value="Total tiles: 0")
        self.path_info_var = tk.StringVar(value=f"Output: {self.output_dir}")

        for var in (
            self.current_info_var,
            self.remaining_info_var,
            self.progress_info_var,
            self.zoom_info_var,
            self.safe_info_var,
            self.mostly_safe_info_var,
            self.mostly_unsafe_info_var,
            self.unsafe_info_var,
            self.skipped_info_var,
            self.total_info_var,
            self.path_info_var,
        ):
            label = tk.Label(
                right,
                textvariable=var,
                fg=TEXT_FG,
                bg=PANEL_BG,
                font=("Segoe UI", 11),
                justify="left",
                wraplength=320,
            )
            label.pack(anchor="w", padx=16, pady=3)

        overview_title = tk.Label(right, text="Overview map", fg=TEXT_FG, bg=PANEL_BG, font=("Segoe UI", 14, "bold"))
        overview_title.pack(anchor="w", padx=16, pady=(12, 6))

        self.overview_canvas = tk.Canvas(
            right,
            width=self.overview_size[0],
            height=self.overview_size[1],
            bg="#111111",
            highlightthickness=1,
            highlightbackground="#444444",
            bd=0,
        )
        self.overview_canvas.pack(padx=16, pady=(0, 10))
        self.overview_canvas.bind("<Button-1>", self._on_overview_click)

        help_box = tk.Label(
            right,
            text=(
                "Hotkeys\n"
                "1 SAFE\n"
                "2 MOSTLY SAFE\n"
                "3 MOSTLY UNSAFE\n"
                "4 UNSAFE\n"
                "5 SKIP\n"
                "S/M/N/U/K also work\n"
                "Arrow keys move by segments"
            ),
            fg="#dcdcdc",
            bg="#202020",
            font=("Segoe UI", 10),
            justify="left",
            padx=10,
            pady=10,
        )
        help_box.pack(fill="x", padx=16, pady=(8, 16))

        self._update_stats()

    def _render_current_tile(self):
        tile = self.tiles[self.current_index]
        scale = self.zoom_percent / 100.0
        size = max(1, int(self.tile_preview_base_size * scale))
        preview = tile.image.copy().resize((size, size), Image.Resampling.NEAREST)
        self.preview_image = preview
        self.preview_photo = ImageTk.PhotoImage(preview)
        self.image_label.configure(image=self.preview_photo)
        self.zoom_info_var.set(f"Zoom: {self.zoom_percent}%")

    def _show_current_tile(self):
        if not self.tiles:
            messagebox.showinfo("No tiles", "No tiles were created from this image.")
            self.root.destroy()
            return
        self._render_current_tile()
        self._update_stats()
        self._draw_overview()

    def _update_stats(self):
        total = len(self.tiles)
        labeled = sum(1 for label in self.tile_labels if label is not None)
        remaining = total - labeled
        current = min(self.current_index + 1, total) if total else 0

        self.current_info_var.set(f"Current tile: {current} / {total}")
        self.remaining_info_var.set(f"Remaining: {remaining}")
        self.progress_info_var.set(f"Labeled: {labeled}")
        self.zoom_info_var.set(f"Zoom: {self.zoom_percent}%")
        self.safe_info_var.set(f"SAFE: {self.label_counts['safe']}")
        self.mostly_safe_info_var.set(f"MOSTLY SAFE: {self.label_counts['mostly safe']}")
        self.mostly_unsafe_info_var.set(f"MOSTLY UNSAFE: {self.label_counts['mostly unsafe']}")
        self.unsafe_info_var.set(f"UNSAFE: {self.label_counts['unsafe']}")
        self.skipped_info_var.set(f"Skipped: {self.skipped_count}")
        self.total_info_var.set(f"Total tiles: {total}")

    def _zoom_in(self):
        if not self.tiles:
            return
        self.zoom_percent = min(self.max_zoom, self.zoom_percent + self.zoom_step)
        self._render_current_tile()
        self._update_stats()

    def _zoom_out(self):
        if not self.tiles:
            return
        self.zoom_percent = max(self.min_zoom, self.zoom_percent - self.zoom_step)
        self._render_current_tile()
        self._update_stats()

    def _reset_zoom(self):
        if not self.tiles:
            return
        self.zoom_percent = 100
        self._render_current_tile()
        self._update_stats()

    def _mouse_zoom(self, event):
        if event.state & 0x0004 == 0:
            return
        if event.delta > 0:
            self._zoom_in()
        else:
            self._zoom_out()

    def _index_from_row_col(self, row: int, col: int) -> Optional[int]:
        if row < 0 or col < 0 or row >= self.grid_rows or col >= self.grid_cols:
            return None
        index = row * self.grid_cols + col
        if 0 <= index < len(self.tiles):
            return index
        return None

    def _move_selection(self, dx: int, dy: int):
        if not self.tiles:
            return
        tile = self.tiles[self.current_index]
        new_index = self._index_from_row_col(tile.row + dy, tile.col + dx)
        if new_index is None:
            return
        self.current_index = new_index
        self._show_current_tile()

    def _on_overview_click(self, event):
        if not self.tiles:
            return
        x = event.x - self.overview_offset[0]
        y = event.y - self.overview_offset[1]
        if x < 0 or y < 0:
            return
        col = int(x // max(self.overview_scale * TILE_SIZE, 1))
        row = int(y // max(self.overview_scale * TILE_SIZE, 1))
        new_index = self._index_from_row_col(row, col)
        if new_index is not None:
            self.current_index = new_index
            self._show_current_tile()

    def _draw_overview(self):
        if self.full_image is None or not self.tiles:
            return

        ow, oh = self.overview_size
        scale = min(ow / self.full_image.width, oh / self.full_image.height)
        self.overview_scale = scale
        new_w = max(1, int(self.full_image.width * scale))
        new_h = max(1, int(self.full_image.height * scale))
        overview = self.full_image.resize((new_w, new_h), Image.Resampling.BILINEAR)

        canvas_img = Image.new("RGB", self.overview_size, "#111111")
        offset_x = (ow - new_w) // 2
        offset_y = (oh - new_h) // 2
        self.overview_offset = (offset_x, offset_y)
        canvas_img.paste(overview, (offset_x, offset_y))

        draw = ImageDraw.Draw(canvas_img)
        for idx, tile in enumerate(self.tiles):
            label = self.tile_labels[idx]
            if label is None:
                continue
            fill = LABEL_COLORS.get(label, SKIP_COLOR)
            x1 = offset_x + int(tile.col * TILE_SIZE * scale)
            y1 = offset_y + int(tile.row * TILE_SIZE * scale)
            x2 = offset_x + int((tile.col + 1) * TILE_SIZE * scale)
            y2 = offset_y + int((tile.row + 1) * TILE_SIZE * scale)
            if x2 <= x1:
                x2 = x1 + 1
            if y2 <= y1:
                y2 = y1 + 1
            draw.rectangle((x1, y1, x2, y2), outline=fill, width=2)

        if 0 <= self.current_index < len(self.tiles):
            tile = self.tiles[self.current_index]
            x1 = offset_x + int(tile.col * TILE_SIZE * scale)
            y1 = offset_y + int(tile.row * TILE_SIZE * scale)
            x2 = offset_x + int((tile.col + 1) * TILE_SIZE * scale)
            y2 = offset_y + int((tile.row + 1) * TILE_SIZE * scale)
            draw.rectangle((x1, y1, x2, y2), outline="white", width=2)

        self.overview_image = canvas_img
        self.overview_photo = ImageTk.PhotoImage(canvas_img)
        self.overview_canvas.delete("all")
        self.overview_canvas.create_image(0, 0, anchor="nw", image=self.overview_photo)

    def _label_current(self, label: Optional[str]):
        if not self.tiles:
            return
        if self.current_index >= len(self.tiles):
            messagebox.showinfo("Done", "All tiles have already been labeled.")
            return

        tile = self.tiles[self.current_index]
        assert self.output_dir is not None

        previous_label = self.tile_labels[self.current_index]
        previous_output = self.tile_outputs[self.current_index]
        if previous_label in DISPLAY_ORDER:
            self.label_counts[previous_label] -= 1
            if previous_output is not None and previous_output.exists():
                try:
                    previous_output.unlink()
                except OSError:
                    pass
        elif previous_label == "skipped":
            self.skipped_count -= 1

        if label == "skipped":
            self.tile_labels[self.current_index] = "skipped"
            self.tile_outputs[self.current_index] = None
            self.skipped_count += 1
            self._next_tile()
            return

        if label is None:
            self._next_tile()
            return

        folder = DISPLAY_TO_FOLDER[label]
        out_dir = self.output_dir / folder
        out_dir.mkdir(parents=True, exist_ok=True)

        out_path = out_dir / f"tile_r{tile.row:02d}_c{tile.col:02d}.jpg"
        counter = 2
        while out_path.exists():
            out_path = out_dir / f"tile_r{tile.row:02d}_c{tile.col:02d}_{counter:02d}.jpg"
            counter += 1

        tile.image.save(out_path, format="JPEG", quality=95)
        self.tile_labels[self.current_index] = label
        self.tile_outputs[self.current_index] = out_path
        self.label_counts[label] += 1
        self._next_tile()

    def _next_tile(self):
        if not self.tiles:
            return
        if self.current_index < len(self.tiles) - 1:
            self.current_index += 1
            self._show_current_tile()
            return

        self.current_index = len(self.tiles)
        self._update_stats()
        self._draw_overview()
        self.image_label.configure(image="")
        if all(label is not None for label in self.tile_labels):
            messagebox.showinfo("Finished", "All tiles have been processed.")

    def _previous_tile(self):
        if not self.tiles:
            return
        if self.current_index > 0:
            self.current_index -= 1
            self._show_current_tile()


def main():
    root = tk.Tk()
    try:
        from PIL import Image  # noqa: F401
    except Exception:
        messagebox.showerror(
            "Missing dependency",
            "This program requires Pillow. Install it with:\npip install pillow",
        )
        root.destroy()
        return

    ImageLabelerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
