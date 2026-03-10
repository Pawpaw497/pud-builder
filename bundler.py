import shutil
import subprocess

from .utils.config import BuildConfig
from .utils.logger import logger


class Bundler:
    """
    Handles packaging the application into a standalone Windows executable
    using PyInstaller.
    """

    def __init__(self, config: BuildConfig):
        self.config = config

    def bundle(self) -> bool:
        """
        Generates the SPEC file and runs PyInstaller to build the EXE.
        """
        logger.info(
            f"Starting Bundler to pack {self.config.entry_point.name}..."
        )

        # 1. Create .spec content
        spec_content = self._generate_spec_content()
        spec_path = self.config.build_dir / f"{self.config.app_name}.spec"

        try:
            spec_path.write_text(spec_content, encoding='utf-8')

            # 2. Build PyInstaller command
            clean_flag = "--clean " if self.config.pyinstaller_clean else ""
            if self.config.conda_env:
                cmd = (
                    f"conda run -n {self.config.conda_env} "
                    f"pyinstaller {clean_flag}-y {spec_path.name}"
                )
            else:
                cmd = f"pyinstaller {clean_flag}-y {spec_path.name}"

            # 3. Execute PyInstaller
            logger.info(
                "Executing PyInstaller (this may take a few minutes)...")
            process = subprocess.run(
                cmd,
                cwd=str(self.config.build_dir),
                shell=True,
                capture_output=True,
                text=True
            )

            if process.returncode != 0:
                logger.error(
                    f"PyInstaller packaging failed:\n{process.stderr}")
                return False

            # 4. Clean up / Move target to dist directory
            self._move_to_dist()

            logger.info("Bundling finished successfully.")
            return True

        except Exception as e:
            logger.error(f"An error occurred during bundling: {e}")
            return False

    def _generate_spec_content(self) -> str:
        """
        Generates a custom PyInstaller SPEC file.
        Includes all .pyd files from build_dir into the datas bundle.
        Since we converted scripts to .pyd, we collect them here.
        """
        build_dir_str = str(self.config.build_dir).replace("\\", "\\\\")
        entry_point_str = str(self.config.entry_point).replace("\\", "\\\\")
        icon_str = (
            f"'{str(self.config.app_icon).replace('\\', '\\\\')}'"
            if self.config.app_icon
            else "None"
        )
        app_name = self.config.app_name

        console_flag = "True" if self.config.pyinstaller_console else "False"

        # In a real environment we might want to collect all .pyd and data files
        # The spec script will traverse the build dir and collect them at build time

        spec = f"""
# -*- mode: python ; coding: utf-8 -*-
import os
import glob

block_cipher = None

# Dynamically collect all .pyd files in the build directory
extracted_datas = []
build_dir = '{build_dir_str}'

for root, dirs, files in os.walk(build_dir):
    for file in files:
        if file.endswith('.pyd') or file.endswith('.dll') or file.endswith('.json') or file.endswith('.yaml'):
            full_path = os.path.join(root, file)
            # Maintain directory structure relative to build_dir
            rel_path = os.path.relpath(root, build_dir)
            if rel_path == '.':
                rel_path = '.'
            extracted_datas.append((full_path, rel_path))

a = Analysis(
    ['{entry_point_str}'],
    pathex=[build_dir],
    binaries=[],
    datas=extracted_datas,
    hiddenimports=[], # Add important hidden imports here if needed
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='{app_name}',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    console={console_flag},
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon={icon_str}
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='{app_name}'
)
"""
        return spec

    def _move_to_dist(self):
        """
        Moves the PyInstaller output from build_dir/dist/ to the configured dist_dir.
        """
        pyinstaller_dist = self.config.build_dir / "dist" / self.config.app_name

        if pyinstaller_dist.exists():
            final_dist = self.config.dist_dir / self.config.app_name
            # If the final dist exists, remove it first
            if final_dist.exists():
                shutil.rmtree(final_dist)

            # Move
            shutil.copytree(pyinstaller_dist, final_dist)
            logger.info(f"Target executable moved to {final_dist}")
        else:
            logger.warning(
                f"Expected PyInstaller dist folder not found at {pyinstaller_dist}")
