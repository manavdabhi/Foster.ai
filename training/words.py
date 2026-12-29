"""Train on the ASL Citizen preprocessed landmark archive."""
import io
import re
import sys
import zipfile
import numpy as np
from train import fit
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
            dominant = valid.sum(0).argmax()
            hand = hands[valid[:, dominant], dominant]
            if len(hand) >= 6 and np.isfinite(hand).all():
                yield hand, match[1].lower(), int(match[2]) % 5 == 0


def train(path):
    rng = np.random.default_rng(42)
    x, y, test, truth = [], [], [], []
    for hand, label, held_out in sequences(path):
        if held_out:
            test.append(word_features(hand))
            truth.append(label)
            continue
        for _ in range(24):
            sample = hand[np.sort(rng.choice(len(hand), min(len(hand), 14), replace=False))]
            sample[:, :, 0] *= rng.choice([-1, 1])
            sample[:, :, 1] *= rng.uniform(.7, 1.3)
            sample += rng.normal(0, .006, sample.shape)
            x.append(word_features(sample))
            y.append(label)
    fit('words', np.array(x), np.array(y), np.array(test), np.array(truth))


if __name__ == '__main__':
    train(sys.argv[1])
