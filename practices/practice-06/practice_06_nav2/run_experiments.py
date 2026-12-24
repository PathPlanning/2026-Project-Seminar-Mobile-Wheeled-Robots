"""Запускает отдельную симуляцию для каждого проезда."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

import yaml
from ament_index_python.packages import get_package_share_directory

from practice_06_nav2.check_route import check
from practice_06_nav2.plot_results import plot_series


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    for sig, timeout in [(signal.SIGINT, 15), (signal.SIGTERM, 5), (signal.SIGKILL, 3)]:
        try:
            os.killpg(process.pid, sig)
            process.wait(timeout=timeout)
            return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            pass



def cleanup_leftovers(run_id):
    marker = ('PRACTICE06_RUN_ID=' + run_id).encode()

    for sig in [signal.SIGTERM, signal.SIGKILL]:
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit():
                continue
            try:
                env = (proc / 'environ').read_bytes().split(b'\x00')
                if marker in env:
                    os.kill(int(proc.name), sig)
            except OSError:
                pass
        time.sleep(2)


def run_one(directory, route_file, profile, rviz, mode, timeout):
    directory.mkdir()
    run_id = str(time.monotonic_ns())
    env = os.environ.copy()
    env["PRACTICE06_RUN_ID"] = run_id
    launch_process = None
    runner = None
    reason = ''
    try:
        with (directory / 'launch.log').open('w') as log, (directory / 'runner.log').open('w') as runner_log:
            launch_process = subprocess.Popen(
                ['ros2', 'launch', 'practice_06_nav2', 'spawn_robot.launch.py',
                 f'profile:={profile}', f'use_rviz:={rviz}', f'mode:={mode}'],
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env,
            )
            runner = subprocess.Popen(
                ['ros2', 'run', 'practice_06_nav2', 'route_runner',
                 '--output', str(directory), '--route', str(route_file)],
                stdout=runner_log, stderr=subprocess.STDOUT, start_new_session=True, env=env,
            )
            deadline = time.monotonic() + timeout
            while runner.poll() is None:
                if launch_process.poll() is not None:
                    reason = f'launch stopped: code {launch_process.returncode}'
                    break
                if time.monotonic() > deadline:
                    reason = 'wall-clock timeout'
                    break
                time.sleep(0.5)
            if runner.poll() is not None and runner.returncode != 0:
                reason = reason or f'runner exit code {runner.returncode}'
    except Exception as e:
        reason = str(e)
    finally:
        stop_process(runner)
        stop_process(launch_process)
        cleanup_leftovers(run_id)

    summary_path = directory / 'summary.json'
    if summary_path.exists():
        summary = json.loads(summary_path.read_text())
        if reason and summary.get('success'):
            summary['success'] = False
            summary['reason'] = reason
            summary_path.write_text(json.dumps(summary, indent=2))
    else:
        summary = {'success': False, 'reason': reason or 'no result from runner',
                   'action_succeeded': False, 'collisions': None, 'duration': None,
                   'goal_times': [], 'telemetry_ok': False}
        summary_path.write_text(json.dumps(summary, indent=2))
    print(directory.name, 'SUCCESS' if summary['success'] else 'FAILED',
          summary.get('reason', ''), flush=True)
    return bool(summary['success'])


def main():
    parser = argparse.ArgumentParser(description='Run fresh Webots simulations')
    parser.add_argument('--runs', type=int, choices=[1, 5], default=5)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--profile', choices=['tuned', 'reference'], default='tuned')
    parser.add_argument('--rviz', choices=['true', 'false'], default='true')
    parser.add_argument('--mode', choices=['realtime', 'fast'], default='realtime')
    parser.add_argument('--readme', type=Path, help='Update README after a series of five')
    args = parser.parse_args()
    share = Path(get_package_share_directory('practice_06_nav2'))
    config = share / 'config'
    directory = args.results.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.glob('run_*')):
        parser.error('Results already exist. Choose a new directory to avoid overwriting them.')
    route_file = directory / 'route.yaml'
    shutil.copyfile(config / 'route.yaml', route_file)
    route = yaml.safe_load(route_file.read_text())
    check(route)
    selected = 'nav2_params.yaml' if args.profile == 'tuned' else 'nav2_reference.yaml'
    shutil.copyfile(config / selected, directory / 'nav2_used.yaml')
    shutil.copyfile(share / 'maps' / 'digits_15.pgm', directory / 'digits_15.pgm')
    shutil.copyfile(share / 'maps' / 'digits_15.yaml', directory / 'digits_15.yaml')
    (directory / 'series.json').write_text(json.dumps({
        'runs': args.runs, 'profile': args.profile, 'mode': args.mode, 'rviz': args.rviz,
        'route': route, 'wall_timeout': route['startup_timeout'] + 4 * route['time_limit'] + 30,
    }, indent=2))
    timeout = route['startup_timeout'] + 4 * route['time_limit'] + 30
    passed = 0
    for i in range(1, args.runs + 1):
        print(f'Run {i}/{args.runs}', flush=True)
        passed += int(run_one(directory / f'run_{i:02d}', route_file, args.profile,
                              args.rviz, args.mode, timeout))
        # Даём внешнему Webots завершить старую симуляцию перед новой.
        time.sleep(15)
    print(f'Passed {passed}/{args.runs}', flush=True)
    plot_series(directory, args.readme if args.runs == 5 else None)
    return 0 if passed == args.runs else 1


if __name__ == '__main__':
    raise SystemExit(main())
