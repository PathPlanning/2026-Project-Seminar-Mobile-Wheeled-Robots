# Навигация TurtleBot3 в Webots с помощью Nav2

Пример запускает TurtleBot3 Burger на площадке с тремя коробками из `example_webots_localization`. Робот локализуется с помощью AMCL по заранее подготовленной карте и данным LiDAR. Nav2 строит путь к заданной цели и управляет движением робота.

Подготовка, сборка и запуск примера:

```bash
colcon build --packages-select example_webots_nav2
source install/setup.bash
ros2 launch example_webots_nav2 spawn_robot.launch.py
```
Чтобы запустить пример без RViz:

```bash
ros2 launch example_webots_nav2 spawn_robot.launch.py use_rviz:=false
```

Локализация и навигация запускаются штатным `bringup_launch.py` из `nav2_bringup`. Помимо необходимых для базовой навигации компонент bringup также запускает collision monitor, velocity smoother, smoother server, route server, docking server и waypoint follower. Эти компоненты запускаются, но не все используются. 
