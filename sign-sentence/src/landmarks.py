import numpy as np


POSE_IDS = [0, 11, 12, 13, 14, 15, 16]
FEATURE_DIM = 154


def holistic_result_to_vector(result):
    features = []

    def add_hand(hand):
        if hand is None:
            features.extend([0.0] * (21 * 3))
            return
        for lm in hand.landmark:
            features.extend([lm.x, lm.y, lm.z])

    add_hand(result.left_hand_landmarks)
    add_hand(result.right_hand_landmarks)

    if result.pose_landmarks is None:
        features.extend([0.0] * (len(POSE_IDS) * 4))
    else:
        landmarks = result.pose_landmarks.landmark
        for idx in POSE_IDS:
            lm = landmarks[idx]
            features.extend([lm.x, lm.y, lm.z, lm.visibility])

    return np.asarray(features, dtype=np.float32)


def resample_sequence(sequence, target_length):
    sequence = np.asarray(sequence, dtype=np.float32)
    if len(sequence) == 0:
        return np.zeros((target_length, FEATURE_DIM), dtype=np.float32)
    if len(sequence) == target_length:
        return sequence
    old_idx = np.linspace(0, 1, num=len(sequence))
    new_idx = np.linspace(0, 1, num=target_length)
    out = np.zeros((target_length, sequence.shape[1]), dtype=np.float32)
    for dim in range(sequence.shape[1]):
        out[:, dim] = np.interp(new_idx, old_idx, sequence[:, dim])
    return out


def normalize_sequence(sequence):
    seq = np.asarray(sequence, dtype=np.float32).copy()
    # Normalize x/y around pose shoulder center when available. Keep zeros as missing values.
    pose_start = 21 * 3 * 2
    left_shoulder = pose_start + 1 * 4
    right_shoulder = pose_start + 2 * 4
    centers = []
    scales = []
    for frame in seq:
        lx, ly = frame[left_shoulder], frame[left_shoulder + 1]
        rx, ry = frame[right_shoulder], frame[right_shoulder + 1]
        if lx != 0 and rx != 0:
            cx, cy = (lx + rx) / 2.0, (ly + ry) / 2.0
            scale = max(((lx - rx) ** 2 + (ly - ry) ** 2) ** 0.5, 1e-3)
        else:
            xs = frame[0::3]
            ys = frame[1::3]
            visible = (xs != 0) | (ys != 0)
            if visible.any():
                cx, cy = float(xs[visible].mean()), float(ys[visible].mean())
                scale = max(float(xs[visible].std() + ys[visible].std()), 1e-3)
            else:
                cx, cy, scale = 0.0, 0.0, 1.0
        centers.append((cx, cy))
        scales.append(scale)

    for i, frame in enumerate(seq):
        cx, cy = centers[i]
        scale = scales[i]
        # hand x/y positions
        for start in (0, 21 * 3):
            for j in range(21):
                x_i = start + j * 3
                y_i = x_i + 1
                if frame[x_i] != 0 or frame[y_i] != 0:
                    frame[x_i] = (frame[x_i] - cx) / scale
                    frame[y_i] = (frame[y_i] - cy) / scale
                    frame[x_i + 2] = frame[x_i + 2] / scale
        # pose x/y/z positions
        for j in range(len(POSE_IDS)):
            x_i = pose_start + j * 4
            y_i = x_i + 1
            if frame[x_i] != 0 or frame[y_i] != 0:
                frame[x_i] = (frame[x_i] - cx) / scale
                frame[y_i] = (frame[y_i] - cy) / scale
                frame[x_i + 2] = frame[x_i + 2] / scale
    return seq
