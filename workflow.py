from .bundler import Bundler
from .compiler import Compiler
from .inno_manager import InnoManager
from .scanner import Scanner
from .utils.config import BuildConfig
from .utils.env_check import check_all_dependencies
from .utils.logger import logger


class WorkflowController:
    """
    Orchestrates the entire build pipeline:
    Scanner -> Compiler -> Bundler -> InnoManager.
    """

    def __init__(self, config: BuildConfig):
        self.config = config

    def run(self) -> bool:
        """
        Executes the build process.
        """
        logger.info("="*50)
        logger.info(
            f"Starting build workflow for {self.config.app_name} v{self.config.app_version}"
        )
        logger.info("="*50)

        if not (
            self.config.enable_compile_pyd
            or self.config.enable_pyinstaller
            or self.config.enable_installer
        ):
            logger.error(
                "No build stages are enabled. Please enable at least one of: "
                "compile PYD, PyInstaller bundling, or installer creation."
            )
            return False

        # 0. Check Dependencies
        logger.info("Step 0: Checking environment dependencies...")
        env_ok, env_msg = check_all_dependencies(self.config)
        if not env_ok:
            logger.error(env_msg)
            return False
        logger.info(env_msg)

        # 1 & 2. Scanner + Compiler (Prepare workspace and compile to PYD)
        if self.config.enable_compile_pyd:
            logger.info("Step 1: Scanning and preparing workspace...")
            scanner = Scanner(self.config)
            py_files_to_compile = scanner.prepare_workspace()

            if not py_files_to_compile:
                logger.warning(
                    "No Python files found to compile. Skipping compilation step."
                )
            else:
                logger.info("Step 2: Compiling Python to PYD...")
                compiler = Compiler(self.config)
                compile_ok = compiler.compile_all(py_files_to_compile)

                if not compile_ok:
                    logger.error("Compilation step failed. Aborting workflow.")
                    return False
        else:
            logger.info(
                "Compile-to-PYD stage is disabled via configuration. "
                "Skipping scanner and compiler steps."
            )

        # 3. Bundler (Pack with PyInstaller)
        if self.config.enable_pyinstaller:
            logger.info("Step 3: Bundling into standalone executable...")
            bundler = Bundler(self.config)
            bundle_ok = bundler.bundle()

            if not bundle_ok:
                logger.error("Bundling step failed. Aborting workflow.")
                return False
        else:
            logger.info(
                "PyInstaller bundling stage is disabled via configuration. Skipping."
            )

        # 4. InnoManager (Create Setup.exe)
        if self.config.enable_installer:
            logger.info("Step 4: Building final installation package...")
            inno_manager = InnoManager(self.config)
            inno_ok = inno_manager.build_installer()

            if not inno_ok:
                logger.error("Installer creation step failed.")
                return False
        else:
            logger.info(
                "Installer creation stage is disabled via configuration. Skipping.")

        logger.info("="*50)
        logger.info("Workflow completed successfully!")

        if self.config.enable_installer:
            logger.info(
                f"Final installer located at: {self.config.dist_dir}\\Output"
            )
        elif self.config.enable_pyinstaller:
            logger.info(
                f"Bundled application located at: "
                f"{self.config.dist_dir}\\{self.config.app_name}"
            )
        elif self.config.enable_compile_pyd:
            logger.info(
                f"Build artifacts (PYD and resources) located at: {self.config.build_dir}"
            )

        logger.info("="*50)
        return True
