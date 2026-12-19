import numpy as np
import os
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
from tensorflow.keras.callbacks import EarlyStopping
from sklearn.model_selection import train_test_split
from tensorflow.keras.utils import to_categorical
import json

# --- Configuration ---
DATA_PATH = r'D:\BCA\SEM-5\project\dataset\LSTM_Dataset'
MODEL_SAVE_PATH = r'D:\BCA\SEM-5\project\code\model\asl_lstm_model.h5'
CLASS_NAMES_PATH = r'D:\BCA\SEM-5\project\code\model\lstm_class_names.json'

SEQUENCE_LENGTH = 30
FEATURE_LENGTH = 126 # 63 (left) + 63 (right)

def main():
    print("Scanning extracted dataset...")
    if not os.path.exists(DATA_PATH):
        print(f"Error: {DATA_PATH} not found. Run preprocess_wlasl.py first!")
        return

    # Dynamically find which actions were successfully extracted
    actions = [d for d in os.listdir(DATA_PATH) if os.path.isdir(os.path.join(DATA_PATH, d))]
    actions = np.array(actions)
    
    if len(actions) == 0:
        print("Error: No data found inside LSTM_Dataset.")
        return
        
    print(f"Found {len(actions)} classes: {actions}")

    label_map = {label:num for num, label in enumerate(actions)}
    sequences, labels = [], []
    
    for action in actions:
        action_path = os.path.join(DATA_PATH, action)
        # Count how many video sequences exist for this word
        sequence_folders = [s for s in os.listdir(action_path) if os.path.isdir(os.path.join(action_path, s))]
        
        for seq_folder in sequence_folders:
            window = []
            for frame_num in range(SEQUENCE_LENGTH):
                try:
                    res = np.load(os.path.join(action_path, seq_folder, f"{frame_num}.npy"))
                    window.append(res)
                except FileNotFoundError:
                    pass
            if len(window) == SEQUENCE_LENGTH:
                sequences.append(window)
                labels.append(label_map[action])
            else:
                print(f"Skipping incomplete sequence: {action} - {seq_folder}")
                
    if not sequences:
        print(f"Error: No valid full sequences found. Check your dataset!")
        return

    X = np.array(sequences)
    y = to_categorical(labels).astype(int)
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.1, random_state=42)
    
    print(f"Training data shape: {X.shape}")
    print("Building LSTM Model...")
    
    model = Sequential([
        LSTM(64, return_sequences=True, activation='relu', input_shape=(SEQUENCE_LENGTH, FEATURE_LENGTH)),
        tf.keras.layers.Dropout(0.2),
        LSTM(128, return_sequences=True, activation='relu'),
        tf.keras.layers.Dropout(0.2),
        LSTM(64, return_sequences=False, activation='relu'),
        tf.keras.layers.Dropout(0.2),
        Dense(64, activation='relu'),
        Dense(32, activation='relu'),
        Dense(actions.shape[0], activation='softmax')
    ])
    
    model.compile(optimizer='Adam', loss='categorical_crossentropy', metrics=['categorical_accuracy'])
    
    early_stop = EarlyStopping(monitor='val_loss', patience=15, restore_best_weights=True)
    
    print("Training Model...")
    model.fit(X_train, y_train, epochs=200, validation_data=(X_test, y_test), callbacks=[early_stop])
    
    print("Evaluating Model...")
    loss, accuracy = model.evaluate(X_test, y_test)
    print(f"Test Accuracy: {accuracy:.4f}")
    
    model.save(MODEL_SAVE_PATH)
    print(f"Model saved to {MODEL_SAVE_PATH}")
    
    with open(CLASS_NAMES_PATH, 'w') as f:
        json.dump(actions.tolist(), f)
    print(f"Class names saved to {CLASS_NAMES_PATH}")

if __name__ == '__main__':
    main()
