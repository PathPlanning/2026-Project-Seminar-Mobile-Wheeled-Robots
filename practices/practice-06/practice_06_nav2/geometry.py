"""Размеры препятствий взяты из Digit1.proto и Digit5.proto."""

# Имя, центр x, центр y, ширина, длина
DIGIT_BOXES = [
    ('digit1', 0.0, 1.0, 2.0, 0.4),
    ('digit1', 0.4, 1.4, 0.4, 0.4),
    ('digit1', -0.8, 1.0, 0.4, 1.2),
    ('digit5', 0.8, -1.0, 0.4, 1.2),
    ('digit5', 0.4, -0.6, 0.4, 0.4),
    ('digit5', 0.0, -1.0, 0.4, 1.2),
    ('digit5', -0.4, -1.4, 0.4, 0.4),
    ('digit5', -0.8, -1.0, 0.4, 1.2),
]


def distance_to_digits(x, y):
    import math
    distances = []
    for _, cx, cy, sx, sy in DIGIT_BOXES:
        dx = max(abs(x - cx) - sx / 2, 0.0)
        dy = max(abs(y - cy) - sy / 2, 0.0)
        distances.append(math.hypot(dx, dy))
    return min(distances)


def obstacle_at_contact(x, y, z):
    # Контакт колеса с полом обычно имеет z=0. Он не считается
    # столкновением, пока точка не лежит на самом препятствии.
    # Небольшой допуск нужен для погрешности физического движка.
    eps = 0.005
    if abs(x) >= 4.0 - eps or abs(y) >= 4.0 - eps:
        return 'wall'
    for name, cx, cy, sx, sy in DIGIT_BOXES:
        if (abs(x - cx) <= sx / 2 + eps and
                abs(y - cy) <= sy / 2 + eps and -eps <= z <= 0.4 + eps):
            return name
    return None
