import tensorflow as tf
import pandas as pd
import numpy as np
from keras.models import Sequential as sq
from keras.layers import Conv2D as conv, MaxPool2D as pool, Flatten as fla, Dense as de, Rescaling as re, Dropout as drop
from keras.layers import RandomRotation as rr, RandomZoom as rz 
from keras.utils import image_dataset_from_directory as folder

path = "D:/BCA/BCA SEM 5/Project/ASL/asl_alphabet_train/asl_alphabet_train"
print('loading and splitting data')

train_data= folder(path, validation_split=0.2, subset='training', seed=42,image_size=(96, 96), batch_size=64)
test = folder(path, validation_split=0.2, subset='validation', seed=42,image_size=(96, 96), batch_size=64)

AUTOTUNE = tf.data.AUTOTUNE
train = train_data.prefetch(buffer_size=AUTOTUNE)
test = test.prefetch(buffer_size=AUTOTUNE)

num_classes = len(train_data.class_names)
print(f"Detected {num_classes} classes: {train_data.class_names}")

m = sq([

    rr(0.1 , input_shape=(96, 96, 3)),
    rz(0.1),

    re(1./255), 
    conv(64, (3, 3), activation='relu'),
    pool((2, 2)),
    conv(64, (3, 3), activation='relu'),
    pool((2, 2)),
    conv(128, (3, 3), activation='relu'),
    pool((2, 2)),

    fla(),

    de(128, activation='relu'),
    drop(0.5), 
    de(num_classes, activation='softmax')
])

m.compile(optimizer='adam', loss='sparse_categorical_crossentropy', metrics=['accuracy'])
m.summary()

print('Training cnn model')
history = m.fit(train, validation_data=test, epochs=15, verbose=1)

print('Evaluating dataset:')
loss, acc = m.evaluate(test, verbose=1)
print('Loss:', loss)
print('Accuracy:', acc)

m.save('asl_alphabet_upgraded.h5')