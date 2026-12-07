#!/usr/bin/env python3
"""deploy.py — сборка (опционально) и загрузка uperlin на ESP32 через mpremote.

Примеры:
    python deploy.py --port COM5
    python deploy.py --port COM5 --mpy palette.py effects.py envelope.py
    python deploy.py --list-ports
    python deploy.py --dry-run

По умолчанию все файлы загружаются как .py. Это самый предсказуемый вариант:
Viper-код всё равно компилируется на устройстве, а .mpy требует совпадения
версии mpy-cross с прошивкой.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Порядок важен: main.py последним, чтобы плата не стартовала с неполным набором.
PROJECT_FILES = [
    "uperlin_viper.py",
    "palette.py",
    "effects.py",
    "envelope.py",
    "config.py",
    "app.py",
    "main.py",
]

# Модули, которые можно опционально собрать в .mpy.
# Остальные (uperlin_viper.py, config.py, app.py, main.py) всегда остаются .py.
MPY_SAFE = {"palette.py", "effects.py", "envelope.py"}

BUILD_DIR = ROOT / "build"
MPY_DIR = BUILD_DIR / "mpy"
BACKUP_DIR = BUILD_DIR / "backup"

PORT_RE = re.compile(r"(?m)^\s*((?:COM\d+)|(?:/dev/[^\s]+))")


class DeployError(Exception):
    """Ожидаемая ошибка деплоя; печатается без traceback."""


def log(message: str) -> None:
    print(message)


def warn(message: str) -> None:
    print(message, file=sys.stderr)


def find_mpremote(*, dry_run: bool = False) -> list[str]:
    if importlib.util.find_spec("mpremote") is not None:
        return [sys.executable, "-m", "mpremote"]

    executable = shutil.which("mpremote")
    if executable:
        return [executable]

    if dry_run:
        return ["mpremote"]

    raise DeployError(
        "mpremote не найден. Установите его командой:\n"
        "    python -m pip install mpremote"
    )


def find_mpy_cross(*, dry_run: bool = False) -> list[str]:
    if importlib.util.find_spec("mpy_cross") is not None:
        return [sys.executable, "-m", "mpy_cross"]

    executable = shutil.which("mpy-cross")
    if executable:
        return [executable]

    if dry_run:
        return ["mpy-cross"]

    raise DeployError(
        "mpy-cross не найден. Установите версию, совпадающую с прошивкой:\n"
        "    python -m pip install mpy-cross==<версия MicroPython>"
    )


def run(
    command: list[str],
    *,
    capture: bool = False,
    dry_run: bool = False,
    quiet: bool = False,
) -> subprocess.CompletedProcess[str]:
    if not quiet:
        printable = " ".join(shlex.quote(str(part)) for part in command)
        log(f"$ {printable}")

    if dry_run:
        return subprocess.CompletedProcess(command, 0, "", "")

    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
        check=False,
    )


def output_of(result: subprocess.CompletedProcess[str]) -> str:
    return ((result.stdout or "") + (result.stderr or "")).strip()


def list_ports(mpremote: list[str], *, dry_run: bool = False) -> tuple[list[str], str]:
    result = run([*mpremote, "connect", "list"], capture=True, dry_run=dry_run)
    text = output_of(result)
    ports = list(dict.fromkeys(PORT_RE.findall(text)))
    return ports, text


def resolve_port(args: argparse.Namespace, mpremote: list[str]) -> str:
    if args.port:
        return args.port

    if args.dry_run:
        return "PORT"

    ports, text = list_ports(mpremote)
    if len(ports) == 1:
        return ports[0]

    if not ports:
        detail = f"\n{text}" if text else ""
        raise DeployError(
            "Не найдено ни одного последовательного порта. "
            "Подключите плату или укажите --port COMx." + detail
        )

    raise DeployError(
        "Найдено несколько портов: " + ", ".join(ports) + ". Укажите --port."
    )


def resolve_mpy_files(args: argparse.Namespace) -> list[str]:
    if args.mpy is None:
        return []

    requested: list[str] = []
    for item in args.mpy:
        requested.extend(part.strip() for part in item.split(",") if part.strip())

    if not requested:
        return [name for name in PROJECT_FILES if name in MPY_SAFE]

    unknown = [name for name in requested if name not in MPY_SAFE]
    if unknown:
        raise DeployError(
            "В .mpy можно собирать только: "
            + ", ".join(sorted(MPY_SAFE))
            + ". Нельзя: "
            + ", ".join(unknown)
        )

    requested_set = set(requested)
    return [name for name in PROJECT_FILES if name in requested_set]


def preflight() -> None:
    missing = [name for name in PROJECT_FILES if not (ROOT / name).is_file()]
    if missing:
        raise DeployError(
            "В папке проекта не найдены файлы:\n  " + "\n  ".join(missing)
        )


def build_mpy(files: list[str], *, dry_run: bool) -> dict[str, Path]:
    if not files:
        return {}

    mpy_cross = find_mpy_cross(dry_run=dry_run)

    if not dry_run:
        shutil.rmtree(MPY_DIR, ignore_errors=True)
        MPY_DIR.mkdir(parents=True, exist_ok=True)

    result: dict[str, Path] = {}
    for name in files:
        source = ROOT / name
        target = MPY_DIR / f"{source.stem}.mpy"
        command = [*mpy_cross, "-O3", "-o", str(target), str(source)]

        completed = run(command, capture=True, dry_run=dry_run)
        if completed.returncode != 0:
            raise DeployError(
                f"mpy-cross не собрал {name}:\n{output_of(completed)}"
            )

        result[name] = target
        if not dry_run:
            log(f"[OK] {name} -> {target.relative_to(ROOT)}")

    return result


def build_entries(
    args: argparse.Namespace,
    mpy_paths: dict[str, Path],
) -> list[tuple[Path, str, str]]:
    entries: list[tuple[Path, str, str]] = []

    for name in PROJECT_FILES:
        if name == "config.py" and args.keep_config:
            continue

        if name in mpy_paths:
            remote_name = f"{Path(name).stem}.mpy"
            entries.append((mpy_paths[name], remote_name, name))
        else:
            entries.append((ROOT / name, name, name))

    return entries


def counterpart(remote_name: str) -> str | None:
    path = Path(remote_name)
    if path.suffix == ".py":
        return f"{path.stem}.mpy"
    if path.suffix == ".mpy":
        return f"{path.stem}.py"
    return None


def clean_remote(
    mpremote: list[str],
    port: str,
    remote_names: list[str],
    *,
    dry_run: bool,
) -> None:
    for remote_name in remote_names:
        other = counterpart(remote_name)
        if other is None:
            continue

        completed = run(
            [*mpremote, "connect", port, "rm", f":{other}"],
            capture=True,
            dry_run=dry_run,
            quiet=True,
        )
        if completed.returncode == 0 and not dry_run:
            log(f"[i] очищен возможный старый :{other}")


def backup_config(
    mpremote: list[str],
    port: str,
    *,
    dry_run: bool,
) -> None:
    if not dry_run:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    target = BACKUP_DIR / "config.py"
    temporary = BACKUP_DIR / "config.py.tmp"
    if not dry_run:
        temporary.unlink(missing_ok=True)

    completed = run(
        [*mpremote, "connect", port, "cp", ":config.py", str(temporary)],
        capture=True,
        dry_run=dry_run,
        quiet=True,
    )

    if completed.returncode == 0 and not dry_run:
        temporary.replace(target)
        log(f"[i] config.py с платы сохранён в {target.relative_to(ROOT)}")
    elif completed.returncode != 0:
        if not dry_run:
            temporary.unlink(missing_ok=True)
        log("[i] на плате нет config.py — backup пропущен")


def upload(
    mpremote: list[str],
    port: str,
    entries: list[tuple[Path, str, str]],
    *,
    dry_run: bool,
) -> None:
    for source, remote_name, original_name in entries:
        if not dry_run and not source.is_file():
            raise DeployError(f"Нет файла для загрузки: {source}")

        completed = run(
            [*mpremote, "connect", port, "cp", str(source), f":{remote_name}"],
            capture=True,
            dry_run=dry_run,
        )

        if completed.returncode != 0:
            raise DeployError(
                f"Не удалось загрузить {original_name} -> :{remote_name}:\n"
                f"{output_of(completed)}"
            )

        if not dry_run:
            log(f"[OK] {original_name} -> :{remote_name}")


def verify(mpremote: list[str], port: str, *, dry_run: bool) -> None:
    code = "import app; print('DEPLOY_OK')"
    completed = run(
        [*mpremote, "connect", port, "exec", code],
        capture=True,
        dry_run=dry_run,
    )

    if dry_run:
        return

    text = output_of(completed)
    if completed.returncode != 0 or "DEPLOY_OK" not in text or "Traceback" in text:
        raise DeployError(
            "Проверка импорта не прошла. Вывод платы:\n" + (text or "<пусто>")
        )

    log("[OK] импорт app прошёл")


def reset(mpremote: list[str], port: str, *, dry_run: bool) -> None:
    completed = run(
        [*mpremote, "connect", port, "reset"],
        capture=True,
        dry_run=dry_run,
    )

    if completed.returncode != 0:
        warn(f"[!] Не удалось сбросить плату:\n{output_of(completed)}")
    elif not dry_run:
        log("[OK] плата сброшена")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Сборка и загрузка uperlin на ESP32 через mpremote.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            "  python deploy.py --port COM5\n"
            "  python deploy.py --mpy\n"
            "  python deploy.py --mpy palette.py effects.py envelope.py\n"
            "  python deploy.py --list-ports\n"
            "  python deploy.py --dry-run\n"
        ),
    )

    parser.add_argument(
        "--port",
        help="Последовательный порт, например COM5 или /dev/ttyUSB0. "
        "Без флага порт определяется через `mpremote connect list`.",
    )
    parser.add_argument(
        "--mpy",
        nargs="*",
        metavar="FILE",
        help="Собрать указанные модули в .mpy. Без значений — все безопасные "
        f"({', '.join(sorted(MPY_SAFE))}).",
    )
    parser.add_argument(
        "--keep-config",
        action="store_true",
        help="Не загружать config.py (оставить настройки, уже записанные на плате).",
    )
    parser.add_argument(
        "--no-clean",
        dest="clean",
        action="store_false",
        help="Не удалять парные .py/.mpy перед загрузкой.",
    )
    parser.add_argument(
        "--no-verify",
        dest="verify",
        action="store_false",
        help="Не проверять импорт app после загрузки.",
    )
    parser.add_argument(
        "--no-reset",
        dest="reset",
        action="store_false",
        help="Не сбрасывать плату после загрузки.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать команды, ничего не собирать и не загружать.",
    )
    parser.add_argument(
        "--list-ports",
        action="store_true",
        help="Показать доступные последовательные порты и выйти.",
    )
    parser.set_defaults(clean=True, verify=True, reset=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        if args.list_ports:
            mpremote = find_mpremote()
            ports, text = list_ports(mpremote)
            if text:
                print(text)
            if not ports:
                raise DeployError(
                    "Порты не найдены. Проверьте USB-кабель и драйвер CH340/CP210x."
                )
            return 0

        preflight()
        mpy_files = resolve_mpy_files(args)
        mpremote = find_mpremote(dry_run=args.dry_run)
        port = resolve_port(args, mpremote)

        log(f"Порт: {port}")
        if mpy_files:
            log(
                "[!] .mpy должен соответствовать версии MicroPython на плате. "
                "При ошибке импорта повторите без --mpy."
            )

        mpy_paths = build_mpy(mpy_files, dry_run=args.dry_run)
        entries = build_entries(args, mpy_paths)

        log(f"Файлов к загрузке: {len(entries)}")
        if args.clean:
            clean_remote(
                mpremote,
                port,
                [remote_name for _, remote_name, _ in entries],
                dry_run=args.dry_run,
            )

        if any(original == "config.py" for _, _, original in entries):
            backup_config(mpremote, port, dry_run=args.dry_run)

        upload(mpremote, port, entries, dry_run=args.dry_run)

        if args.verify:
            verify(mpremote, port, dry_run=args.dry_run)

        if args.reset:
            reset(mpremote, port, dry_run=args.dry_run)

        log("\nГотово.")
        return 0

    except DeployError as error:
        warn(f"\nОШИБКА: {error}")
        return 1
    except OSError as error:
        warn(f"\nОШИБКА: {error}")
        return 1
    except KeyboardInterrupt:
        warn("\nПрервано пользователем.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
