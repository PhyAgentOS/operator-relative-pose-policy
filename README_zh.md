# 相对位姿策略节点

[English](README.md) | [简体中文](README_zh.md)

## 节点接口与接线

结合最新关节状态与机器人模型计算相对末端目标，查询返回的位姿可交给运动规划节点执行。

| 运行入口 | 输入 | 输出 | 常见上游类型 | 常见下游类型 |
| --- | --- | --- | --- | --- |
| `forge-relative-motion-policy` | `tick`, `tool_in`, `joint_state` | `tool_out` | Gateway / 机器人 | Gateway |

命令定义 · [pyproject.toml](pyproject.toml) (`forge-relative-motion-policy`)

端口定义 · [query.py](src/relative_pose_policy_node/query.py) · [runner.py](src/relative_pose_policy_node/runner.py)

[FR3 虚拟机器人 Skill 中的集成接线](https://github.com/PhyAgentOS/adapter-franka-fr3/blob/764d8c71a597da6b7a695d7ccce03359ebffc985/examples/03_workflows/paos_move_arm_by_ee/skill/profiles/franka_fake/dataflow.yaml)

### Endpoint 注册与 Tool 映射

提供节点通过 `tool_out` 通告描述符，从 `tool_in` 接收 Gateway 消息。对外 Tool ID 由部署 profile 的 `tools.specs` 配置。

| Endpoint | Operation | 语义 | 功能 |
| --- | --- | --- | --- |
| `motion.relative_pose` | `resolve` | Query | 返回求解后的目标位姿。 |

描述符与注册实现 · [query.py](src/relative_pose_policy_node/query.py) · [endpoint_lease.py](src/relative_pose_policy_node/endpoint_lease.py) · [runner.py](src/relative_pose_policy_node/runner.py)

| 示例 profile 中的 Tool ID | Endpoint / operation | 映射来源 |
| --- | --- | --- |
| `motion.resolve_relative_pose` | `motion.relative_pose / resolve` | [adapter-franka-fr3 / gateway.yaml](https://github.com/PhyAgentOS/adapter-franka-fr3/blob/764d8c71a597da6b7a695d7ccce03359ebffc985/examples/03_workflows/paos_move_arm_by_ee/skill/profiles/franka_fake/gateway.yaml) |

请求与返回契约 · [TOOL_CONTRACTS.md](TOOL_CONTRACTS.md)

### 版本适用范围

| 分支 | 运行环境 | 对应版本源码 |
| --- | --- | --- |
| `master` | Forge 2.x | [pyproject.toml](pyproject.toml) · [接口实现](src/relative_pose_policy_node/query.py) |
| `stable/1.x` | Forge 1.x | [pyproject.toml](https://github.com/PhyAgentOS/operator-relative-pose-policy/blob/f66fbacc70b2f305a8f029db899f9ea6c759f44d/pyproject.toml) · [接口实现](https://github.com/PhyAgentOS/operator-relative-pose-policy/blob/f66fbacc70b2f305a8f029db899f9ea6c759f44d/src/relative_pose_policy_node/query.py) |

## BREAKING CHANGE：Forge 2.x / Dora 1.x 迁移

本次从 Forge 1.x / Dora 0.4.x 升级需要协同部署。节点对接前必须对齐 Forge 包、Dora CLI/coordinator/daemon、本节点及上下游节点的版本；不支持在 Forge 1.x 部署中只替换单个节点。可执行产物也需要使用匹配环境重新构建和部署。仍使用旧技术栈的部署请保留在 `stable/1.x`。

本轮验证的 Python 基线为 `forge-msgs==2.1.0`、`Pillow==13.0.0`、`forge-common==2.1.0`、按需使用的 `forge-robot` / `forge-policy` / `forge-kinematics` / `forge-tool` 为 `2.0.0`，以及 `dora-rs==1.0.1`。同时遵守本仓库的 Python 和 SDK 平台要求。Forge 各包族独立发布，无需强行使用同一个版本号。Rust 节点继续使用已发布的 `forge_msgs` crate `2.0.0` 和 Dora `1.0.1`；Python Msgs `2.1.0` 不要求升级到尚未发布的 Rust `2.1.0`。消息命名空间 `forge_msgs.v1` 保持不变。

这里的 breaking change 指旧技术栈的部署迁移，不代表真机、真实模型或长时间运行已完成验收。实际测试和未完成项见[本轮验证报告](migration/msgs-2.1.0-report.json)。

独立 Dora 策略节点，为 `motion.relative_pose/resolve` 提供 Forge Query。
本地接收 `forge_msgs.JointState`，经 `forge-kinematics` 计算正运动学，
通过 Tool 线协议返回起始位姿和绝对目标位姿；不依赖 `forge-motion-server`。

与 Motion Action provider 相同，进程按 Endpoint 与领域服务分层：

```text
Forge Query Tool Wire
        -> RelativePoseQueryEndpoint
        -> RelativePoseResolver
             -> JointStateCache
             -> ForwardKinematics
             -> frame transform
```

`RelativePoseQueryEndpoint` 只负责 Forge 截止时间、严格参数解析、`ToolResult` 序列化和错误转换。
`RelativePoseResolver` 不依赖 `forge_tool`，负责状态快照、正运动学、坐标系校验与相对位姿数学。
解析是短时单次查询，两者在同一个 Dora 进程内组合；另起 `RelativeQueryServer` 不增加独立的执行或故障边界。

## Node、Endpoint 与 Tool API

| 项目 | 当前实现 |
| --- | --- |
| 生产 Node | 1：`relative_pose_policy`；源码命令 `forge-relative-motion-policy`，打包入口见 `scripts/build_pyinstaller.sh` |
| Tool 接入方式 | Dora `ToolMessage` provider；通过 Gateway 暴露调用入口 |
| 直接 HTTP Tool API | 0；本 Node 不监听 HTTP，调用地址属于 Gateway |
| Endpoint 数 | 1：`motion.relative_pose` |
| operation 数 | 1：`resolve`（Query，最大并发 1） |
| Gateway Tool 数 | 由 `tools.specs` 决定；仓库不固定外部 Tool ID，也不自动增加 robot-control-sim 的 Tool |

调用映射为 `<tool_id from tools.specs> -> motion.relative_pose / resolve -> relative_pose_policy`。
该 Query 读取 `joint_state`，把相对位姿请求解析成绝对目标；它不发送运动目标。
需要运动时，由上层编排另行调用 Motion Action；Query 与后续 Action 不构成原子操作。

完整参数、返回值、frame/单位、状态新鲜度及错误见 [TOOL_CONTRACTS.md](TOOL_CONTRACTS.md)，
实现见 [query.py](src/relative_pose_policy_node/query.py)。

兼容性：当前依赖声明为 `dora-rs>=1.0.1,<2`、`forge-kinematics>=2.0.0,<3`、`forge-msgs>=2.0.0,<3`；以 [pyproject.toml](pyproject.toml) 与 [uv.lock](uv.lock) 为准。 Tool 协议实现来自正式 `forge-tool[dora]` 分发包。 这些声明不构成跨版本互操作保证；使用制品时还需核对 build revision 和 Skill lock。

后续修改 Node 入口、Endpoint 或 Tool API 时，请同步更新本节及对应配置/契约，遵循 [Node README 规范](https://github.com/PhyAgentOS/forge/blob/master/CONTRIBUTING.md#node-readme-contract)。

## 安装与运行

Forge 包从公共索引解析（`forge-msgs>=2.0.0,<3`、`forge-kinematics>=2.0.0,<3`），Tool 协议内置于 `src/forge_tool`：

```bash
uv sync
uv run forge-relative-motion-policy --config relative_pose_policy.yaml
```

配置支持原有单组格式和多组格式。不设置顶层 `groups` 时使用原单组格式：

```yaml
group_name: arm
joint_names: [joint1, joint2, joint3, joint4, joint5, joint6]
urdf_path: ../robots/piper.urdf
base_frame: base_link
tip_frame: link6
```

存在顶层 `groups` 映射时，每个键是组名，每个值严格包含
`joint_names`、`urdf_path`、`base_frame`、`tip_frame`。
所有组共享输入 `joint_state`，按 `group_name` 分发解析：

```yaml
groups:
  xlerobot_left_arm:
    joint_names: [left_arm_shoulder_pan, left_arm_shoulder_lift, left_arm_elbow_flex, left_arm_wrist_flex, left_arm_wrist_roll]
    urdf_path: ../assets/urdf/xlerobot_kinematics.urdf
    base_frame: base_link
    tip_frame: left_arm_tcp
  xlerobot_right_arm:
    joint_names: [right_arm_shoulder_pan, right_arm_shoulder_lift, right_arm_elbow_flex, right_arm_wrist_flex, right_arm_wrist_roll]
    urdf_path: ../assets/urdf/xlerobot_kinematics.urdf
    base_frame: base_link
    tip_frame: right_arm_tcp
```

拒绝混用顶层单组字段与 `groups`，也拒绝空组、重复/空关节列表、组间共享关节及未知字段。
两种格式中的相对 `urdf_path` 都按配置文件目录解析；未知或缺失字段会报错。

## Dora 端口

输入：

- `joint_state`：`forge_msgs.JointState`，仅在进程内缓存，以策略接收时刻计时。
- `tool_in`：Forge `ToolMessage`，包含注册响应与 Query 请求。
- 任意周期输入（例如 `tick`）可驱动租约续期。

输出：

- `tool_out`：注册/注销、Query 响应与 Tool 错误。

运行器组合 `RelativePoseQueryEndpoint`、`RelativePoseResolver`、Forge 公共
`ToolEndpointHandler` 和 `DoraToolEndpointBinding`，不重复实现线协议分发。
Endpoint 级 `EndpointLease` 负责注册与续期。
严格请求/结果契约见 [TOOL_CONTRACTS.md](TOOL_CONTRACTS.md)。

PAOS 维护的 MuJoCo 集成图位于 PhyAgentOS Skill 集合中的 `move-arm-by-ee`。


## 开发

使用 Python 3.12 与 `uv`：

```bash
uv sync --frozen --all-groups
uv run pytest -q
```

`src/forge_tool` 内置协议会自动解析，来源见 `THIRD_PARTY_NOTICES.md`。
可选独立可执行文件通过 `scripts/build_pyinstaller.sh` 构建。

## 许可证

本仓库使用 [Apache License 2.0](LICENSE)。运行时依赖不随源码仓库分发，
保留各自许可证，详见 [NOTICE](NOTICE) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
发布独立可执行文件前审查完整打包制品。

## Forge 2.x 迁移

本分支准备节点版本 `2.0.0`，适配 Dora 1.x，迁移验证锁定 Dora `1.0.1`。使用正式 Forge 2.x 分发包；Common 至少为 `2.1.0`。此次更新包括依赖锁文件与各独立可执行入口。

每轮报告必须列出仓库、改动和测试证据，包括各节点的 `dora run` 记录，以及包含 `adapter-forge-gateway` 的串联测试。缺少硬件或模型的验收项保持待验证。源码 PR 不等于正式发布；整体验收通过后再同步 GitLab。

## 分版本发布

**发布规则（强制）：** 合并版本/锁文件修改 → 在已审查提交上创建 annotated 版本标签 → 从该标签精确构建 → 校验产物 → 发布。禁止使用移动分支、未打标签的提交构建 Release，禁止覆盖已发布标签。

| 维护线 | 源码 | 节点/包版本 | 运行时 |
| --- | --- | --- | --- |
| Forge 1.x | `stable/1.x` | `1.x`，标签 `v1.X.Y` | Forge 1.x / Dora 0.4.x |
| Forge 2.x | `master` | `2.x`，标签 `v2.X.Y` | Forge 2.x / Dora 1.x |

**旧版版本号统一：** `stable/1.x` 原为 0.x 的节点以 **1.0.0** 发布，保留 Forge 1.x / Dora 0.4.x 依赖与运行行为。已有 1.x 版本保留。节点/包主版本与 Forge 兼容线一致，不再接受 0.x 发布标签。

两条线均从 `master` 运行 **Build versioned release**。先将版本和锁文件修改通过 PR 合并至对应源码分支，再在已审查提交上创建未占用的 **annotated** 标签，标签必须匹配包元数据。禁止移动已有标签或复用已发布版本。工作流使用自身已审查的发布工具与精确标签源码，旧标签无需包含新发布脚本。

```bash
# 替换为已存在、已审查、未发布且与源码元数据一致的标签。
TAG=v1.X.Y
gh workflow run release.yml --ref master -f release_line=1.x -f tag="$TAG"
TAG=v2.X.Y
gh workflow run release.yml --ref master -f release_line=2.x -f tag="$TAG"
```

流水线校验标签类型、源码提交、分支归属、源码版本及锁定的 Forge/Dora 兼容性；构建源码归档及项目支持的 wheel/sdist，检查 Python 分发元数据与 SHA-256，并创建或附加至 **GitHub Release 草稿**。不覆盖已发布 Release 或产物；发布前检查全部构建结果与验收依据。该流程不发布节点包至 PyPI。

设置 `build_binaries=true` 复用已有 Ubuntu 20.04 二进制工作流，保留原架构、CLI 和归档校验。也可直接运行 `build-ubuntu20.yml`，传入 `ref`、`version`、`release_line`；`ref` 必须为 annotated 标签，不能为移动分支。仅在所有选定任务通过后附加二进制产物。

源码归档保留标签中的文件；外部 SDK/submodule、模型下载与现场配置仍是独立前置条件。依赖或 SDK 构建失败不能视为发布验收通过。构建成功不代表单节点或串联 `dora run`、真机、真实模型、长稳态或回滚验收通过；每条验收链必须包含相同兼容线的 `adapter-forge-gateway`。Forge 2.x 属于 **breaking change**，整个部署的 Forge 库、节点版本与 Dora 必须对齐；1.x 保留在维护分支。
