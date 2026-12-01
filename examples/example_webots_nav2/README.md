# Навигация TurtleBot3 в Webots с помощью Nav2

Пример запускает TurtleBot3 Burger на площадке с тремя коробками из `example_webots_localization`. Робот локализуется с помощью AMCL по заранее подготовленной карте и данным LiDAR. Nav2 строит путь к заданной цели и управляет движением робота.

Перед запуском соберите пакет из корня рабочего пространства и подключите окружение:

```bash
colcon build --packages-select example_webots_nav2
source install/setup.bash
```

## Запуск

```bash
ros2 launch example_webots_nav2 spawn_robot.launch.py [mode:=realtime] [use_sim_time:=true/false] [use_rviz:=true/false]
```

Параметры:

- **`mode`** — режим запуска Webots. Значение по умолчанию: `realtime`.
- **`use_sim_time`** — использование времени симуляции: `true` или `false`. По умолчанию: `true`.
- **`use_rviz`** — запуск RViz: `true` или `false`. По умолчанию: `true`.

## Примеры

Запуск со стандартными параметрами: сцена с тремя коробками, локализация AMCL, навигация Nav2 и RViz:

```bash
ros2 launch example_webots_nav2 spawn_robot.launch.py
```

Запуск без RViz:

```bash
ros2 launch example_webots_nav2 spawn_robot.launch.py use_rviz:=false
```

Дождитесь загрузки Webots, подключения контроллеров и активации Nav2. AMCL автоматически получает начальную догадку, соответствующую стартовой позе робота в сцене: `x = 1 м`, `y = 0 м`, `yaw = π/2`. При изменении начальной позы в сцене измените её и в `config/nav2_params.yaml`, либо задайте позу через **2D Pose Estimate** в RViz.

Выберите инструмент **Nav2 Goal** в RViz и укажите позицию и ориентацию цели на свободном участке карты. Например, можно задать цель около `(1.0, 1.0)` м. Робот начнёт движение после построения пути. Текущий путь показан в RViz; отображение локальной и глобальной карт стоимости можно включить в панели Displays. Истинная поза супервизора доступна через TF `map → base_link_gt`.

Также можно отправить пример цели из другого терминала, подключив окружение рабочего пространства:

```bash
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 1.0, y: 1.0}, orientation: {z: 0.70710678, w: 0.70710678}}}}"
```

## Устройство примера

Локализация и навигация запускаются штатным `bringup_launch.py` из `nav2_bringup`. Эталонная карта находится в `maps/three_boxes.yaml` и публикуется в `/map`.

Штатный bringup запускается с `autostart:=true`. Его lifecycle manager активируют `map_server`, AMCL, `planner_server` с Navfn, `controller_server` с DWB, `behavior_server`, `bt_navigator` и остальные стандартные серверы. Локальная и глобальная карты стоимости создаются внутри серверов контроллера и планировщика соответственно. `behavior_server` необходим стандартному дереву для действий восстановления: разворота, движения назад и ожидания.

Штатный bringup также запускает collision monitor, velocity smoother, smoother server, route server, docking server и waypoint follower. Они запускаются, но не все используются деревом `NavigateToPose`. Collision monitor отключён параметром `enabled: false`; настроенная по умолчанию зона `FootprintApproach` также отключена параметром `enabled: False`. Поэтому этот сервер передаёт команды без проверки столкновений. Задайте его параметры и включите зону, если хотите исследовать его работу.

Параметры находятся в `config/nav2_params.yaml`: за основу взяты параметры `nav2_bringup` для ROS Jazzy, параметры DWB — из конфигурации TurtleBot3 Burger. Для этой модели заданы радиус робота (`0.1` м) и начальная поза AMCL; линейная скорость DWB и velocity smoother ограничена `0.18` м/с. Штатный bringup перенаправляет команды контроллера Nav2 и сервера действий восстановления в `/cmd_vel_nav`. Затем они проходят через velocity smoother и collision monitor в `/cmd_vel`, на который подписан колёсный контроллер Webots. Все компоненты этой цепочки используют `geometry_msgs/msg/TwistStamped`.

`behavior_trees/navigate_to_pose_w_replanning_and_recovery.xml` и `behavior_trees/navigate_through_poses_w_replanning_and_recovery.xml` — локальные копии стандартных деревьев Nav2. Пути к ним задаются параметрами `default_nav_to_pose_bt_xml` и `default_nav_through_poses_bt_xml` в `config/nav2_params.yaml`. Launch-файл передаёт YAML в `nav2_bringup`, который разворачивает `$(find-pkg-share example_webots_nav2)` в путь к установленному пакету. Дерево `navigate_to_pose` периодически перепланирует путь и использует действия восстановления при ошибках. Можно изменить XML или указать путь к другому дереву в этих параметрах.

Система `map` совпадает с глобальной системой сцены. AMCL публикует `map → odom`, колёсный контроллер — `odom → base_link`, а супервизор — отдельную ветку `map → base_link_gt`:

```text
map
├── base_link_gt
└── odom
    └── base_link
```

Для завершения примера нажмите `Ctrl+C` в терминале с launch-файлом.
