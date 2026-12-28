# Z6portrait · v0.3.19

尼康 Z6 一代背屏竖拍模块。手柄朝上或朝下时，拍照和视频取景信息随握向重新排列。转回横握后恢复机身原布局。电量百分比模块可独立使用。

**适用环境**　尼康 Z6 一代，固件 C 3.80，已装 Wonder Lantern Z6 中文版 2026-12-14 对应加载器。仓库不提供固件或加载器，原厂机身仅复制模块无法运行。其他机型和版本未经验证。

**[下载仓库完整包](https://github.com/felix2019714/Z6portrait/archive/refs/heads/main.zip)** · [竖拍模块](modules/Grid.BIN) · [电量模块](modules/BATDISP.BIN) · [校验值](SHA256.txt)

> **竖拍 i 菜单请用实体方向键和 OK。** 此版本的触控区域仍按横屏位置响应。点击重排后的图标可能选中另一项。确认前请核对高亮和标题。

## 从 v0.3.9 升级

| 场景 | 新增功能和修复 |
| --- | --- |
| 视频待机与录制 | 分辨率、帧率和时间放在右上方。红点与 REC 放在电池上方，L/R 电平条位于 ISO 上方。保留麦克风和防抖提示。 |
| 拍照与视频 i 菜单 | 十二项改为四列三行，保留自定义顺序、标题和高亮。实体方向键按当前握向移动，修复视频菜单在空画面切换后丢失方向映射的问题。 |
| DISP 切换 | 两种模式支持精简取景、水平仪和同图层直方图。水平仪保留原位。拍照另有大字拍摄信息页，下方选项为四列三行。 |
| 取景图标 | 修复曝光尺、曝光补偿和蓝牙标志被裁开及顶栏跳动。自动区域 AF 的红色角标收在状态图标内侧。 |
| 追踪提示 | v0.3.19 将按 OK 后的“确定”和“退出”并排放在追踪框下方。下方被占用时，两枚提示一起移到上方。退出后恢复单个 OK 提示。 |
| Fn 快捷页 | 支持白平衡和设定优化校准的竖排显示。 |

下图为 ARM 模拟器输出，图标和数值是测试样例。

| 自动区域 AF 追踪 | 拍照 DISP 信息页 |
| :---: | :---: |
| <img src="tracking-sim.png" width="240" alt="确定和退出并排显示于追踪框下方"> | <img src="info-sim.png" width="240" alt="拍摄参数与四列三行信息区"> |

## 安装和撤回

1. 等写卡灯熄灭，正常关机取卡，先把卡根目录原有同名文件备份到电脑。建议用备用卡测试。
2. 解压后打开 `modules`。升级竖拍功能只需将 `Grid.BIN` 复制到卡根目录。需要电量百分比时再复制 `modules/BATDISP.BIN`。不要通过固件更新菜单安装。
3. 开机后在拍照与视频待机中分别试两种竖握方向，再转回横握。按 DISP 切换页面，按 i 后用实体方向键移动高亮。
4. 如出现卡顿、闪烁或误选，停止测试。写卡结束并关机后，恢复备份或移出 `Grid.BIN`。可保留电量模块。

`optional` 和 `i-only` 中的同名电量文件仅用于[诊断](DIAGNOSTICS.md)，会用代码替代百分比。日常使用请选 `modules` 中的版本。

## 验证与限制

- 本版已收到真机测试通过的反馈。[模拟回归记录](TESTS.txt) 包括拍照与视频、两种握向、12 格共 192 种方向键组合，以及追踪提示进出。模拟测试使用合成画面，未执行最终设置更改。
- 方向键适配会在已识别的竖拍 i 菜单中临时更换 RAM 回调，退出后随背屏刷新释放。若菜单、版本或输出检查不通过，保留机身原处理。模块不修改固件文件。
- 电子取景器、MENU 主菜单、其他 Fn 分配及部分二级页面未适配。直方图依赖机身绘制图层。自动区域 AF 四角仅作显示提示，不能据此判断实际对焦范围。不同语言、贴边对焦框及特殊告警可能与重排内容相交。

## 方向键对照

以横握时的键名为准。假设从第 6 格（第二行第二列）出发，相邻四格均可选。

| 实体键 | 手柄朝上 | 手柄朝下 |
| --- | --- | --- |
| 上 | 左至 5 | 右至 7 |
| 下 | 右至 7 | 左至 5 |
| 左 | 下至 10 | 上至 2 |
| 右 | 上至 2 | 下至 10 |

## 校验与构建

[SHA256.txt](SHA256.txt) 记录四个 BIN 的校验值。在 PowerShell 中运行 `./Verify.ps1` 可核对文件完整性。校验通过不代表机身兼容。

如需从源码重建，在项目副本中使用 Python 3.12 和独立虚拟环境执行以下命令。构建会覆盖副本中的 BIN。

```sh
python -m pip install -r requirements.txt
python -B src/build.py
python -B tests/validate.py
python -B tests/run.py
python -B tests/replay.py
python -B tests/focus.py
python -B tests/movie.py
python -B tests/imenu.py
python -B tests/menu_reader.py
python -B tests/menu_gates.py
python -B tests/menu_context.py
python -B tests/nav_probe.py
python -B tests/nav_model.py
python -B tests/exposure.py
python -B tests/disp.py --render
python -B tests/auto_af.py
python -B tests/icons.py
python -B tests/tracking.py
```

如本机已有匹配的中文版文件，可另行运行 `python -B tests/nav_native.py "已有的 EG162080.BIN 路径"`。测试只读取文件，分发包不含机身文件。

[模拟测试记录](TESTS.txt) 包含待机、录制、音频开关、时间与电平变化、回到照片模式等场景。模拟测试不连接相机。

## 来源与许可

本项目是非官方修改版，基于 [Wonder Lantern Z6](https://github.com/WonderLantern/WonderLantern-z6/tree/e2b6128464fd7f595cda55dd15e4fb1da322657c) 的模块接口、电量绘制和验证例程。界面图标名称参考[尼康 Z6 说明书](https://onlinemanual.nikonimglib.com/z7_z6/zh-cn/14_technical_notes_01.html)。

Copyright © 2026 Wonder Lantern contributors. 项目按 [Wonder Lantern Community License](LICENSE) 免费分发，保留上游署名和许可证。公开分发修改版时须按同一许可提供源码，不得收费销售软件。
