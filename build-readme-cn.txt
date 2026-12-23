离阵 Arrow Exodus —— 打包成 exe 的中文说明
==========================================

（说明写在这个 .txt 里，而不是写在 build.bat 的注释里。原因见文末。）


一、只想先玩
------------
双击 run.bat 即可，会自动 pip 安装 pygame 和 numpy 然后启动。
支持 Python 3.9 ~ 3.12。


二、打包成单文件 exe
--------------------
双击 build.bat，四步走：

    [0/4] 检查解压是否完整（core\ 和 ui\ 文件夹在不在）
    [1/4] 检查 Python 是否在 PATH 里
    [2/4] 安装依赖 pygame / numpy / pyinstaller
    [3/4] 自检 —— 会把全部 80 关的解重放一遍验证
    [4/4] PyInstaller 打包

成功后产物：  dist\ArrowExodus.exe

    · 单文件约 35~45 MB，拷到别的电脑双击就能玩，不需要装 Python
    · 首次启动 3~8 秒（单文件要先解包到临时目录），属正常现象
    · 想改中文名直接右键重命名即可


三、常见问题
------------
1) 提示 python 不是内部或外部命令
   → 重装 Python 时勾选 "Add Python to PATH"。

2) pip 装依赖很慢
   → 换国内源：
     python -m pip install pygame numpy pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple

3) 打包成功但杀软报毒
   → PyInstaller 单文件 exe 被 360/火绒/Defender 误报是常见现象。
     spec 里已经关掉 UPX 压缩（这能显著降低误报率）。
     仍被拦就把 dist 目录加进白名单。

4) 双击 exe 一闪就没了
   → exe 无控制台窗口，崩溃信息写在：
     %APPDATA%\ArrowExodus\crash.log

5) PyInstaller 那步失败
   → 试这条不依赖 spec 的命令：
     python -m PyInstaller --noconfirm --clean --onefile --windowed --name ArrowExodus main.py

6) 界面显示成英文
   → 没找到系统中文字体（Windows 一般都有微软雅黑，不该出现）。
     设置里也可以手动锁定语言。


四、玩法速记
------------
点一支箭，它沿箭头方向飞出棋盘 —— 但只有整条出路是空的才飞得出去。
目标是把棋盘上所有箭都送出去。点到被挡住的箭会扣一颗心。

    Z / 退格  撤销      R  重来      H  提示      Esc  返回      F11  全屏

拨转：右键一支箭，把它顺时针拧 90°（每关限次）。

三星条件：零误点、零提示。撤销不扣星。

每章前四关「读盘」考眼力，后四关「谜局」考顺序，走错会死。
谜局全程显示出路；读盘关只在前两章显示，设置里可以常开（第三章起这类关最多两星）。

全部机关在游戏内「机关图鉴」里都有动态演示。


五、为什么 build.bat 里没有中文
-------------------------------
cmd.exe 读取 .bat 时用的是系统 ANSI 代码页（简体中文 Windows 上是 GBK）。
如果 .bat 存成 UTF-8 且含中文，解码会错位，错位产生的字节里可能夹出 & 这类
命令分隔符，于是一行注释被截成两半，后半截被当成命令执行，报出

    'xxxx' 不是内部或外部命令

所以 build.bat / run.bat 一律纯 ASCII + CRLF 换行，中文说明放在这个 txt 里。
