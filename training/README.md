# Webcam beta model report

The image CNN and video LSTM still handle uploads. The webcam path uses Foster's bundled MediaPipe Hand Landmarker, then two small neural networks with ReLU layers of 128 and 64 units. The NumPy exports include standardization parameters and class order. No extra model download is needed.

A landmark input removes the background from the classifier's input, although lighting and framing still affect detection. The letter model centers on the wrist, scales by palm size and uses 3D coordinates and fingertip distances. The word model pools 2D fingertip geometry, wrist motion and two-hand spacing over three consecutive time windows and includes variability over the entire sequence. This retains coarse motion with a small training set and variable clip lengths. It cannot localize an arbitrary sign in continuous speech or see facial cues.

## Data and reproduction

Use Python 3.12 with NumPy 2.3.5 and scikit-learn 1.8.0 to reproduce the training environment. Run from the repository root. Keep datasets outside Git.

1. Download the six NPY files from [Siruyy's ASL Static Landmarks v1](https://huggingface.co/datasets/Siruyy/asl-static-landmarks-v1/tree/a9cea6cf363eb3265ea0e795a1af573105d85f53) into one folder. The archive provides standardized coordinates, unlike image-only corpora that need an additional detection pass. We undo standardization and take the first 63 values. The files have 26 numeric labels despite the card describing 24. We interpret them in alphabetical order and exclude 9 and 25. The training set has 3,744 retained examples before sixfold augmentation with mirroring, rotation, aspect changes and jitter.
2. Download [minhoanvo's preprocessed ASL Citizen archive](https://www.kaggle.com/datasets/minhoanvo/citizen-asl-preprocessed-dataset-384-features) as a ZIP. SHA-256 is `b1e049abd48ef707554797a995ab3e5d338660ec999f2a225df710c7c7617771`. The files contain 348 features per frame. We use the final 126 as two hands and retain both hands. This preserves frame order and offers dozens of clips per selected word. We exclude short or invalid sequences and exact duplicates. Numeric filename IDs divisible by five, including matching copy suffixes, are held out before augmentation. We sample up to 14 frames per training sequence, mirror, vary aspect and add noise. The model retains the eight original classes.
3. Place [WLASL v0.3 metadata](https://github.com/dxli94/WLASL/blob/master/start_kit/WLASL_v0.3.json) in a separate folder as `wlasl.json`. Download the 231 arrays in [the manifest](wlasl-files.txt) from [a7medwa2l/wlasl-signals](https://huggingface.co/datasets/a7medwa2l/wlasl-signals/tree/aa1c22eea9ffa945c4bf78be9c90182919a18438) into that folder, keeping just the filenames. We use the repository's WLASL20 vocabulary and hold out official test clips. We use only x and y because the third channel in this source stores confidence. The combined training set yields 18,882 augmented sequences. Classes shared with ASL Citizen use 18 augmentations per clip, as do the four Citizen-only classes. The remaining classes use 64.
4. Review the dataset terms and [original ASL Citizen project](https://www.microsoft.com/en-us/research/project/asl-citizen/) before reuse or redistribution. See [NOTICE](../NOTICE). The repo contains trained weights and no copies of these training archives.

```sh
OPENBLAS_NUM_THREADS=1 python training/train.py /path/to/letter-folder
OPENBLAS_NUM_THREADS=1 python training/words.py /path/to/citizen.zip /path/to/wlasl-folder
```

Both commands overwrite the corresponding webcam NPZ in code/model. Restart Flask after retraining.

## Results and limitations

| Task | Held-out landmark top-1 | Repository sample replay through Flask |
| --- | --- | --- |
| 24 static letters | 917/936 (97.97%) | 8 correct, 1 wrong (N → K), 15 withheld |
| 24 isolated words | 120/128 (93.75%) | 18/20 correct, cousin and deaf withheld |

The word holdout includes 102 ASL Citizen clips and 26 WLASL clips. Black, book and chair have no held-out clips. The repository samples may overlap WLASL training data. The first column uses pre-extracted features with no rejection. Neither split establishes signer independence. Similar frames or signers may appear on both sides. Early stopping also uses an internal validation subset of augmented training data. These figures cannot establish webcam accuracy.

The second column uses JPEG inputs with MediaPipe 1.5.0 on Linux. The small cropped alphabet files often fail detection. The server retries letters with padding and suppresses scores under 0.95 for letters or 0.85 for words. The replay uses one request per letter. The UI additionally requires two consecutive matching letters. The sample set informed padding and rejection choices, so treat it as a regression check. Scores are uncalibrated and an unrelated pose can still produce a confident suggestion.

## Verification

Run the server from the root, then run the following in another terminal. The replay script requires requests. The Node test uses a simulated camera and API.

```sh
python -m pip install requests
python checks/replay.py
node checks/camera.cjs
```

Before merging, test physical cameras on multiple devices with unfamiliar signers, both hands separately, different lighting, backgrounds and distances. Record correct, incorrect and withheld results per class, including false positives on unsupported signs and idle hands. Check permission denial, disconnect, tab hiding, navigation and logout. Verify the camera indicator turns off. Windows WebView2 and the packaged installer also need device testing.
