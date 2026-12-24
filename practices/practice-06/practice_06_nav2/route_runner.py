import argparse
import csv
import json
import math
import time
from pathlib import Path

import rclpy
import yaml
from action_msgs.msg import GoalStatus
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateThroughPoses
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener, TransformException

from practice_06_nav2.evaluate import evaluate


class RouteRunner(Node):
    def __init__(self, route):
        super().__init__('route_runner', parameter_overrides=[
            Parameter('use_sim_time', value=True)
        ])
        self.route = route
        self.client = ActionClient(self, NavigateThroughPoses, '/navigate_through_poses')
        self.tf = Buffer(node=self)
        self.listener = TransformListener(self.tf, self)
        self.states = [
            self.create_client(GetState, '/' + name + '/get_state')
            for name in ['map_server', 'amcl', 'controller_server',
                         'planner_server', 'behavior_server', 'bt_navigator']
        ]
        self.sub = self.create_subscription(String, '/ground_truth/sample', self.on_sample, 100)
        self.samples = []
        self.latest = None
        self.start_time = None
        self.end_time = None
        self.action_ok = False
        self.action_status = None
        self.error_code = None
        self.reason = ''
        self.goal_handle = None

    def on_sample(self, msg):
        row = json.loads(msg.data)
        self.latest = row
        if self.start_time is not None and row['time'] >= self.start_time:
            self.samples.append(row)

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def wait_ready(self):
        deadline = time.monotonic() + self.route['startup_timeout']
        last = 'waiting for GT and Nav2'
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.latest is None or self.now() <= 0 or not self.client.server_is_ready():
                continue
            active = True
            for client in self.states:
                if not client.service_is_ready():
                    active = False
                    break
                future = client.call_async(GetState.Request())
                rclpy.spin_until_future_complete(self, future, timeout_sec=0.5)
                if not future.done() or future.result() is None or future.result().current_state.id != 3:
                    active = False
                    break
            if not active:
                last = 'Nav2 lifecycle nodes not active'
                time.sleep(0.3)
                continue

            # Проверяем начальную позу и то, что AMCL уже публикует map -> base_link.
            x, y, yaw = self.route['start']
            if math.hypot(self.latest['x'] - x, self.latest['y'] - y) > 0.15:
                last = 'GT start pose differs from the scene start'
                continue
            yaw_error = math.atan2(math.sin(self.latest['yaw'] - yaw),
                                   math.cos(self.latest['yaw'] - yaw))
            if abs(yaw_error) > 0.25:
                last = 'GT initial orientation differs'
                continue
            try:
                tf = self.tf.lookup_transform('map', 'base_link', Time())
            except TransformException:
                last = 'no map -> base_link transform yet'
                continue
            t = tf.transform.translation
            if math.hypot(t.x - self.latest['x'], t.y - self.latest['y']) > 0.25:
                last = 'AMCL pose differs from GT'
                continue
            return
        raise RuntimeError('Startup timeout: ' + last)

    def cancel(self):
        if self.goal_handle is not None and self.goal_handle.accepted and rclpy.ok():
            try:
                future = self.goal_handle.cancel_goal_async()
                rclpy.spin_until_future_complete(self, future, timeout_sec=3.0)
            except Exception:
                pass

    def run(self):
        self.get_logger().info('Waiting for Webots and Nav2...')
        self.wait_ready()
        goal = NavigateThroughPoses.Goal()
        for x, y, yaw in self.route['goals']:
            pose = PoseStamped()
            pose.header.frame_id = 'map'
            pose.header.stamp = self.get_clock().now().to_msg()
            pose.pose.position.x = float(x)
            pose.pose.position.y = float(y)
            pose.pose.orientation.z = math.sin(yaw / 2)
            pose.pose.orientation.w = math.cos(yaw / 2)
            goal.poses.append(pose)

        self.start_time = self.now()
        start_wall = time.monotonic()
        future = self.client.send_goal_async(goal)
        self.get_logger().info(f'Sent {len(goal.poses)} goals in one NavigateThroughPoses action')

        def overtime():
            return (self.now() - self.start_time > self.route['time_limit'] or
                    time.monotonic() - start_wall > self.route['time_limit'] * 4)

        try:
            while rclpy.ok() and not future.done() and not overtime():
                rclpy.spin_once(self, timeout_sec=0.1)
            if not future.done():
                self.reason = 'timeout waiting for goal acceptance'
                return
            self.goal_handle = future.result()
            if self.goal_handle is None or not self.goal_handle.accepted:
                self.reason = 'goal rejected'
                return

            result = self.goal_handle.get_result_async()
            while rclpy.ok() and not result.done() and not overtime():
                rclpy.spin_once(self, timeout_sec=0.1)
            if not result.done():
                self.reason = 'navigation timeout'
                self.end_time = self.now()
                self.cancel()
                return
            response = result.result()
            self.end_time = self.now()
            self.action_status = response.status
            self.error_code = getattr(response.result, 'error_code', 0)
            self.action_ok = (response.status == GoalStatus.STATUS_SUCCEEDED and
                              self.error_code == 0)
            self.reason = 'action finished' if self.action_ok else 'action failed'
            # Досчитываем сообщения, которые были опубликованы к моменту результата.
            deadline = time.monotonic() + 0.3
            while rclpy.ok() and time.monotonic() < deadline:
                rclpy.spin_once(self, timeout_sec=0.02)
        finally:
            if self.end_time is None:
                self.end_time = self.now()

    def save(self, directory):
        summary = evaluate(self.samples, self.route, self.start_time, self.end_time,
                           self.action_ok, self.reason)
        summary.update({'action_status': self.action_status, 'error_code': self.error_code,
                        'start_time': self.start_time, 'end_time': self.end_time,
                        'time_limit': self.route['time_limit'], 'goal_radius': self.route['goal_radius']})
        with (directory / 'trajectory.csv').open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['time', 'elapsed', 'x', 'y', 'yaw', 'contacts'])
            for row in sorted(self.samples, key=lambda s: s['time']):
                if self.start_time <= row['time'] <= self.end_time:
                    writer.writerow([row['time'], row['time'] - self.start_time,
                                     row['x'], row['y'], row['yaw'], json.dumps(row['contacts'])])
        (directory / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False))
        return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--route', type=Path, default=Path(get_package_share_directory(
        'practice_06_nav2')) / 'config' / 'route.yaml')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    route = yaml.safe_load(args.route.read_text())
    rclpy.init()
    node = RouteRunner(route)
    try:
        node.run()
    except Exception as e:
        node.reason = str(e)
        node.get_logger().error(node.reason)
        if node.start_time is not None:
            node.end_time = node.now()
        node.cancel()
    finally:
        summary = node.save(args.output)
        print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
        node.destroy_node()
        rclpy.try_shutdown()
    return 0 if summary['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
