# 工具索引与维护说明

- **cancel_job** Stop a background solver or serial batch owned by this server process. Partial outputs remain.
- **tunnel_ping** Inspect local solver paths and runtime, without opening a GUI.
- **fds_ping** Check local FDS OpenMP runtime.
- **fds_validate** Static skill check of a standalone .fds under cases. Not solver validation.
- **pyrosim_inspect_export** Summarize a PyroSim FDS export, approximate record counts.
- **pyrosim_variant** Copy an exported standalone FDS case and change T_END only. Preserve source.
- **pyrosim_open** Launch desktop PyroSim with an existing trusted .psm. PID only.
- **pathfinder_open** Launch Pathfinder with an existing trusted .pth. PID only.
- **pyrosim_ping** Check application and bundled solver files, not license.
- **pathfinder_ping** Probe vendor runtime and CLI inputs, not license.
- **fds_run** Start one trusted standalone .fds in a new directory, one thread.
- **pathfinder_run** Run a trusted vendor-exported simulator TXT via TestSim, not a PTH.
- **job_status** Read run log and files. Keep server alive for exit code collection.
- **csv_summary** Read CSV columns and numeric stats. Header row is 1-based, 2 for FDS DEVC.
- **fds_results** Inspect completed FDS Smokeview output with FDSReader.
- **pathfinder_clearance** First recorded zero for a nonincreasing remaining-count CSV. Time uses source units.
- **tunnel_cases** Generate rectangular standalone FDS cases importable into PyroSim. One idealized 2x1x1 m burner vehicle, +X inlet. Research template only.
- **hrr_audit** Compare HRR CSV to linear-ramp nominal burner. Trapezoid estimate, not validation.
- **pathfinder_variants** Use vendor Monte Carlo on a new PTH copy. Legacy PTH may require GUI re-save.
- **fds_batch** Run 1..24 independent trusted FDS inputs sequentially. One OpenMP thread.
- **pathfinder_batch** Run independent standalone Pathfinder simulator TXT exports sequentially.
- **batch_status** Return each exit code, log and output names for a batch.
- **exposure_match** Match template DEVC to UTF8 CSV id,time,x,y,z in shared SI coordinates. Nearest station, linear time. Never extrapolate.
- **volume_case** Copy one unmodified V2 fire template. Limit initial/max step; replace 2D slice by 3 node-based volumes.
- **trajectory_import** Map a long-form CSV to id,time,x,y,z. Supply five source column names in that order. No rotation.
- **volume_match** Sample trusted completed single-mesh FDS node volumes in time and XYZ. No extrapolation. Check paths avoid solids.
- **pyrosim_results** Preflight local SMV path. Explicit launch opens PyroSim Results; PID does not confirm license.
- **pathfinder_results** Preflight PFR path. Explicit launch opens Pathfinder Results.
- **pyrosim_native** Create a PSM from trusted standalone FDS or edit a trusted PSM copy, reload and export. Optional timestep repair creates a separate solver deck.
- **pathfinder_native** Solve a trusted PTH, then replay its generated TXT with detailed CSV enabled. Small cases only, 90 seconds per run.
- **pathfinder_track** Convert SI detailed CSV to breathing coordinates. Drop samples after exit. Same axes and origin required.

## 开发交接

server.py 为唯一入口，settings.py 加载路径。models.py 管理参数模型、Monte Carlo 和批处理，fields.py 负责三维场，native.py 配合两个 Java 类完成工程转换。jobs.py 只用当前进程持有的求解器句柄执行取消。setup_local.py 建立独立环境，register.py 负责备份和注册。

V4 回归以厂商示例改建的走廊为几何基准。FDS 运行 8 s，三维输出间隔 0.1 s，Pathfinder 使用两人 encounter 算例。验收要求两次求解的退出时间一致、38 点匹配、无越界。演示使用假定的时间偏移及呼吸高度。仅验证单向数据交换，尚未实现烟气反馈、FED、ASET、RSET 和通用 SUMO 联动。真实工程仍需独立校准。结果程序默认只检查路径。版本升级须重做 Java 的 PSM 读写及 PTH 批处理测试。

