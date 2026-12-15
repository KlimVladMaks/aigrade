# Исходники диаграмм

- `sequence-evaluation.mmd` — диаграмма последовательности (Mermaid). Рендеринг:

  ```bash
  mmdc -i docs/diagrams/sequence-evaluation.mmd -o docs/img/sequence-evaluation.png --size 1800 -b white
  ```

- Диаграммы вариантов использования, состояний, компонентов и ER-диаграмма
  строятся скриптом `tools/draw_diagrams.py` (Pillow). Результат сохраняется
  в `docs/img/`.
