from launch import LaunchDescription
from launch.actions import OpaqueFunction
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def launch_setup(context, *args, **kwargs):
    package_name = "labubu_38cm_description"

    rviz_config_file = PathJoinSubstitution(
        [FindPackageShare(package_name), "rviz", "view_robot.rviz"]
    )

    robot_urdf_file = PathJoinSubstitution(
        [FindPackageShare(package_name), "urdf", "main.urdf"]
    )
    with open(robot_urdf_file.perform(context), "r", encoding="utf-8") as f:
        robot_description = {"robot_description": f.read()}

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="screen",
        parameters=[robot_description],
    )

    joint_state_publisher_gui = Node(
        package="joint_state_publisher_gui",
        executable="joint_state_publisher_gui",
        name="joint_state_publisher_gui",
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        arguments=["-d", rviz_config_file],
        output="screen",
    )

    return [
        robot_state_publisher,
        joint_state_publisher_gui,
        rviz,
    ]


def generate_launch_description():
    return LaunchDescription([OpaqueFunction(function=launch_setup)])
