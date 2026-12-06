# RizomUV Bridge 5.3

Blender 5.x ↔ RizomUV 的 UV 往返桥接插件。选中模型 → 导出到 RizomUV 展 UV → 一键把 UV 回传到 Blender，全程不需要手动导入导出 FBX。

基于 [koloved/BlenderRizomUVSync](https://github.com/koloved/BlenderRizomUVBridge)（原作者 Matt Ashpole）适配 Blender 5.3 / RizomUV 2025。

## 功能

- **Export**：把选中物体导出为临时 FBX，自动启动 RizomUV 并载入
- **Import**：把 RizomUV 中的 UV 回传给 Blender 中同名物体，只更新 UV、不动原始网格
- **启动脚本预设**：No Script / Sharp Edges / Mosaic 三种自动展 UV 策略，可配置岛间距、贴图分辨率、旋转步长、预Orientation、参考图
- **多 UV Set**：按 UV 通道索引逐层回传

## 兼容性

- **Blender 5.0+**（实测 5.3.0，Steam 版）
- **RizomUV 2025.0**（实测；2019+ 理论上都支持 `-cfi` 启动参数）
- **Windows**（RizomUV 本机安装即可，不依赖 RizomUVLink）

## 安装

1. 下载 `rizomuv_bridge_5.3.zip`，**不要解压**
2. Blender → 编辑 → 偏好设置 → 插件 → 安装，选择该 zip
3. 勾选启用 **UV: RizomUV Bridge 5.3**
4. 展开插件条目，确认 **Rizom Path** 指向你的 `rizomuv.exe`（会自动探测，Windows 上常见路径如 `D:\SOFTWARE\RizomUV 2025.0\rizomuv.exe`）；若浏览选择文件夹，请**取消勾选「相对路径」**

N 面板会出现 **RizomUV** 标签页。

## 用法

1. 在 Blender 中选中要展 UV 的物体（必须有 UV Map，名字仅含字母数字）
2. 选好 Startup Script 预设与参数（岛间距、分辨率等）
3. 点 **Export** → RizomUV 自动打开并载入模型，按预设自动展 UV / 打包
4. 在 RizomUV 里调整，完成后按 `Ctrl+S` 保存（会覆盖临时 FBX）
5. 回到 Blender，保持同名物体选中，点 **Import** → UV 回传完成

> 注意：请勿在 RizomUV 中重命名物体，回传靠物体名匹配。

## 相比原版的修复

| 问题 | 修复 |
|---|---|
| import 路径 `rizomuv_bridge.ma_utils` 与目录结构不符 | 改为相对导入 + 补齐 `__init__.py` |
| 默认 RizomUV 路径写死 2018 | 自动探测本机最新版本 |
| 边遍历边删 selected_objects 的 bug | 改为列表推导过滤 |
| 无 3D 视图上下文时 `space_data.local_view` 报错 | 加空值保护 |
| Lua 脚本路径硬编码反斜杠、写回插件目录 | 用 `__file__` 相对定位，生成脚本写 temp 目录 |
| AddonPreferences bl_idname 与扩展模块前缀冲突 | 运行时动态设置 |

## 致谢

原插件 RizomUV Bridge 由 Matt Ashpole 开发（koloved fork），本仓库仅做 Blender 5.3 兼容适配与 bug 修复，保留原作者署名。

## License

GPL-3.0（沿用原项目）
