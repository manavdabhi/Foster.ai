"""Train the webcam networks and export portable dense layers."""
import sys
from pathlib import Path
import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

CODE = Path(__file__).resolve().parents[1] / 'code'
sys.path.insert(0, str(CODE))
from webcam import hand_features, predict


def fit(name, x, y, test, truth):
    scaler = StandardScaler().fit(x)
    net = MLPClassifier((128, 64), random_state=42, early_stopping=True,
                        max_iter=100, batch_size=128, alpha=.05)
    labels, indices = np.unique(y, return_inverse=True)
    net.fit(scaler.transform(x), indices)
    model = dict(labels=labels, mean=scaler.mean_, scale=scaler.scale_)
    for i, (w, b) in enumerate(zip(net.coefs_, net.intercepts_)):
        model[f'w{i}'], model[f'b{i}'] = w, b
    model = {k: v if k == 'labels' else v.astype('float32') for k, v in model.items()}
    np.savez_compressed(CODE / 'model' / f'webcam_{name}.npz', **model)
    scores = predict(model, test)
    correct = labels[scores.argmax(1)] == truth
    print(name, len(y), len(truth), correct.mean())
    for label in np.unique(truth):
        print(label, round(correct[truth == label].mean(), 3))


def letters(folder):
    def read(split):
        y = np.load(folder / f'y_{split}.npy')
        x = np.load(folder / f'X_{split}.npy')
        raw = x * np.load(folder / 'std.npy') + np.load(folder / 'mean.npy')
        # J and Z require motion, even though the archive includes pose labels.
        keep = ~np.isin(y, [9, 25])
        return raw[keep, :63].reshape(-1, 21, 3), np.array(list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))[y[keep]]

    x, y = read('train')
    test, truth = read('test')
    rng = np.random.default_rng(42)
    x = np.tile(x, (6, 1, 1))
    x[:, :, 0] *= rng.choice([-1, 1], (len(x), 1))
    x[:, :, 1] *= rng.uniform(.78, 1.22, (len(x), 1))
    angle = rng.normal(0, .14, len(x))
    c, s = np.cos(angle), np.sin(angle)
    x[:, :, :2] = x[:, :, :2] @ np.array([[c, s], [-s, c]]).transpose(2, 0, 1)
    x += rng.normal(0, .004, x.shape)
    fit('letters', hand_features(x), np.tile(y, 6), hand_features(test), truth)


if __name__ == '__main__':
    letters(Path(sys.argv[1]))
