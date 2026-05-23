from PIL import Image, ImageFile
import os

Image.MAX_IMAGE_PIXELS = None
ImageFile.LOAD_TRUNCATED_IMAGES = True

# Constants
INPUT_FILE = "../assests/NAC_POLE_P892S2250.TIF"          # путь к вашему TIFF
OUTPUT_DIR = "../assests"
TILE_SIZE = 1000
GRID_SIZE = 45

OFFSET_X = 488
OFFSET_Y = 488

def main():
    img = Image.open(INPUT_FILE)
    print(f"Opened TIF: {img.size}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    tile_index = 0
    for row in range(GRID_SIZE):
        for col in range(GRID_SIZE):
            left = OFFSET_X + col * TILE_SIZE
            upper = OFFSET_Y + row * TILE_SIZE
            right = left + TILE_SIZE
            lower = upper + TILE_SIZE

            tile = img.crop((left, upper, right, lower))

            output_path = os.path.join(OUTPUT_DIR, f"tile_{tile_index:04d}.jpg")
            tile.save(output_path, "JPEG", quality=90)

            tile_index += 1
            if tile_index % 100 == 0:
                print(f"Created tiles: {tile_index}/{GRID_SIZE * GRID_SIZE}")

    print(f"Created {tile_index} tiles in folder '{OUTPUT_DIR}'")

if __name__ == "__main__":
    main()
