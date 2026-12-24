import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, TimerAction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context):
    package_dir = get_package_share_directory('practice_06_nav2')
    profile = LaunchConfiguration('profile').perform(context)
    if profile not in ('tuned', 'reference'):
        raise ValueError('profile must be tuned or reference')
    filename = 'nav2_params.yaml' if profile == 'tuned' else 'nav2_reference.yaml'
    params = os.path.join(package_dir, 'config', filename)
    tree_dir = os.path.join(package_dir, 'behavior_trees')

    def nav_node(package, executable, name, extra=None, remappings=None):
        config = {'use_sim_time': True}
        if extra:
            config.update(extra)
        return Node(package=package, executable=executable, name=name,
                    output='screen', parameters=[params, config],
                    remappings=remappings or [])

    map_server = nav_node('nav2_map_server', 'map_server', 'map_server', {
        'yaml_filename': os.path.join(package_dir, 'maps', 'digits_15.yaml')
    })
    amcl = nav_node('nav2_amcl', 'amcl', 'amcl')
    controller = nav_node('nav2_controller', 'controller_server', 'controller_server',
                          remappings=[('cmd_vel', '/cmd_vel')])
    planner = nav_node('nav2_planner', 'planner_server', 'planner_server')
    behavior = nav_node('nav2_behaviors', 'behavior_server', 'behavior_server',
                        remappings=[('cmd_vel', '/cmd_vel')])
    navigator = nav_node('nav2_bt_navigator', 'bt_navigator', 'bt_navigator', {
        'default_nav_to_pose_bt_xml': os.path.join(
            tree_dir, 'navigate_to_pose_w_replanning_and_recovery.xml'),
        'default_nav_through_poses_bt_xml': os.path.join(
            tree_dir, 'navigate_through_poses_w_replanning_and_recovery.xml'),
    })
    localization_manager = Node(
        package='nav2_lifecycle_manager', executable='lifecycle_manager',
        name='lifecycle_manager_localization', output='screen',
        parameters=[{'use_sim_time': True, 'autostart': True,
                     'node_names': ['map_server', 'amcl']}],
    )
    navigation_manager = Node(
        package='nav2_lifecycle_manager', executable='lifecycle_manager',
        name='lifecycle_manager_navigation', output='screen',
        parameters=[{'use_sim_time': True, 'autostart': True,
                     'node_names': ['controller_server', 'planner_server',
                                    'behavior_server', 'bt_navigator']}],
    )
    return [map_server, amcl, localization_manager, controller, planner,
            behavior, navigator, TimerAction(period=8.0, actions=[navigation_manager])]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('profile', default_value='tuned'),
        OpaqueFunction(function=launch_setup),
    ])
