import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List

from .utils.config import BuildConfig
from .utils.logger import logger


class Compiler:
    """
    Handles Cython compilation from .py -> .c -> .pyd.
    """

    def __init__(self, config: BuildConfig):
        self.config = config

    def compile_all(self, py_files: List[Path]) -> bool:
        """
        Compiles a list of Python files into .pyd extensions.
        """
        if not py_files:
            logger.info("No Python files to compile.")
            return True

        logger.info(f"Starting compilation of {len(py_files)} files...")
        start_time = time.time()

        # Parallel compilation configuration
        max_workers = min(32, (os.cpu_count() or 1) + 4)
        success = True

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {executor.submit(
                self._compile_single_file, py_file): py_file for py_file in py_files}

            for future in as_completed(future_to_file):
                py_file = future_to_file[future]
                try:
                    result = future.result()
                    if not result:
                        success = False
                        logger.error(f"Failed to compile: {py_file.name}")
                except Exception as exc:
                    success = False
                    logger.error(
                        f"{py_file.name} generated an exception: {exc}")

        end_time = time.time()
        logger.info(
            f"Compilation finished. Success: {success}. Time taken: {end_time - start_time:.2f}s")
        return success

    def _compile_single_file(self, py_file: Path) -> bool:
        """
        Compiles a single Python file using a generated setup.py for Cython.
        """
        work_dir = py_file.parent
        module_name = py_file.stem

        # 1. Generate local setup.py
        setup_script = self._generate_setup_content(module_name, py_file.name)
        setup_path = work_dir / f"setup_{module_name}.py"

        try:
            setup_path.write_text(setup_script, encoding='utf-8')

            # 2. Build the command
            if self.config.conda_env:
                cmd = f"conda run -n {self.config.conda_env} python setup_{module_name}.py build_ext --inplace"
            else:
                cmd = f"python setup_{module_name}.py build_ext --inplace"

            # 3. Execute
            logger.debug(f"Compiling {module_name} in {work_dir}...")
            # We run it in the target directory to avoid path complexity
            process = subprocess.run(
                cmd,
                cwd=str(work_dir),
                shell=True,
                capture_output=True,
                text=True
            )

            if process.returncode != 0:
                logger.error(
                    f"Cython compiling failed for {py_file.name}:\n{process.stderr}\n{process.stdout}")
                return False

            # 4. Clean up source .py and intermediate .c or setup files
            self._cleanup_temp_files(
                work_dir, module_name, setup_path, py_file)

            return True

        finally:
            # Ensure the setup file is removed even if compilation fails
            if setup_path.exists():
                setup_path.unlink()

    def _generate_setup_content(self, module_name: str, py_filename: str) -> str:
        """Generates the content for the temporary setup.py file."""
        return f"""
from setuptools import setup
from distutils.extension import Extension
from Cython.Build import cythonize

setup(
    ext_modules = cythonize(
        [Extension('{module_name}', ['{py_filename}'])],
        compiler_directives={{'language_level': "3"}}
    )
)
"""

    def _cleanup_temp_files(self, work_dir: Path, module_name: str, setup_path: Path, py_file: Path):
        """Cleans up .c sources, the build/ temp directory, and the original .py file."""
        # Remove generated .c file
        c_file = work_dir / f"{module_name}.c"
        if c_file.exists():
            c_file.unlink()

        # Remove build temp directory created by setup.py
        build_temp_dir = work_dir / "build"
        if build_temp_dir.exists():
            shutil.rmtree(build_temp_dir, ignore_errors=True)

        # Ensure we delete the source py file since we have the pyd now
        if py_file.exists():
            py_file.unlink()
