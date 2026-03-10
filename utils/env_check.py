import os
import shutil
import subprocess
import sys
from typing import Tuple

from .logger import logger


def check_cython_env(conda_env: str = None) -> bool:
    """Checks if Cython and a C compiler are available."""
    try:
        if conda_env:
            cmd = [
                "conda",
                "run",
                "-n",
                conda_env,
                "python",
                "-m",
                "cython",
                "--version",
            ]
        else:
            # 使用当前进程解释器，避免误用系统默认 python
            cmd = [sys.executable, "-m", "cython", "--version"]

        process = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
        )
        if process.returncode == 0:
            logger.info(
                f"Cython found: "
                f"{process.stdout.strip() or process.stderr.strip()}"
            )
            return True
        logger.error("Cython not found in the specified environment.")
        return False
    except Exception as e:
        logger.error(f"Error checking Cython: {e}")
        return False


def check_inno_setup(iscc_path: str = r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe") -> bool:
    """Checks if Inno Setup Compiler (ISCC) is installed and accessible."""
    if os.path.exists(iscc_path):
        logger.info(f"Inno Setup Compiler found at: {iscc_path}")
        return True

    # Try finding it in PATH
    iscc_in_path = shutil.which("ISCC")
    if iscc_in_path:
        logger.info(f"Inno Setup Compiler found in PATH at: {iscc_in_path}")
        return True

    logger.error(
        f"Inno Setup Compiler (ISCC.exe) NOT found. Checked path: {iscc_path}"
    )
    return False


def check_pyinstaller(conda_env: str = None) -> bool:
    """Checks if PyInstaller is available in the environment."""
    try:
        if conda_env:
            cmd = [
                "conda",
                "run",
                "-n",
                conda_env,
                "pyinstaller",
                "--version",
            ]
        else:
            # 同样使用当前 Python 解释器环境下的 pyinstaller 模块
            cmd = [sys.executable, "-m", "PyInstaller", "--version"]

        process = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
        )
        if process.returncode == 0:
            logger.info(
                f"PyInstaller found: {process.stdout.strip() or process.stderr.strip()}"
            )
            return True

        logger.error("PyInstaller not found in the specified environment.")
        return False
    except Exception as e:
        logger.error(f"Error checking PyInstaller: {e}")
        return False


def check_all_dependencies(config) -> Tuple[bool, str]:
    """Runs all environment checks before starting the build.

    Checks are scoped based on which stages are enabled in the configuration.
    """
    # Only require Cython when compile-to-PYD stage is enabled
    if config.enable_compile_pyd:
        if not check_cython_env(config.conda_env):
            return False, "Cython is missing. Please install Cython in your environment."

    # Only require PyInstaller when bundling stage is enabled
    if config.enable_pyinstaller:
        if not check_pyinstaller(config.conda_env):
            return False, "PyInstaller is missing. Please install PyInstaller in your environment."

    # Only require Inno Setup when installer stage is enabled
    if config.enable_installer:
        if not check_inno_setup(config.inno_setup_path):
            return False, "Inno Setup is missing. Please install Inno Setup 6."

    return True, "All dependencies are satisfied for the enabled stages."
