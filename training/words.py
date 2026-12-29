"""Train on the ASL Citizen and WLASL hand landmarks."""
import io
import json
from pathlib import Path
import re
import sys
import zipfile
import numpy as np
from train import CODE, fit
from webcam import word_features

VOCAB = 'yes no drink phone fine where please eat'.split()


def sequences(path):
    seen = set()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            match = re.fullmatch(r'preprocessed_landmarks_fixed/([A-Z]+) (\d+)(?: copy)?\.npy', name)
            if not match or match[1].lower() not in VOCAB:
                continue
            raw = archive.read(name)
            if raw in seen:
                continue
            seen.add(raw)
            data = np.load(io.BytesIO(raw))
            hands = data[:, -126:].reshape(-1, 2, 21, 3)
            valid = np.linalg.norm(hands[:, :, 9] - hands[:, :, 0], axis=-1) > .01
            hands[~valid] = 0
            hand = hands[valid.any(1)]
            if len(hand) >= 6 and np.isfinite(hand).all():
                yield hand, match[1].lower(), int(match[2]) % 5 == 0


def wlasl(folder):
    labels = json.loads((CODE / 'model/wlasl20_class_names.json').read_text())
    for entry in json.loads((folder / 'wlasl.json').read_text()):
        if entry['gloss'] not in labels:
            continue
        for item in entry['instances']:
            path = folder / (item['video_id'] + '.npy')
            if not path.exists():
                continue
            hands = np.load(path).reshape(-1, 2, 21, 3)
            hands[..., 2] = 0  # Source stores detection scores in this channel.
            hands = hands[hands.any(axis=(1, 2, 3))]
            if len(hands) >= 6:
                yield hands, entry['gloss'], item['split'] == 'test'


def train(path, folder):
    rng = np.random.default_rng(42)
    x, y, test, truth = [], [], [], []
    for hand, label, held_out in [*sequences(path), *wlasl(folder)]:
        if held_out:
            test.append(word_features(hand))
            truth.append(label)
            continue
        for _ in range(18 if label in VOCAB else 64):
            frames = rng.choice(len(hand), min(len(hand), 14), replace=False)
            sample = hand[np.sort(frames)].copy()
            present = sample.any(axis=(2, 3))
            sample[..., 0] *= rng.choice([-1, 1])
            sample[..., 1] *= rng.uniform(.75, 1.3)
            scale = np.median(np.linalg.norm(sample[:, :, 9] - sample[:, :, 0], axis=-1)[present])
            sample[present] += rng.normal(0, .025 * scale, sample[present].shape)
            x.append(word_features(sample))
            y.append(label)
    required = set(json.loads((CODE / 'model/wlasl20_class_names.json').read_text()))
    if required - set(y):
        raise ValueError(required - set(y))
    fit('words', np.array(x), np.array(y), np.array(test), np.array(truth))


if __name__ == '__main__':
    train(sys.argv[1], Path(sys.argv[2]))
