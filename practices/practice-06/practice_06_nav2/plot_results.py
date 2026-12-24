"""Строит графики только из реально записанных результатов."""
import argparse
import csv
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml


def format_time(value):
    return '—' if value is None else f'{value:.2f}'


def plot_series(directory, readme=None):
    directory = Path(directory).resolve()
    route = yaml.safe_load((directory / 'route.yaml').read_text())
    m = yaml.safe_load((directory / 'digits_15.yaml').read_text())
    image = plt.imread(directory / m['image'])
    height, width = image.shape[:2]
    ox, oy = m['origin'][:2]
    extent = [ox, ox + width * m['resolution'], oy, oy + height * m['resolution']]
    run_dirs = sorted(p for p in directory.glob('run_*') if (p / 'summary.json').exists())
    if not run_dirs:
        raise RuntimeError('No experiment summaries')
    if len(run_dirs) > 5:
        raise RuntimeError('Expected at most 5 separate runs')
    cols = min(3, len(run_dirs))
    rows = (len(run_dirs) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5 * cols, 4.8 * rows), squeeze=False)
    goals = np.asarray(route['goals'])[:, :2]
    start = np.asarray(route['start'][:2])
    desired = np.vstack((start, goals))
    summaries = []

    for ax, run in zip(axes.flat, run_dirs):
        summary = json.loads((run / 'summary.json').read_text())
        summaries.append(summary)
        ax.imshow(image, cmap='gray', origin='upper', extent=extent, vmin=0,
                  vmax=255 if image.max() > 1 else 1)
        ax.plot(desired[:, 0], desired[:, 1], '--', color='tab:orange', label='Маршрут')
        ax.scatter(goals[:, 0], goals[:, 1], color='tab:orange', s=25, zorder=5, label='Цели')
        ax.scatter(*start, color='tab:green', marker='s', label='Старт', zorder=6)
        for i, (x, y) in enumerate(goals, 1):
            ax.annotate(str(i), (x, y), xytext=(5, 5), textcoords='offset points', fontsize=9)
        csv_path = run / 'trajectory.csv'
        if csv_path.exists():
            with csv_path.open() as f:
                samples = list(csv.DictReader(f))
            if samples:
                ax.plot([float(s['x']) for s in samples], [float(s['y']) for s in samples],
                        color='tab:blue', linewidth=1.6, label='GT')
                hit = [s for s in samples if json.loads(s['contacts'])]
                if hit:
                    ax.scatter([float(s['x']) for s in hit], [float(s['y']) for s in hit],
                               color='red', marker='x', label='Контакты')
        ax.set_title(f'Запуск {run.name[-2:]} — ' +
                     ('успешно' if summary['success'] else 'неуспешно'))
        # Фиксированный диапазон и одинаковый масштаб X/Y для каждого проезда.
        ax.set(xlim=extent[:2], ylim=extent[2:], xlabel='X, м', ylabel='Y, м')
        ax.set_aspect('equal')
        ax.legend(loc='upper right', fontsize=8)
    for ax in list(axes.flat)[len(run_dirs):]:
        ax.axis('off')
    fig.tight_layout()
    output = directory / 'trajectories.png'
    fig.savefig(output, dpi=160)
    plt.close(fig)

    status_rows = ['| Запуск | Статус | Столкновения | Время, с |',
                   '|---:|---|---|---:|']
    for i, summary in enumerate(summaries, 1):
        collision = summary.get('collisions')
        status_rows.append(f"| {i} | {'Успешно' if summary['success'] else 'Неуспешно'} | "
                           f"{'Да' if collision else 'Нет' if collision is False and summary.get('telemetry_ok') else 'Нет полных данных'} | "
                           f"{format_time(summary.get('duration'))} |")
    goal_rows = ['| Точка | Среднее время достижения, с | Число достижений |',
                 '|---:|---:|---:|']
    for i in range(len(goals)):
        values = [s['goal_times'][i] for s in summaries
                  if len(s.get('goal_times', [])) > i and s['goal_times'][i] is not None]
        # Среднее пяти — только если достигнуто во всех пяти запусках.
        average = sum(values) / len(values) if len(values) == len(summaries) else None
        goal_rows.append(f'| {i+1} | {format_time(average)} | {len(values)}/{len(summaries)} |')
    successful = sum(s['success'] for s in summaries)
    text = (f'Успешных запусков: {successful} из {len(summaries)}.\n\n' +
            '\n'.join(status_rows) + '\n\n' + '\n'.join(goal_rows))
    (directory / 'report.md').write_text(text + '\n', encoding='utf-8')
    if readme is not None:
        readme = Path(readme).resolve()
        source = readme.read_text(encoding='utf-8')
        start_tag = '<!-- RESULTS_START -->'
        end_tag = '<!-- RESULTS_END -->'
        if start_tag not in source or end_tag not in source:
            raise RuntimeError('README has no results section markers')
        image_path = os.path.relpath(output, readme.parent)
        result = f'![Траектории запусков]({image_path})\n\n{text}'
        before, tail = source.split(start_tag, 1)
        _, after = tail.split(end_tag, 1)
        readme.write_text(before + start_tag + '\n\n' + result + '\n\n' + end_tag + after,
                          encoding='utf-8')
    print(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', required=True, type=Path)
    parser.add_argument('--readme', type=Path)
    args = parser.parse_args()
    plot_series(args.results, args.readme)


if __name__ == '__main__':
    main()
