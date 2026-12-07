# _test_runner.py — общий запуск тестов в pytest-стиле.
#
# Зачем: файлы test_*.py написаны как набор функций test_* с assert,
# но при `python test_x.py` Python только определяет функции и ничего
# не вызывает. Этот модуль собирает такие функции и запускает их.
#
# Работает на CPython и MicroPython, внешних зависимостей нет.
#
# Использование:
#   import _test_runner
#   ...
#   if __name__ == "__main__":
#       if not _test_runner.run_all(globals(), "Тесты ..."):
#           raise SystemExit(1)


def run_all(namespace, title=None):
    """Запускает все функции test_* из namespace. Возвращает True при успехе."""
    names = [
        name for name in namespace
        if name.startswith("test_") and callable(namespace[name])
    ]
    names.sort()

    if title:
        print()
        print("=" * 60)
        print("  " + title)
        print("=" * 60)

    if not names:
        print("  [FAIL] не найдено ни одной функции test_*")
        return False

    failed = 0
    for name in names:
        try:
            namespace[name]()
        except Exception as e:
            failed += 1
            print("  [FAIL] {}: {}".format(name, e))
        else:
            print("  [OK]   {}".format(name))

    total = len(names)
    print()
    print("РЕЗУЛЬТАТ: {} / {} passed, {} failed".format(
        total - failed, total, failed))
    return failed == 0
