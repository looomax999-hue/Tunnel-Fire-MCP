# Tunnel-Fire-MCP 1.0.0

一个 Windows 本地 stdio 服务，31 个工具。适用于本机 FDS 6.11.2、PyroSim 和 Pathfinder 2024.2.1209。原有 SUMO、QGIS、Blender 和 ABAQUS 服务保持独立。未打包商业软件、求解器、许可和用户模型。

## 本机启用

已安装的目录可直接双击 register.cmd，只进行用户级注册。新安装请先把整个 ZIP 解压到准备长期使用且可写的目录，双击 install.cmd。它从已安装软件复制必要的运行库和 Python 依赖，创建 .venv，执行握手和健康检查，通过后备份用户配置并注册。不要同时在两个目录注册同名服务。重新打开客户端，在新对话请求“调用 tunnel-fire-mcp 的 tunnel_ping，报告版本、工作目录和各软件状态”。启动桌面程序不代表许可证可用。

默认注册到用户目录下 .codex/config.toml，优先使用 CODEX_HOME。重复注册相同配置不会重复写入；同名配置有差异时停止。在程序目录运行以下命令可移除本工具写入的原始配置，保留计算文件及其他服务。

```powershell
& .\.venv\Scripts\python.exe -I register.py --remove --apply
```

## 软件及路径

- 默认 Python 是 G:\Simulation\Apps\Miniconda3\python.exe。可设置 TUNNEL_PYTHON。离线安装使用本机 Python 3.14 x64、packaging、已安装的 fdsreader 和 numpy，以及 Integrations 中 anaconda-mcp 的同版本 Python 虚拟环境。安装后运行不需要激活 Conda。重新部署到其他电脑时不要搬运 .venv。
- 设置 TUNNEL_APPS 或编辑 config.json 后重新安装。可将 config.example.json 复制为 config.json。fds 指向含 fds_openmp.exe 和 mpi 子目录的 bin。pyrosim 和 pathfinder 指向各自安装根目录。integrations 下需要 fds-input-generator/scripts/validate_fds_input.py。cases 支持绝对目录或相对本程序的目录，默认 cases。迁移计算目录前先完成所有任务。
- 已附自编 Java 桥接类和源码，使用各应用自带 Java 21。重新编译可使用 javac MonteBridge.java PyroBridge.java。不同厂商版本须重新验证接口。商业软件按厂商许可使用。
- 不注册的安装命令为 install.cmd --skip-register。缺少离线 Python 包时可尝试 install.cmd --online，仍需本地仿真软件、示例及校验器。联网安装分支未实测。系统不允许运行 PowerShell 脚本时直接用 CMD 入口，无需修改安全设置。

## 典型用法

1. 用 tunnel_ping 检查路径。模型放入 cases 后传相对路径，使用可信、独立、无外部依赖的文件。案例目录限制只约束工具参数，不能隔离厂商程序解析的引用文件。
2. 调用 pyrosim_native，传 source=corridor4.fds、title=Corridor demo、restrict_dt=true。保存的工程、原始导出和求解副本分开返回。仅验证了工程标题编辑和小型模型交换，复杂工程须核对导出内容。
3. 对返回的 solver 调用 fds_validate，再传给 fds_run 的 model 参数。用 job_status 查询，检查退出码和日志中的成功标志。hrr_audit 的积分是采样估算。批量求解使用 fds_batch 或 pathfinder_batch 和 batch_status。
4. 调用 pathfinder_native，传 project=pf_example/encounter.pth、interval_s=0.05。核对 max_exit_delta_s。对返回的 detailed 和 summary 调用 pathfinder_track，示例 height_m=1.6、delay_s=6。核对时间、坐标系与单位后，将轨迹和同一几何的 project.smv 传给 volume_match。
5. cancel_job 接受单个 job 或 batch 编号，只终止当前服务启动并管理的后台求解进程。不会终止桌面应用或同步 Java 调用。保留部分文件，不应把中止结果用于分析。服务异常退出后不按旧 PID 恢复控制。单个原生 Java 步骤最长 90 秒。

## 验收与维护

在安装目录运行 .venv\Scripts\python.exe check.py --full 测试连接、越界输入和取消任务。依次运行 verify.py、verify_v2.py、verify_v3.py、verify_v4.py 做真实回归，或运行 regression.cmd。会创建独立算例，保留结果。不要用 -O 关闭测试断言。详见 OPERATIONS.md。
