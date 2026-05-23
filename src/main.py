import os
import tkinter as tk
from tkinter import filedialog, messagebox
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np
import tensorflow as tf
from PIL import Image, ImageTk, ImageDraw


# print("cwd:", os.getcwd())
# print("model path:", Path("../datasets/85.keras").resolve())
# print("exists:", Path("../datasets/85.keras").exists())
#
# from zipfile import ZipFile
#
# path = r"../datasets/85.keras"
#
# with ZipFile(path, "r") as z:
#     print(z.namelist())




TILE_SIZE = 100
MODEL_SIZE = 96

WINDOW_BG = "#1e1e1e"
PANEL_BG = "#2a2a2a"
TEXT_FG = "#f2f2f2"

COLOR_MAP = {
    0: "#2ecc71",  # green
    1: "#f1c40f",  # yellow
    2: "#ff9800",  # orange
    3: "#e74c3c",  # red
}

LABEL_NAMES = {
    0: "safe",
    1: "mostly safe",
    2: "mostly unsafe",
    3: "unsafe",
}


@dataclass
class TileRecord:
    index: int
    row: int
    col: int
    image_100: Image.Image
    image_96: Image.Image
    pred_class: Optional[int] = None
    confidence: Optional[float] = None


class TileInferenceApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Tile Inference Viewer")
        self.root.configure(bg=WINDOW_BG)
        self.root.geometry("1200x850")

        self.image_path: Optional[Path] = None
        self.full_image: Optional[Image.Image] = None
        self.tiles: List[TileRecord] = []

        self.model = None
        self.class_names = None

        self.overview_size = (420, 420)
        self.overview_photo = None
        self.detail_photo = None

        self.current_tile_index = 0
        self.grid_cols = 0
        self.grid_rows = 0

        self._load_model()
        self._build_ui()

    def _load_model(self):
        try:
            self.model = tf.keras.models.load_model("/src/85.keras", safe_mode=False)
        except Exception as exc:
            messagebox.showerror("Model error", f"Could not load model:\n{exc}")
            self.root.destroy()

    def _build_ui(self):
        self.start_frame = tk.Frame(self.root, bg=WINDOW_BG)
        self.start_frame.pack(fill="both", expand=True)

        title = tk.Label(
            self.start_frame,
            text="Tile Inference Viewer",
            fg=TEXT_FG,
            bg=WINDOW_BG,
            font=("Segoe UI", 24, "bold"),
        )
        title.pack(pady=(40, 10))

        subtitle = tk.Label(
            self.start_frame,
            text=(
                "Load an image, split it into 100×100 tiles,\n"
                "run model inference on each tile, and click tiles to inspect them."
            ),
            fg=TEXT_FG,
            bg=WINDOW_BG,
            font=("Segoe UI", 12),
            justify="center",
        )
        subtitle.pack(pady=(0, 25))

        button = tk.Button(
            self.start_frame,
            text="Choose image",
            command=self.load_image,
            font=("Segoe UI", 12, "bold"),
            padx=18,
            pady=10,
            bg="#4caf50",
            fg="white",
            relief="flat",
        )
        button.pack()

        self.main_frame = tk.Frame(self.root, bg=WINDOW_BG)

    def load_image(self):
        path = filedialog.askopenfilename(
            title="Select an image",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.tif *.tiff"), ("All files", "*.*")]
        )
        if not path:
            return

        try:
            img = Image.open(path).convert("L")
        except Exception as exc:
            messagebox.showerror("Error", f"Could not open image:\n{exc}")
            return

        self.image_path = Path(path)
        self.full_image = img
        self.tiles = self._split_into_tiles(img)

        if not self.tiles:
            messagebox.showwarning("No tiles", "Image is too small for 100×100 tiles.")
            return

        self._run_inference()
        self.start_frame.pack_forget()
        self._show_main_view()

    def _split_into_tiles(self, img: Image.Image) -> List[TileRecord]:
        width, height = img.size
        tiles = []
        index = 0

        self.grid_cols = width // TILE_SIZE
        self.grid_rows = height // TILE_SIZE

        for row in range(self.grid_rows):
            for col in range(self.grid_cols):
                left = col * TILE_SIZE
                upper = row * TILE_SIZE
                tile_100 = img.crop((left, upper, left + TILE_SIZE, upper + TILE_SIZE))
                tile_96 = tile_100.resize((MODEL_SIZE, MODEL_SIZE), Image.Resampling.BILINEAR)
                tiles.append(
                    TileRecord(
                        index=index,
                        row=row,
                        col=col,
                        image_100=tile_100,
                        image_96=tile_96,
                    )
                )
                index += 1

        return tiles

    def _prepare_model_input(self) -> np.ndarray:
        arr = []
        for tile in self.tiles:
            x = np.array(tile.image_96, dtype=np.float32)
            x = x / 255.0
            x = np.expand_dims(x, axis=-1)
            arr.append(x)
        return np.stack(arr, axis=0)

    def _run_inference(self):
        x = self._prepare_model_input()
        preds = self.model.predict(x, verbose=0)
        pred_classes = np.argmax(preds, axis=1)
        confidences = np.max(preds, axis=1)

        for tile, cls, conf in zip(self.tiles, pred_classes, confidences):
            tile.pred_class = int(cls)
            tile.confidence = float(conf)

    def _show_main_view(self):
        self.main_frame.destroy()
        self.main_frame = tk.Frame(self.root, bg=WINDOW_BG)
        self.main_frame.pack(fill="both", expand=True, padx=12, pady=12)

        left = tk.Frame(self.main_frame, bg=PANEL_BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        right = tk.Frame(self.main_frame, bg=PANEL_BG, width=360)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self.canvas = tk.Canvas(left, width=self.overview_size[0], height=self.overview_size[1], bg="#111111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        btn_bar = tk.Frame(left, bg=PANEL_BG)
        btn_bar.pack(fill="x", padx=12, pady=(0, 12))

        tk.Button(
            btn_bar,
            text="Reload",
            command=self._restart,
            font=("Segoe UI", 11, "bold"),
            padx=14,
            pady=8,
            bg="#607d8b",
            fg="white",
            relief="flat",
        ).pack(side="left")

        info_title = tk.Label(right, text="Tile info", fg=TEXT_FG, bg=PANEL_BG, font=("Segoe UI", 16, "bold"))
        info_title.pack(anchor="w", padx=16, pady=(16, 8))

        self.info_var = tk.StringVar(value="Click a tile to inspect it.")
        info = tk.Label(
            right,
            textvariable=self.info_var,
            fg=TEXT_FG,
            bg=PANEL_BG,
            font=("Segoe UI", 11),
            justify="left",
            wraplength=320,
        )
        info.pack(anchor="w", padx=16, pady=3)

        self.detail_label = tk.Label(right, bg="#111111")
        self.detail_label.pack(padx=16, pady=16)

        self._draw_overview()

    def _draw_overview(self):
        if self.full_image is None:
            return

        ow, oh = self.overview_size
        scale = min(ow / self.full_image.width, oh / self.full_image.height)
        new_w = max(1, int(self.full_image.width * scale))
        new_h = max(1, int(self.full_image.height * scale))
        overview = self.full_image.resize((new_w, new_h), Image.Resampling.BILINEAR)

        canvas_img = Image.new("RGB", (ow, oh), "#111111")
        offset_x = (ow - new_w) // 2
        offset_y = (oh - new_h) // 2
        canvas_img.paste(overview.convert("RGB"), (offset_x, offset_y))

        draw = ImageDraw.Draw(canvas_img)

        for tile in self.tiles:
            color = COLOR_MAP.get(tile.pred_class, "#90a4ae")
            x1 = offset_x + int(tile.col * TILE_SIZE * scale)
            y1 = offset_y + int(tile.row * TILE_SIZE * scale)
            x2 = offset_x + int((tile.col + 1) * TILE_SIZE * scale)
            y2 = offset_y + int((tile.row + 1) * TILE_SIZE * scale)
            if x2 <= x1:
                x2 = x1 + 1
            if y2 <= y1:
                y2 = y1 + 1
            draw.rectangle((x1, y1, x2, y2), outline=color, width=2)

        self.overview_photo = ImageTk.PhotoImage(canvas_img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.overview_photo)

    def _tile_from_xy(self, x: int, y: int) -> Optional[TileRecord]:
        if self.full_image is None:
            return None

        ow, oh = self.overview_size
        scale = min(ow / self.full_image.width, oh / self.full_image.height)
        new_w = max(1, int(self.full_image.width * scale))
        new_h = max(1, int(self.full_image.height * scale))
        offset_x = (ow - new_w) // 2
        offset_y = (oh - new_h) // 2

        rx = x - offset_x
        ry = y - offset_y
        if rx < 0 or ry < 0:
            return None

        col = int(rx // max(1, TILE_SIZE * scale))
        row = int(ry // max(1, TILE_SIZE * scale))

        if row < 0 or col < 0 or row >= self.grid_rows or col >= self.grid_cols:
            return None

        idx = row * self.grid_cols + col
        if 0 <= idx < len(self.tiles):
            return self.tiles[idx]
        return None

    def _on_canvas_click(self, event):
        tile = self._tile_from_xy(event.x, event.y)
        if tile is None:
            return

        self.current_tile_index = tile.index
        self._show_tile_details(tile)

    def _show_tile_details(self, tile: TileRecord):
        pred_class = tile.pred_class if tile.pred_class is not None else -1
        confidence = tile.confidence if tile.confidence is not None else 0.0
        label = LABEL_NAMES.get(pred_class, f"class {pred_class}")
        color = COLOR_MAP.get(pred_class, "#90a4ae")

        self.info_var.set(
            f"Tile: r{tile.row:03d} c{tile.col:03d}\n"
            f"Prediction: {label}\n"
            f"Confidence: {confidence:.4f}"
        )

        preview = tile.image_100.copy().resize((260, 260), Image.Resampling.NEAREST)
        preview_rgb = preview.convert("RGB")

        draw = ImageDraw.Draw(preview_rgb)
        draw.rectangle((0, 0, 259, 259), outline=color, width=6)

        self.detail_photo = ImageTk.PhotoImage(preview_rgb)
        self.detail_label.configure(image=self.detail_photo)

    def _restart(self):
        self.main_frame.destroy()
        self.full_image = None
        self.tiles = []
        self._build_ui()

def main():
    root = tk.Tk()
    app = TileInferenceApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()