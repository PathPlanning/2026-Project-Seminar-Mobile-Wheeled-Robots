"""Проверяем расположение точек без запуска Webots."""
import math
from pathlib import Path

import yaml

from practice_06_nav2.geometry import distance_to_digits


def check(route, robot_radius=0.16):
    assert len(route['goals']) >= 4
    assert route['goal_radius'] >= 0.25
    pts = route['goals']
    assert len(set(tuple(g[:2]) for g in pts)) == len(pts), 'Goals must be distinct'
    print('Goal  x       y       distance to digit, m')
    for i, (x, y, _) in enumerate(pts, 1):
        d = distance_to_digits(x, y)
        print(f'{i:3} {x:7.2f} {y:7.2f}  {d:7.3f}')
        assert robot_radius < d <= 0.5
        assert abs(x) < 4 - robot_radius and abs(y) < 4 - robot_radius
    start = route['start']
    assert math.hypot(start[0] - pts[-1][0], start[1] - pts[-1][1]) <= 0.5
    assert distance_to_digits(*start[:2]) > robot_radius
    print('Route geometry OK')


def main():
    from ament_index_python.packages import get_package_share_directory
    route = yaml.safe_load((Path(get_package_share_directory(
        'practice_06_nav2')) / 'config' / 'route.yaml').read_text())
    check(route)
