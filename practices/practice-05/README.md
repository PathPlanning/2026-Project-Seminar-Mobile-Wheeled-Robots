# SLAM робота в Webots

TurtleBot3 строит карту сцены 0 и 5 по LiDAR и колёсной одометрии. Эталон доступен в /reference_map.

Перед каждым заездом сохраните нужное значение encoderNoise в worlds/digits05.wbt и выполните блок в Docker.

~~~bash
cd "$HOME/practices_ws"
source /opt/ros/jazzy/setup.bash
PKG="$PWD/src/practice-05"
RUN=run01
CFG=slam_toolbox_params.yaml

colcon build --packages-select practice_05 &&
source install/local_setup.bash &&
shared=$(mktemp -d "${WEBOTS_SHARED_FOLDER#*:}/practice05-XXXXXX") &&
chmod 755 "$shared" &&
WEBOTS_SHARED_FOLDER="${WEBOTS_SHARED_FOLDER%%:*}/${shared##*/}:$shared" \
ROS_DOMAIN_ID=61 ros2 launch practice_05 spawn_robot.launch.py \
  bag_path:="$PKG/bags/$RUN" slam_params_file:="$PKG/config/$CFG"
~~~

| RUN | encoderNoise | CFG |
| --- | ---: | --- |
| run01 | 0.0 | slam_toolbox_params.yaml |
| run02 | 0.02 | slam_toolbox_params.yaml |
| run03 | 0.1 | slam_toolbox_params.yaml |
| run04 | 0.0 | slam_toolbox_params_tuned.yaml |

По одному заезду. После четырёх кругов дождитесь новой карты, нажмите Ctrl+C и проверьте запись через ros2 bag info.

Стандартный online_async использует сетку 0.025 м вместо 0.05 м. Экспериментальный конфиг также меняет minimum_travel_distance с 0.5 до 0.20 м и minimum_travel_heading с 0.5 до 0.15 рад. Цель — меньшее расстояние между принятыми сканами.

В MCAP пишутся /clock, /tf, /tf_static, /odom, /map и /cmd_vel для времени симуляции, траекторий, карт и начала движения.

Система координат `world` совпадает с глобальной системой координат сцены. Эталонная карта и трансформ истинной позы `world → base_link_gt` задаются в этой же системе. Таким образом, получается следующее дерево преобразований:

```text
world
├── base_link_gt
└── map
    └── odom
        └── base_link
```