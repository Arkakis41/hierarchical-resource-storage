# Hierarchical Resource Storage

**In-memory hierarchical storage implemented in Python 3.12 | Coursework, option 5.7**

A command-line model of a hierarchical resource store for game projects. It represents directories and files in memory and supports creating, reading, listing, removing, moving, and searching resources. Each directory stores its direct children in a custom AVL tree, providing deterministic logarithmic lookup and ordered traversal.

This is an educational data-structures project. It does **not** operate on the host operating system's filesystem and does not persist data between program runs.

---

## Содержание

- [О проекте](#о-проекте)
- [Возможности](#возможности)
- [Структура данных](#структура-данных)
- [Оценки сложности](#оценки-сложности)
- [Формат ввода](#формат-ввода)
- [Запуск](#запуск)
- [Тестирование и исследование](#тестирование-и-исследование)
- [Ограничения](#ограничения)
- [Структура репозитория](#структура-репозитория)
- [English version](#english-version)

## О проекте

Цель работы — разработать модель иерархического хранилища игровых ресурсов в оперативной памяти и самостоятельно выбрать структуры данных, обеспечивающие эффективную работу с путями и содержимым каталогов.

Хранилище состоит из каталогов и файлов. Каталоги образуют иерархию, а файл содержит один текстовый токен. Программа поддерживает операции создания, чтения, просмотра, удаления, перемещения и поиска объектов.

Проект написан на Python 3.12. Основные структуры данных и алгоритмы реализованы самостоятельно. В предметной логике не используются готовые деревья, словари или сортировки; списки применяются как индексируемые массивы для хранения компонентов путей, результатов поиска и буфера сортировки.

## Возможности

| Команда | Назначение | Успешный ответ |
|---|---|---|
| `MKDIR path` | Создать каталог | `OK` |
| `PUT path text` | Создать файл или заменить его содержимое | `OK` |
| `GET path` | Прочитать содержимое файла | `VALUE text` |
| `LS path` | Вывести непосредственных потомков каталога в лексикографическом порядке | `ITEMS k` и список объектов |
| `RM path` | Удалить объект вместе со всем поддеревом | `OK` |
| `MV src dst` | Переместить или переименовать объект | `OK` |
| `FIND name` | Найти все объекты с точным совпадением имени | `ITEMS m` и список полных путей |

Дополнительно предусмотрены два режима запуска:

- Режим `1` — обработка заданного количества команд.
- Режим `6` — вывод справки.

## Структура данных

Основная идея — **иерархия узлов с родительскими ссылками и отдельное AVL-дерево непосредственных детей в каждом каталоге**.

### `AvlNode`

Представляет файл или каталог и одновременно является узлом AVL-дерева своего родителя. Хранит имя и тип объекта, ссылку на родительский каталог, содержимое файла, AVL-дерево детей для каталога, ссылки на левого и правого потомков AVL-дерева и высоту узла.

### `AvlTree`

Самостоятельная реализация AVL-дерева поиска. Поддерживает вставку, поиск, удаление, симметричный обход, вычисление высоты, балансировку и одинарные/двойные повороты.

### `FileSystem`

Управляет корневым каталогом `/`, разбором абсолютных путей и командами хранилища. При перемещении `MV` перемещается сам узел: его поддерево не копируется. Родительская ссылка позволяет проверить, не пытается ли пользователь переместить каталог внутрь самого себя или собственного потомка.

### Почему AVL-деревья

В пояснительной записке сравниваются три подхода: AVL-дерево детей в каждом каталоге, хеш-таблица детей и плоская таблица полных путей. AVL-дерево выбрано из-за гарантированной высоты `O(log s)`, упорядоченного обхода без отдельной сортировки для `LS` и возможности перемещать поддерево без его полного обхода.

## Оценки сложности

Обозначения: `h` — количество компонентов пути; `L` — максимальная длина компонента имени; `s` — максимальное число непосредственных детей каталога; `k` — число элементов, выводимых командой `LS`; `r` — число объектов в удаляемом поддереве; `m` — число совпадений команды `FIND`; `n` — общее число объектов в хранилище.

| Операция | Временная сложность |
|---|---|
| `MKDIR`, `PUT`, `GET` | `O(h · L · log(s + 2))` |
| `LS` | `O(h · L · log(s + 2) + k · L)` |
| `RM` | `O(h · L · log(s + 2) + r)` |
| `MV` | `O(h · L · log(s + 2))`, не зависит от размера перемещаемого поддерева |
| `FIND` | `O(n + m · h · L + m · log(m + 2) · h · L)` |

Память хранилища — `O(n + суммарная длина имён и содержимого)`. Полные пути не хранятся постоянно: они восстанавливаются по родительским ссылкам при выполнении `FIND`.

## Формат ввода

В начале программа печатает заголовок курсовой работы.

Для обычного режима передаются:

1. `1` — номер режима;
2. количество команд `q`;
3. ровно `q` строк с командами.

Пример:

```text
1
7
MKDIR /a
PUT /a/x hello
MKDIR /b
MV /a/x /b/y
LS /b
GET /b/y
FIND y
```

Пример результата:

```text
Course work for option 5.7, created by Aleksey Banin.
OK
OK
OK
OK
ITEMS 1
F y
VALUE hello
ITEMS 1
/b/y
```

Для справки достаточно передать режим `6`.

### Ограничения входных данных

- Пути должны быть абсолютными и начинаться с `/`.
- Длина пути — не более 1024 символов; глубина — не более 64 компонентов.
- Имена и содержимое — токены длиной от 1 до 64 символов.
- Допустимые символы токенов: `A-Z`, `a-z`, `0-9`, `_`, `-`.
- Пробелы внутри содержимого файла не поддерживаются.
- Сравнение имён чувствительно к регистру и соответствует лексикографическому порядку ASCII.

## Запуск

Требуется Python 3.12. В основной программе используются только стандартные средства Python; установка сторонних пакетов для запуска не нужна.

Из корня репозитория:

```bash
python3 src/main.py
```

В Linux/macOS можно передать команды через стандартный ввод:

```bash
python3 src/main.py <<'COMMANDS'
1
4
MKDIR /assets
PUT /assets/texture grass
LS /assets
GET /assets/texture
COMMANDS
```

## Тестирование и исследование

В пояснительной записке описаны:

- 67 успешных тестовых прогонов, включая проверку AVL-вставки и удаления, граничных условий, приоритетов ошибок и случайных последовательностей команд;
- сравнение случайных последовательностей с независимой эталонной моделью;
- проверка предельных сценариев, включая хранилище порядка 100 000 объектов;
- экспериментальное измерение времени для размеров от 100 до 5000 объектов с фиксированным seed `20261213` и пятью повторами;
- измерение памяти с помощью `tracemalloc`.

По результатам исследования, приведённым в отчёте, для смешанного хранилища примерно из 5000 объектов расход памяти составил около 241 байта на объект. Для структур с большим количеством каталогов показатель был выше — около 261 байта на объект. В эксперименте время `MV` практически не зависело от размера перемещаемого поддерева.

В репозитории также находятся автоматические тесты, скрипт экспериментального исследования, результаты измерений и визуализатор внутренних состояний. Это позволяет отдельно проверять корректность операций, повторять исследование производительности и наглядно наблюдать за изменениями иерархии и AVL-деревьев.

Запуск тестов из корня репозитория:

```bash
python3 -m pytest -v
```

Запуск визуализатора из корня репозитория:

```bash
python3 -m visualizator.visualize_filesystem
```

Скрипт исследования производительности находится в `benchmark/benchmark.py`, результаты измерений — в `benchmark/results/`, а отдельное описание исследования — в `docs/performance-study.md`.

## Ограничения

- Хранилище существует только в оперативной памяти; после завершения программы состояние теряется.
- Содержимое файла — один токен, а не произвольный текст с пробелами.
- Обходы и некоторые операции реализованы рекурсивно.
- Указанный в задании общий предел суммарной длины имён и содержимого рассматривается в отчёте как ограничение входных данных и отдельно не контролируется программой.
- В представленном `main.py` ограничивается число команд во входном пакете, но нет отдельного счётчика общего количества созданных объектов. Поэтому строгий контроль предела в 100 000 объектов стоит добавить перед тем, как заявлять о нём как о проверяемом ограничении самой программы.

## Структура репозитория

```text
hierarchical-resource-storage/
├── src/
│   └── main.py
│
├── tests/
│   └── test_filesystem.py
│
├── benchmark/
│   ├── benchmark.py
│   └── results/
│
├── visualizator/
│   ├── visualize_filesystem.py
│   └── scenario.txt
│
├── docs/
│   └── performance-study.md
│
├── README.md
└── .gitignore
```

---

# English Version

# Hierarchical Resource Storage

**In-memory hierarchical storage implemented in Python 3.12 | Coursework, option 5.7**

A command-line model of a hierarchical resource store for game projects. It represents directories and files in memory and supports creating, reading, listing, removing, moving, and searching resources. Each directory stores its direct children in a custom AVL tree, providing deterministic logarithmic lookup and ordered traversal.

This is an educational data-structures project. It does **not** operate on the host operating system's filesystem and does not persist data between program runs.

## Overview

The goal of this coursework was to design an in-memory hierarchical storage model for game resources and select data structures that provide efficient path operations and ordered directory listings.

The storage consists of directories and files. Directories form a hierarchy, while each file stores a single text token. The application implements seven commands: `MKDIR`, `PUT`, `GET`, `LS`, `RM`, `MV`, and `FIND`.

The program also provides mode `1` for command processing and mode `6` for help output.

## Data Structure Design

The core design combines **a hierarchy of nodes with parent links and a separate AVL tree of direct children for every directory**.

- `AvlNode` represents a file or directory. It stores the object's name and type, its parent directory, file content, child tree (for directories), AVL links, and node height.
- `AvlTree` is a custom AVL search tree implementing insertion, lookup, removal, in-order traversal, height updates, and rotations.
- `FileSystem` manages the root directory `/`, absolute path parsing, and all storage commands.

The coursework compares this design with per-directory hash tables and a flat table of full paths. AVL trees were selected because they provide a deterministic `O(log s)` height, ordered traversal without an extra sort for `LS`, and subtree moves that do not require copying or visiting every descendant.

## Complexity

Let `h` be path depth, `L` the maximum name-component length, `s` the maximum number of children in a directory, `k` the number of entries returned by `LS`, `r` the number of objects removed by `RM`, `m` the number of matches returned by `FIND`, and `n` the total number of objects.

| Operation | Time complexity |
|---|---|
| `MKDIR`, `PUT`, `GET` | `O(h · L · log(s + 2))` |
| `LS` | `O(h · L · log(s + 2) + k · L)` |
| `RM` | `O(h · L · log(s + 2) + r)` |
| `MV` | `O(h · L · log(s + 2))`, independent of the moved subtree size |
| `FIND` | `O(n + m · h · L + m · log(m + 2) · h · L)` |

Storage memory is `O(n + total length of names and file contents)`. Full paths are not stored persistently; they are reconstructed through parent links when `FIND` produces results.

## Input Format

The application prints a coursework banner at startup. For normal command processing, provide `1`, then the number of commands `q`, followed by exactly `q` command lines. To display help, provide mode `6`.

Example:

```text
1
7
MKDIR /a
PUT /a/x hello
MKDIR /b
MV /a/x /b/y
LS /b
GET /b/y
FIND y
```

### Input Constraints

- Paths must be absolute and start with `/`.
- A path can contain at most 1024 characters and 64 components.
- Names and file contents are tokens from 1 to 64 characters long.
- Allowed token characters: `A-Z`, `a-z`, `0-9`, `_`, and `-`.
- File contents cannot contain spaces.
- Names are case-sensitive and compared in lexicographical ASCII order.

## Run

Python 3.12 is required. The main application uses only the Python standard library.

```bash
python3 src/main.py
```

## Testing and Experimental Study

The coursework report describes 67 successful test executions covering AVL insertion and deletion, boundary conditions, error precedence, and command sequences. Random command sequences were compared with an independent reference model. The report also describes boundary testing, runtime measurements for storage sizes from 100 to 5,000 objects using seed `20261213` and five repetitions, and memory measurements using `tracemalloc`.

According to the report, a mixed storage of approximately 5,000 objects used around 241 bytes per object. A directory-heavy structure used around 261 bytes per object. The measured runtime of `MV` remained nearly independent of the size of the moved subtree.

The repository also includes the automated test suite, the experimental benchmark script, measurement results, and a visualizer for internal data-structure states. These resources make it possible to test the operations, repeat the performance study, and inspect how the hierarchy and per-directory AVL trees change.

Run the tests from the repository root:

```bash
python3 -m pytest -v
```

Run the visualizer from the repository root:

```bash
python3 -m visualizator.visualize_filesystem
```

The benchmark script is located at `benchmark/benchmark.py`; measurement results are stored in `benchmark/results/`; the separate performance-study document is available at `docs/performance-study.md`.

## Limitations

- The storage exists only in memory and is reset when the program exits.
- File content is a single token, not arbitrary text containing spaces.
- Tree traversals and some storage operations are recursive.
- The coursework report treats the total name/content length limit as an input constraint; the application does not independently track that total.
- The current `main.py` limits the number of input commands but does not maintain a separate count of stored objects. Strict enforcement of the 100,000-object limit should be added before describing it as an application-enforced constraint.

## Repository Structure

```text
hierarchical-resource-storage/
├── src/
│   └── main.py
│
├── tests/
│   └── test_filesystem.py
│
├── benchmark/
│   ├── benchmark.py
│   └── results/
│
├── visualizator/
│   ├── visualize_filesystem.py
│   └── scenario.txt
│
├── docs/
│   └── performance-study.md
│
├── README.md
└── .gitignore
```
