import os
import shutil
import signal
import subprocess
import sys
import threading
import time

from utils.error_logging import configure_error_logging

logger = configure_error_logging(__name__)

def _supports_matrix_runtime(python_executable):
    try:
        subprocess.run(
            [
                python_executable,
                "-c",
                "import rgbmatrix; import PIL",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    return True, ""


def _select_matrix_python():
    candidates = [sys.executable]
    system_python = shutil.which("python3")
    if system_python and os.path.abspath(system_python) != os.path.abspath(sys.executable):
        candidates.append(system_python)

    failures = []
    for python_executable in candidates:
        supported, error = _supports_matrix_runtime(python_executable)
        if supported:
            if python_executable != sys.executable:
                logger.error(
                    "UI Python %s lacks the matrix runtime; using %s for the worker",
                    sys.executable,
                    python_executable,
                )
            return python_executable
        failures.append(f"{python_executable}: {error}")

    raise RuntimeError(
        "No Python interpreter can import both rgbmatrix and Pillow. "
        + "; ".join(failures)
    )


matrixPython = _select_matrix_python()
matrixCommand = [matrixPython, '-m', 'matrix.matrixControl']
if os.geteuid() != 0:
    matrixCommand = ['sudo', '-H', *matrixCommand]

matrixProc = subprocess.Popen(matrixCommand,
                              stdin=subprocess.PIPE,
                              text=True,
                              bufsize=1)
_shutdown_requested = False


def _watch_matrix_process():
    while matrixProc.poll() is None:
        time.sleep(0.25)
    if not _shutdown_requested:
        logger.error(
            "Matrix worker exited unexpectedly with status %s",
            matrixProc.returncode,
        )


threading.Thread(target=_watch_matrix_process, daemon=True).start()

def controlMatrix(args):
    global matrixProc

    if matrixProc.poll() is not None:
        raise RuntimeError(f"Matrix process exited with status {matrixProc.returncode}.")
    if matrixProc.stdin is None:
        raise RuntimeError("Matrix process input is unavailable.")
    matrixProc.stdin.write(args + '\n')


def quitMatrix(timeout=3):
    global _shutdown_requested
    if matrixProc.poll() is not None:
        return
    _shutdown_requested = True
    matrixProc.send_signal(signal.SIGINT)
    matrixProc.wait(timeout=timeout)

def dispClock():
    controlMatrix('clock')
