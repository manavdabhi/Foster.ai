"""Shared feature extraction and NumPy inference for the webcam models."""
from pathlib import Path
import numpy as np


def hand_features(points):
    # Keep orientation (e.g. H vs U), remove translation and hand size.
    p = points - points[..., :1, :]
    scale = np.linalg.norm(p[..., [5, 9, 13, 17], :], axis=-1).mean(axis=-1)
    p = p / np.maximum(scale[..., None, None], 1e-6)
    tips = p[..., [4, 8, 12, 16, 20], :]
    distances = np.linalg.norm(tips[..., :, None, :] - p[..., None, :, :], axis=-1)
    return np.concatenate([p.reshape(*p.shape[:-2], 63),
                           distances.reshape(*p.shape[:-2], 105)], axis=-1)


def predict(model, features):
    x = (features - model['mean']) / model['scale']
    for i in range(3):
        x = x @ model[f'w{i}'] + model[f'b{i}']
        if i < 2:
            x = np.maximum(x, 0)
    scores = np.exp(x - x.max(axis=-1, keepdims=True))
    return scores / scores.sum(axis=-1, keepdims=True)


def load_model(name):
    with np.load(Path(__file__).parent / 'model' / f'webcam_{name}.npz') as archive:
        return dict(archive)


def word_features(sequence):
    """Pool a variable-length single-hand trajectory into temporal thirds."""
    p = sequence - sequence[:, :1]
    size = np.linalg.norm(p[:, [5, 9, 13, 17]], axis=-1).mean(1)
    scale = max(np.median(size), 1e-6)
    p = np.clip(p / scale, -3, 3)
    tips = p[:, 4::4]
    lengths = np.linalg.norm(tips, axis=-1)
    gaps = np.linalg.norm(tips[:, 1:] - tips[:, :1], axis=-1)
    motion = (sequence[:, 0, :2] - sequence[:, 0, :2].mean(0)) / scale
    features = np.column_stack((tips.reshape(len(p), -1), lengths, gaps,
                                np.clip(motion, -3, 3)))
    return np.concatenate([segment.mean(0) for segment in np.array_split(features, 3)]
                          + [features.std(0)])


def classify(model, hands, mode):
    features = hand_features(hands[0]) if mode == 'letters' else word_features(hands)
    scores = predict(model, features)
    best = scores.argmax()
    confidence = float(scores[best])
    threshold = .95 if mode == 'letters' else .85
    label = str(model['labels'][best]) if confidence >= threshold else None
    return dict(label=label, confidence=confidence)
