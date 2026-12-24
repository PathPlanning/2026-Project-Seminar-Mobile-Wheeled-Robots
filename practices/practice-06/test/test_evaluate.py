from practice_06_nav2.evaluate import evaluate
from practice_06_nav2.geometry import distance_to_digits, obstacle_at_contact


def test_evaluate():
    route = {'goals': [[1, 0, 0], [2, 0, 0]], 'goal_radius': 0.3, 'time_limit': 10}
    samples = [{'time': i / 10, 'x': i / 10, 'y': 0, 'contacts': []}
               for i in range(21)]
    result = evaluate(samples, route, 0, 2, True)
    assert result['success']
    assert 0.7 <= result['goal_times'][0] <= 0.8
    assert 1.7 <= result['goal_times'][1] <= 1.8
    samples[10]['contacts'] = [{'obstacle': 'wall', 'point': [4, 0, 0.1]}]
    assert not evaluate(samples, route, 0, 2, True)['success']
    assert not evaluate(samples, route, 0, 2, False)['success']


def test_geometry():
    assert 0.3 < distance_to_digits(1.34, -0.15) <= 0.5
    assert obstacle_at_contact(1.34, -0.15, 0) is None
    assert obstacle_at_contact(1.0, 1.0, 0.1) == 'digit1'
    assert obstacle_at_contact(4.0, 0, 0.05) == 'wall'
