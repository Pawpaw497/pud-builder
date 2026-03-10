import os
import shutil
from pathlib import Path
from typing import List

from .utils.config import BuildConfig
from .utils.logger import logger


class Scanner:
    """
    Scans the source directory, filters files, and prepares the build workspace.
    """

    def __init__(self, config: BuildConfig):
        self.config = config
        self.source_dir = self.config.source_dir
        self.build_dir = self.config.build_dir

    def prepare_workspace(self) -> List[Path]:
        """
        Cleans the build directory, copies necessary files, and returns 
        the list of .py files that need to be compiled.
        """
        logger.info(f"Preparing build workspace at: {self.build_dir}")
        self._clean_build_dir()

        py_files_to_compile = []

        # Walk through the source directory
        for root, dirs, files in os.walk(self.source_dir):
            root_path = Path(root)

            # Respect include_subfolders: when False, only process the root level
            if not self.config.include_subfolders and root_path != self.source_dir:
                # Prevent os.walk from traversing deeper and skip non-root folders
                dirs[:] = []
                continue

            # Skip hidden directories like .git or __pycache__
            dirs[:] = [
                d for d in dirs if not d.startswith(".") and d != "__pycache__"
            ]

            # Determine relative path to recreate structure in build_dir
            try:
                rel_path = root_path.relative_to(self.source_dir)
            except ValueError:
                continue

            dest_dir = self.build_dir / rel_path
            dest_dir.mkdir(parents=True, exist_ok=True)

            has_py_files = False

            for file in files:
                file_path = root_path / file
                dest_file_path = dest_dir / file

                if file.endswith(".py"):
                    is_entry_point = (
                        file_path.resolve() == self.config.entry_point.resolve()
                    )

                    # Always copy the entry point into the build directory for bundling,
                    # but whether to compile it is controlled by compile_entry_point.
                    if is_entry_point and not self.config.compile_entry_point:
                        logger.debug(
                            f"Skipping compilation of entry point (copy only): {file_path.name}"
                        )
                        shutil.copy2(file_path, dest_file_path)
                        has_py_files = True
                        continue

                    # Basic filename filtering
                    if self._should_exclude(file):
                        logger.debug(
                            f"Excluding matched file: {file_path.name}"
                        )
                        continue

                    # Copy source file to build dir to cythonize in place later
                    shutil.copy2(file_path, dest_file_path)

                    # Decide whether this .py should be compiled based on config
                    if file == "__init__.py":
                        if self.config.compile_init_files:
                            py_files_to_compile.append(dest_file_path)
                    else:
                        # For non-__init__ files (including entry point when allowed)
                        py_files_to_compile.append(dest_file_path)

                    has_py_files = True
                elif file.endswith(('.dll', '.json', '.yaml', '.yml', '.ini', '.jpg', '.png', '.ico')):
                    # Copy non-py data files that might be important
                    shutil.copy2(file_path, dest_file_path)

            # Ensure __init__.py exists for directories with python files to maintain module structure
            # (If it wasn't copied already)
            init_file = dest_dir / "__init__.py"
            if has_py_files and not init_file.exists():
                logger.debug(f"Creating empty __init__.py in {dest_dir}")
                init_file.touch()

        logger.info(
            f"Workspace prepared. Found {len(py_files_to_compile)} Python files to compile.")
        return py_files_to_compile

    def _should_exclude(self, filename: str) -> bool:
        """Check if filename matches any exclusion patterns."""
        import fnmatch
        for pattern in self.config.exclude_files:
            if fnmatch.fnmatch(filename, pattern):
                return True
        return False

    def _clean_build_dir(self):
        """Removes the build directory if it exists to start fresh."""
        if self.build_dir.exists():
            logger.info(f"Cleaning existing build directory: {self.build_dir}")
            try:
                shutil.rmtree(self.build_dir)
            except Exception as e:
                logger.warning(
                    f"Could not cleanly remove {self.build_dir}: {e}")
        self.build_dir.mkdir(parents=True, exist_ok=True)
