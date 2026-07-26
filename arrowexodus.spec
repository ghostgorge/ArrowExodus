# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：单文件、无控制台。

Windows:   pyinstaller arrowexodus.spec   -> dist/ArrowExodus.exe
Linux/mac: pyinstaller arrowexodus.spec   -> dist/ArrowExodus

关卡是烘焙进 core/levels.py 的纯数据，美术与音效都是运行时程序化生成的，
所以不需要打包任何资源文件，产物就是一个自包含可执行文件。
"""
block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'core', 'core.settings', 'core.board', 'core.levels', 'core.solver',
        'core.levelgen', 'core.audio', 'core.save',
        'ui', 'ui.widgets', 'ui.render', 'pygame', 'numpy',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 注意：不要排除 xml / email / http —— pkg_resources 会用到，排掉会直接启动崩溃
    excludes=[
        'tkinter', 'unittest', 'doctest',
        'pygame.tests', 'numpy.tests', 'matplotlib', 'PIL', 'scipy', 'pandas',
        'IPython', 'notebook', 'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
    name='ArrowExodus',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,           # 关掉 UPX：压缩后的 exe 常被 360/Defender 误报
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
