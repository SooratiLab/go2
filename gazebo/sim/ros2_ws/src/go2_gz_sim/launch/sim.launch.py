"""Launch the Go2 in Gazebo Sim (gz-sim/Fortress) with ros2_control and sensors."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
    PythonExpression,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time', default=True)
    world = LaunchConfiguration('world', default='go2_world.sdf')
    headless = LaunchConfiguration('headless')

    robot_description_content = Command(
        [
            PathJoinSubstitution([FindExecutable(name='xacro')]),
            ' ',
            PathJoinSubstitution(
                [FindPackageShare('go2_gz_sim'), 'urdf', 'go2_gz.xacro']
            ),
        ]
    )
    robot_description = {
        'robot_description': ParameterValue(robot_description_content, value_type=str)
    }

    robot_controllers = PathJoinSubstitution(
        [FindPackageShare('go2_gz_sim'), 'config', 'go2_controllers.yaml']
    )

    world_path = PathJoinSubstitution(
        [FindPackageShare('go2_gz_sim'), 'worlds', world]
    )

    # Server-only mode is used by the default container so the simulation can
    # run on machines without an X server. Rendering sensors still run in the
    # Gazebo server and use Mesa unless a GPU override is selected.
    gz_args = PythonExpression([
        "'", world_path, " -r -v 2' + (' -s' if '", headless,
        "'.lower() == 'true' else '')",
    ])
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [PathJoinSubstitution([FindPackageShare('ros_gz_sim'), 'launch', 'gz_sim.launch.py'])]
        ),
        launch_arguments=[('gz_args', gz_args)],
    )

    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[robot_description, {'use_sim_time': use_sim_time}],
    )

    gz_spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        output='screen',
        arguments=['-topic', 'robot_description', '-name', 'go2', '-allow_renaming', 'true',
                   '-z', '0.4'],
    )

    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster'],
    )

    joint_trajectory_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_trajectory_controller', '--param-file', robot_controllers],
    )

    # CHAMP gait controller: turns geometry_msgs/Twist on /cmd_vel into
    # trajectory_msgs/JointTrajectory goals for joint_trajectory_controller,
    # using inverse kinematics over the URDF (vendored chvmp/champ, BSD-3).
    champ_joints_map = PathJoinSubstitution(
        [FindPackageShare('go2_gz_sim'), 'config', 'champ', 'joints.yaml']
    )
    champ_links_map = PathJoinSubstitution(
        [FindPackageShare('go2_gz_sim'), 'config', 'champ', 'links.yaml']
    )
    champ_gait_config = PathJoinSubstitution(
        [FindPackageShare('go2_gz_sim'), 'config', 'champ', 'gait.yaml']
    )

    quadruped_controller_node = Node(
        package='champ_base',
        executable='quadruped_controller_node',
        output='screen',
        parameters=[
            {'use_sim_time': use_sim_time},
            {'gazebo': True},
            {'publish_joint_states': False},   # joint_state_broadcaster already does this
            {'publish_joint_control': True},
            {'publish_foot_contacts': False},
            {'joint_controller_topic': 'joint_trajectory_controller/joint_trajectory'},
            {'urdf': ParameterValue(robot_description_content, value_type=str)},
            champ_joints_map,
            champ_links_map,
            champ_gait_config,
        ],
        remappings=[('cmd_vel/smooth', 'cmd_vel')],
    )

    # ROS2 <-> gz transport bridge: clock + sensors.
    # Left-hand topic names below MUST match the gz-side topic names declared
    # in sensors.xacro (parameter_bridge maps 1:1 by name). Final ROS-side
    # topic names are then remapped (see `remappings` below) to match the
    # public driver conventions used by livox_ros_driver2 and realsense-ros:
    #   - MID-360 point cloud: /livox/lidar
    #   - RGB-D images: /camera/color/image_raw and
    #     /camera/depth/image_rect_raw
    # This keeps logic code written against these topic names portable
    # between this sim and the real Go2 Edu robots, even though the
    # underlying sensor models are only approximations.
    bridge_args = [
        '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
        '/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
        '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
        '/livox/lidar/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
        '/camera/image@sensor_msgs/msg/Image[gz.msgs.Image',
        '/camera/depth_image@sensor_msgs/msg/Image[gz.msgs.Image',
        '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        '/camera/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
    ]

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=bridge_args,
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
        remappings=[
            ('/livox/lidar/points', '/livox/lidar'),
            ('/camera/image', '/camera/color/image_raw'),
            ('/camera/depth_image', '/camera/depth/image_rect_raw'),
            ('/camera/camera_info', '/camera/color/camera_info'),
            ('/camera/points', '/camera/depth/points'),
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('world', default_value='go2_world.sdf'),
        DeclareLaunchArgument(
            'headless',
            default_value='false',
            description='Run the Gazebo server without its graphical client',
        ),
        gz_sim,
        bridge,
        node_robot_state_publisher,
        gz_spawn_entity,
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=gz_spawn_entity,
                on_exit=[joint_state_broadcaster_spawner],
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster_spawner,
                on_exit=[joint_trajectory_controller_spawner],
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_trajectory_controller_spawner,
                on_exit=[quadruped_controller_node],
            )
        ),
    ])
