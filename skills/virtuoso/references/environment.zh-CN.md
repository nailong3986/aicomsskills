# 环境自举（license / 显示 / 桥接）

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

## BOOT：环境自举（任何设计动作之前先做）

三个进程必须先活着，否则一条命令都跑不通。缺哪个就修哪个，不要先去怀疑电路。

1. **License 服务（5288 端口）** —— `ss -ltn | grep 5288` 必须有监听。缺了会报 `*ERROR* (DB-320001) Unable to obtain the 'Cadence(R) Design Framework II' license`。环境变量 `LM_LICENSE_FILE=5288@127.0.0.1`，服务本身要以 root 起 Cadence 的 lmgrd/cdslmd。
2. **Virtuoso 会话（GUI，DISPLAY=:0）**
   ```bash
   export DISPLAY=:0
   export PATH=/home/EDA_TOOLS/Cadence/IC617/bin:/home/EDA_TOOLS/Cadence/MMSIM15.10.548/tools/bin:$PATH
   export LD_LIBRARY_PATH=/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib/64bit:/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib:$LD_LIBRARY_PATH
   cd ~/opamp_work && nohup virtuoso > /tmp/v.log 2>&1 &
   ```
   - `virtuoso` **不在**非交互 shell 的 PATH 上；可用的入口是 `IC617/bin/virtuoso`。
   - 直接调 `IC617/tools/dfII/bin/64bit/virtuoso` 会报 `libadeStateXML_sh.so: cannot open` —— 就是上面那条 `LD_LIBRARY_PATH` 没给。
   - 工作目录必须是 `cds.lib` 里定义了库的那个目录。
3. **vcli 桥接守护进程（37145 端口）** —— `vcli session list` 的 `count` 必须 ≥ 1。
   - `~/.cdsinit` 里自动加载桥：`load("~/.local/share/virtuoso-cli/ramic_bridge.il")`。
   - 守护进程二进制：`~/.local/bin/virtuoso-daemon <host> <port>`。
   - 报 `connection_failed … Connection refused` 说明 Virtuoso 或守护进程不在。按顺序重启：license → virtuoso → daemon。

**重启过、或者有人在控制台注销过之后，必须逐条查这四件事**（每一条都各自吃掉过一整轮调试）

1. **虚拟机 IP 会变（DHCP）**。不要假设还是老地址，去读租约：
   `C:\ProgramData\VMware\vmnetdhcp.leases` → 找最新的 `client-hostname "cad01"` 那一段。
2. **X 会话必须是真用户会话，不能停在 gdm 登录界面**。虚拟机停在登录界面时，`DISPLAY=:0` 会报
   `No protocol specified` / `X Window Display Initialization failure`：此时 X 由 gdm 用
   `-auth /run/gdm/auth-for-gdm-*/database` 启动，用户的 `~/.Xauthority` 是过期 cookie，
   而 SSH 会话都是 `Type=tty, Remote=yes`（没有 seat）。用 `xdpyinfo -display :0` 判定；
   `xauth list` 只剩 `unix:10/11/12` 这类旧条目、连不上当前显示，也是同一个信号。
   **解决：在虚拟机控制台登录**（用 `xinit` 在 :1 上临时起 Virtuoso 只能救急，正常工作还是要用户登录）。
3. **license 有两份，只有一份匹配本机**。`IC617/License/License.dat` 里是
   `SERVER Top f0761c13a509 5288`（hostname 和 MAC 都不对）——用它启动时 lmgrd 会打印完 banner 就卡住，
   **5288 不监听、也没有 cdslmd 子进程**。要用 `/home/EDA_TOOLS/license/license.dat`
   （`SERVER cad01 000c294666ab 5288`，`DAEMON cdslmd .../IC617/tools/bin/cdslmd`）：
   ```bash
   su - root -c 'setsid nohup /home/EDA_TOOLS/Cadence/MMSIM15.10.548/bin/lmgrd \
     -c /home/EDA_TOOLS/license/license.dat -l /tmp/lic.log </dev/null >/dev/null 2>&1 &'
   lmstat -c 5288@127.0.0.1   # 期望看到 license server UP (MASTER) + cdslmd UP
   ```
   `-nograph` 模式不需要 X，但 `.cdsinit` 里的桥需要真实显示，所以它在 nograph 下不会加载。
4. **桥的端口是系统分配的，不要拿 37145 当健康检查**。桥会起
   `virtuoso-daemon <host> 0`，端口由系统给，CLI 自己去发现：`vcli session list` 形如
   `localhost-qstsking-36614`。健康标准是 `session list` 的 count ≥ 1，**不是** `ss | grep 37145`。

**路径与栈的事实**
- PDK：`~/opamp_work/cds.lib` → `tsmc18rfpdk` → `tsmc18rf` 位于 `/home/qstsking/TSMC18/mylib/TSMC18_1P6M_MM_RF/tsmc18rf`；模型 `models/spectre/rf018.scs`；器件 `nmos2v`/`pmos2v`（1.8 V）。换 PDK 时先读 `cds.lib`。
- 裸 Spectre：
  ```bash
  export MMSIM_HOME=/home/EDA_TOOLS/Cadence/MMSIM15.10.548
  export LM_LICENSE_FILE=5288@127.0.0.1
  $MMSIM_HOME/tools/bin/spectre -format psfascii -raw ./sim_dir tb.scs
  ```
  PSF 默认是二进制；加 `-format psfascii` 后 `acRun.ac` / `dcOp.dc` 才能 grep 和解析。

**截图与窗口（IC617 的坑）**
- `vcli window screenshot` 在 IC617 **不可用** → 用 `DISPLAY=:0 gnome-screenshot -f /tmp/x.png`；加 `-w` 只截当前聚焦窗口。
- 窗口控制：`wmctrl -l`、`wmctrl -i -a <id>`、`wmctrl -i -r <id> -b add,hidden`、`xwininfo -root -tree`（首次用 `yum install -y wmctrl`）。
- 模态对话框 **「Select Waveform Database」** 会挡住之后所有 `plot()`，并静默把波形删掉。先 `wmctrl -c` 关掉它；而且 `plot()` 之前一定先 `openResults(<psf 目录>)`。
- 最大化的图形窗口会挡住原理图截图：先聚焦目标窗口，再用 `-w` 单独截。

**没有 matplotlib 怎么画图** —— 本机 Python 只带 Pillow。解析 PSF-ASCII（`"freq"` 行 + `"vout" (re im)`）自己画对数横轴；TrueType 用 `C:\Windows\Fonts\arial.ttf`。
