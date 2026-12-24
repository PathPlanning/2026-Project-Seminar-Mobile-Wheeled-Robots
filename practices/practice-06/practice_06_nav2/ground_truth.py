import json
import math

import numpy as np
import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.time import Time
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster
from tf_transformations import quaternion_from_matrix

from practice_06_nav2.geometry import obstacle_at_contact


class GroundTruth:
    def init(self, webots_node, properties):
        self.supervisor = webots_node.robot
        self.robot = self.supervisor.getFromDef('TURTLEBOT')
        if self.robot is None:
            raise RuntimeError('The scene must contain DEF TURTLEBOT')

        if not rclpy.ok():
            rclpy.init(args=None)
        self.node = rclpy.create_node('ground_truth')
        self.clock_publisher = self.node.create_publisher(Clock, '/clock', 10)
        self.broadcaster = TransformBroadcaster(self.node)
        self.samples = self.node.create_publisher(String, '/ground_truth/sample', 100)
        self.collision_pub = self.node.create_publisher(String, '/ground_truth/collisions', 100)

    def step(self):
        rclpy.spin_once(self.node, timeout_sec=0.0)
        sim_time = self.supervisor.getTime()
        stamp = Time(seconds=sim_time).to_msg()
        self.clock_publisher.publish(Clock(clock=stamp))

        pose = np.array(self.robot.getPose()).reshape(4, 4)
        quaternion = quaternion_from_matrix(pose)
        transform = TransformStamped()
        transform.header.stamp = stamp
        transform.header.frame_id = 'map'
        transform.child_frame_id = 'base_link_gt'
        transform.transform.translation.x = float(pose[0, 3])
        transform.transform.translation.y = float(pose[1, 3])
        transform.transform.translation.z = float(pose[2, 3])
        (transform.transform.rotation.x, transform.transform.rotation.y,
         transform.transform.rotation.z, transform.transform.rotation.w) = map(float, quaternion)
        self.broadcaster.sendTransform(transform)

        contacts = []
        # True: учитываем также контакты колес и других дочерних Solid.
        for contact in self.robot.getContactPoints(True):
            x, y, z = map(float, contact.point)
            name = obstacle_at_contact(x, y, z)
            if name is not None:
                contacts.append({'obstacle': name, 'point': [x, y, z]})

        row = {
            'time': sim_time,
            'x': float(pose[0, 3]),
            'y': float(pose[1, 3]),
            'yaw': math.atan2(pose[1, 0], pose[0, 0]),
            'contacts': contacts,
        }
        msg = String(data=json.dumps(row))
        self.samples.publish(msg)
        if contacts:
            self.collision_pub.publish(msg)
