"""Проверка критериев задания отдельно от ROS."""
import math


def evaluate(samples, route, start_time, end_time, action_ok, reason=''):
    goals = route['goals']
    radius = route['goal_radius']
    times = [None] * len(goals)
    index = 0
    if start_time is None or end_time is None:
        data = []
    else:
        data = [s for s in samples if start_time <= s['time'] <= end_time]
        data.sort(key=lambda s: s['time'])

    collision_samples = 0
    for s in data:
        if s['contacts']:
            collision_samples += 1
        if index < len(goals):
            x, y = goals[index][:2]
            if math.hypot(s['x'] - x, s['y'] - y) <= radius:
                times[index] = s['time'] - start_time
                index += 1

    duration = end_time - start_time if start_time is not None and end_time is not None else None
    final_distance = None
    max_gap = None
    if data:
        final_distance = math.hypot(data[-1]['x'] - goals[-1][0],
                                    data[-1]['y'] - goals[-1][1])
        stamps = [start_time] + [s['time'] for s in data] + [end_time]
        max_gap = max(b - a for a, b in zip(stamps, stamps[1:]))
    telemetry_ok = max_gap is not None and max_gap <= 0.25
    final_ok = final_distance is not None and final_distance <= radius and telemetry_ok
    success = bool(action_ok and index == len(goals) and final_ok and
                   collision_samples == 0 and duration is not None and
                   0 <= duration <= route['time_limit'])
    return {
        'success': success,
        'reason': reason,
        'action_succeeded': action_ok,
        'duration': duration,
        'goal_times': times,
        'goals_reached': index,
        'collision_samples': collision_samples,
        'collisions': collision_samples > 0,
        'final_distance': final_distance,
        'final_in_radius': final_ok,
        'telemetry_ok': telemetry_ok,
        'max_sample_gap': max_gap,
        'sample_count': len(data),
    }
