import tensorflow as tf
import numpy as np
import matplotlib.pyplot as plt

# Предсказывает классы в тестовом датасете и выводит результат


# =========================================================
# Изображения
# =========================================================

test_dir = "../assests/test"  # Здесь путь к тестовому датасету

img_height = 96
img_width = 96
batch_size = 32

test_ds = tf.keras.utils.image_dataset_from_directory(
    test_dir,
    image_size=(img_height, img_width),
    batch_size=batch_size,
    label_mode="int",
    shuffle=False,
    color_mode="grayscale"
)

class_names = test_ds.class_names
print(f"Class names: {class_names}")

# =========================================================
# Модель
# =========================================================

best_model = tf.keras.models.load_model("../datasets/85.keras")

# =========================================================
# Все изображения
# =========================================================

all_images = []
all_labels = []

for images, labels in test_ds:
    all_images.append(images.numpy())
    all_labels.append(labels.numpy())

all_images = np.concatenate(all_images, axis=0)
all_labels = np.concatenate(all_labels, axis=0)

print("Total images:", len(all_images))  # должно быть 412

# =========================================================
# Предсказания
# =========================================================

preds = best_model.predict(all_images, verbose=0)
pred_classes = np.argmax(preds, axis=1)

# =========================================================
# Вывести все изображения
# =========================================================

plt.figure(figsize=(20, 20))

cols = 8
rows = int(np.ceil(len(all_images) / cols))

for i in range(len(all_images)):
    plt.subplot(rows, cols, i + 1)

    plt.imshow(all_images[i].squeeze(), cmap="gray")

    true_label = class_names[all_labels[i]]
    pred_label = class_names[pred_classes[i]]
    confidence = np.max(preds[i])

    color = "green" if all_labels[i] == pred_classes[i] else "red"

    plt.title(f"{pred_label}\n{confidence:.2f}", color=color, fontsize=6)
    plt.axis("off")

plt.tight_layout()
plt.show()