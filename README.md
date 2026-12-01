# Relative Pose Policy Node

[English](README.md) | [简体中文](README_zh.md)

## Node interfaces and wiring

Resolve a relative end-effector target from the latest joint state and the configured robot model. The query returns a pose that a motion planner can use.

| Entry point | Inputs | Outputs | Typical upstream | Typical downstream |
| --- | --- | --- | --- | --- |
| `forge-relative-motion-policy` | `tick`, `tool_in`, `joint_state` | `tool_out` | gateway / robot | gateway |

Declared commands · [pyproject.toml](pyproject.toml) (`forge-relative-motion-policy`)

Port definitions · [query.py](src/relative_pose_policy_node/query.py) · [runner.py](src/relative_pose_policy_node/runner.py)

[Integration example in the FR3 fake-robot Skill](https://github.com/PhyAgentOS/adapter-franka-fr3/blob/764d8c71a597da6b7a695d7ccce03359ebffc985/examples/03_workflows/paos_move_arm_by_ee/skill/profiles/franka_fake/dataflow.yaml)

### Endpoints and Tool bindings

The provider announces its descriptor over `tool_out` and receives Gateway messages on `tool_in`. Public Tool IDs come from `tools.specs` in the deployment profile.

| Endpoint | Operation | Semantics | What it does |
| --- | --- | --- | --- |
| `motion.relative_pose` | `resolve` | Query | Return the resolved target pose. |

Descriptor and registration · [query.py](src/relative_pose_policy_node/query.py) · [endpoint_lease.py](src/relative_pose_policy_node/endpoint_lease.py) · [runner.py](src/relative_pose_policy_node/runner.py)

| Tool ID in the example profile | Endpoint / operation | Binding source |
| --- | --- | --- |
| `motion.resolve_relative_pose` | `motion.relative_pose / resolve` | [adapter-franka-fr3 / gateway.yaml](https://github.com/PhyAgentOS/adapter-franka-fr3/blob/764d8c71a597da6b7a695d7ccce03359ebffc985/examples/03_workflows/paos_move_arm_by_ee/skill/profiles/franka_fake/gateway.yaml) |

Request and result contracts · [TOOL_CONTRACTS.md](TOOL_CONTRACTS.md)

### Version lines

| Branch | Runtime family | Source for this line |
| --- | --- | --- |
| `master` | Forge 2.x | [pyproject.toml](pyproject.toml) · [interface](src/relative_pose_policy_node/query.py) |
| `stable/1.x` | Forge 1.x | [pyproject.toml](https://github.com/PhyAgentOS/operator-relative-pose-policy/blob/f66fbacc70b2f305a8f029db899f9ea6c759f44d/pyproject.toml) · [interface](https://github.com/PhyAgentOS/operator-relative-pose-policy/blob/f66fbacc70b2f305a8f029db899f9ea6c759f44d/src/relative_pose_policy_node/query.py) |

## BREAKING CHANGE: Forge 2.x / Dora 1.x migration

This migration from Forge 1.x / Dora 0.4.x requires coordinated deployment. Align the Forge packages, Dora CLI/coordinator/daemon, this node and its peer nodes before connecting a dataflow; replacing only one node in a Forge 1.x deployment is unsupported. Rebuild and redeploy executable artifacts with the matching environment. Keep `stable/1.x` for deployments that still use the previous stack.

The validated Python baseline is `forge-msgs==2.1.0`, `Pillow==13.0.0`, `forge-common==2.1.0`, the applicable `forge-robot` / `forge-policy` / `forge-kinematics` / `forge-tool` packages at `2.0.0`, and `dora-rs==1.0.1`. Respect this repository's Python and SDK platform requirements. Forge package families have independent versions. Rust nodes retain the published `forge_msgs` crate `2.0.0` with Dora `1.0.1`; Python Msgs `2.1.0` does not require a nonexistent Rust `2.1.0` release. The `forge_msgs.v1` message namespace remains unchanged.

This notice describes the deployment break from the previous stack; it does not declare hardware, real-model or sustained-run acceptance complete. See [this round's verification report](migration/msgs-2.1.0-report.json) for actual tests and outstanding gates.

Standalone Dora policy node for the Forge Query endpoint `motion.relative_pose/resolve`. It consumes
`forge_msgs.JointState` locally, computes FK through `forge-kinematics`, and returns source and
absolute target poses over the Forge Tool Wire. It has no dependency on `forge-motion-server`.

The process uses the same Endpoint/domain-service layering as the Motion Action provider:

```text
Forge Query Tool Wire
        -> RelativePoseQueryEndpoint
        -> RelativePoseResolver
             -> JointStateCache
             -> ForwardKinematics
             -> frame transform
```

`RelativePoseQueryEndpoint` owns only Forge deadlines, strict wire argument parsing, `ToolResult`
serialization, and Tool/domain error translation. `RelativePoseResolver` is independent of
`forge_tool`; it owns state snapshots, FK, frame validation, and relative-to-absolute pose math.
Both objects are deliberately composed in one Dora policy-node process because resolution is a
short, one-shot query. A separate `RelativeQueryServer` process would add no execution or failure
boundary.

## Node, Endpoint and Tool API

| Item | Current implementation |
| --- | --- |
| Production Nodes | 1: `relative_pose_policy`; source command `forge-relative-motion-policy`; packaged entrypoint is defined in `scripts/build_pyinstaller.sh` |
| Tool integration | Dora `ToolMessage` provider; caller-facing access through Gateway |
| Direct HTTP Tool API | 0; this Node does not listen on HTTP; Gateway owns the invocation URL |
| Endpoints | 1: `motion.relative_pose` |
| Operations | 1: `resolve` (Query, maximum concurrency 1) |
| Gateway Tools | Deployment-defined in `tools.specs`; this repository fixes no external Tool ID and does not automatically add a robot-control-sim Tool |

Invocation mapping: `<tool_id from tools.specs> -> motion.relative_pose / resolve -> relative_pose_policy`.
The Query reads `joint_state` and resolves a relative pose to an absolute target; it sends no motion goal.
An orchestrator must invoke a separate Motion Action to move. Resolution and the subsequent Action are not atomic.

For complete arguments, results, frames/units, state freshness and errors, see [TOOL_CONTRACTS.md](TOOL_CONTRACTS.md).
Implementation: [query.py](src/relative_pose_policy_node/query.py).

Compatibility: current dependency declarations are `dora-rs>=1.0.1,<2`, `forge-kinematics>=2.0.0,<3`, `forge-msgs>=2.0.0,<3`. See [pyproject.toml](pyproject.toml) and [uv.lock](uv.lock). The Tool protocol implementation comes from the official `forge-tool[dora]` distribution. These declarations do not guarantee cross-version interoperability; also check the build revision and Skill lock when using artifacts.

Changes to Node entrypoints, Endpoints or Tool APIs must update this section and the associated configuration/contracts. Follow the [Node README contract](https://github.com/PhyAgentOS/forge/blob/master/CONTRIBUTING.md#node-readme-contract).

## Install and run

Forge packages resolve from public package indexes (`forge-msgs>=2.0.0,<3`, `forge-kinematics>=2.0.0,<3`); the Forge Tool protocol is vendored under `src/forge_tool`:

```bash
uv sync
uv run forge-relative-motion-policy --config relative_pose_policy.yaml
```

Configuration supports a single kinematic group (the original format, unchanged) or multiple
groups. With no top-level `groups` key, the original single-group format applies:

```yaml
group_name: arm
joint_names: [joint1, joint2, joint3, joint4, joint5, joint6]
urdf_path: ../robots/piper.urdf
base_frame: base_link
tip_frame: link6
```

When a top-level `groups` mapping is present, each key is a group name and each value holds exactly
`joint_names`, `urdf_path`, `base_frame`, and `tip_frame`. All groups share one incoming `joint_state`
stream; resolution dispatches on `group_name`:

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

Mixing top-level single-group fields with `groups` is rejected, as are empty `groups`, duplicated or
empty joint lists, joints shared between groups, and unknown fields. Relative `urdf_path` values
resolve against the configuration file's directory in both formats. Unknown or missing configuration
fields are rejected.

## Dora ports

Inputs:

- `joint_state`: `forge_msgs.JointState`, cached only in-process using policy receive time.
- `tool_in`: Forge `ToolMessage` envelopes, including registry responses and Query requests.
- any regular input (for example `tick`) can drive lease renewal.

Output:

- `tool_out`: registration/unregistration, Query responses, and Tool errors.

The runner composes `RelativePoseQueryEndpoint`, `RelativePoseResolver`, Forge's public
`ToolEndpointHandler`, and `DoraToolEndpointBinding`; it does not duplicate Tool Wire dispatch. One
endpoint-level `EndpointLease` registers and renews the descriptor. See
[TOOL_CONTRACTS.md](TOOL_CONTRACTS.md) for the strict request and result contract.

The PAOS-owned MuJoCo integration graph lives in the `move-arm-by-ee` Skill of the
PhyAgentOS skill collection.


## Development

Use Python 3.12 and `uv`:

```bash
uv sync --frozen --all-groups
uv run pytest -q
```

The vendored `forge-tool` protocol under `src/forge_tool` is resolved
automatically; see `THIRD_PARTY_NOTICES.md` for its provenance. The optional
standalone executable can be built with `scripts/build_pyinstaller.sh`.

## License

[Apache License 2.0](LICENSE). Runtime dependencies are not distributed with
this source repository and retain their respective licenses; see
[NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Review the complete bundled artifact before publishing standalone executables.

## Forge 2.x migration

This branch prepares node version `2.0.0` for Dora 1.x, frozen to Dora `1.0.1` for migration validation. It uses the official Forge 2.x distributions; Common is at least `2.1.0`. Regenerated locks and all executable entrypoints are part of the change.

Every change report must list repository, changes and test evidence, including per-node `dora run` records and a chained test containing `adapter-forge-gateway`. Unavailable hardware/model checks remain pending. Source PRs do not publish stable releases or synchronize GitLab; synchronization follows full acceptance.

ToolEndpoint implementations now come from `forge-tool[dora]>=2.0.0,<3`. The former repository-local Tool copy and private message imports are removed; messages use the public `forge_msgs.ToolMessage`.

## Versioned releases

**Mandatory tag-first release rule:** merge the version/lock change, create an annotated version tag on that reviewed commit, build that exact tag, validate the artifacts, then publish. Moving branch names, untagged commit IDs and replacement of published tags are not release inputs.

| Release line | Source | Node/package version | Runtime |
| --- | --- | --- | --- |
| Forge 1.x | `stable/1.x` | `1.x`, tag `v1.X.Y` | Forge 1.x / Dora 0.4.x |
| Forge 2.x | `master` | `2.x`, tag `v2.X.Y` | Forge 2.x / Dora 1.x |

**Legacy normalization:** nodes previously at 0.x on `stable/1.x` release as **1.0.0**, retaining Forge 1.x / Dora 0.4.x dependencies and runtime behavior. Existing 1.x package versions are retained. Node/package majors now follow the Forge compatibility line; a 0.x tag is rejected.

Run **Build versioned release** from `master` for either line. First merge the version/lock changes into the selected source branch, then create an unused **annotated** tag on that reviewed commit. The tag must match package metadata. Never move existing tags or reuse a published version. Dispatch uses the workflow's reviewed tooling with the exact tagged source, so legacy tags need not contain the new release helper.

```bash
# Replace with an existing, reviewed and unpublished tag matching source metadata.
TAG=v1.X.Y
gh workflow run release.yml --ref master -f release_line=1.x -f tag="$TAG"
TAG=v2.X.Y
gh workflow run release.yml --ref master -f release_line=2.x -f tag="$TAG"
```

The workflow verifies tag type, source commit, branch ancestry, source version and locked Forge/Dora compatibility. It builds source archives and wheel/sdist where supported, checks Python distribution metadata and SHA-256, and creates or attaches to a **draft GitHub Release**. Published releases/assets are not overwritten; review all build results and acceptance evidence before publishing. This workflow does not publish node packages to PyPI.

Set `build_binaries=true` to call the existing Ubuntu 20.04 binary workflow; its existing architecture, CLI and archive checks remain in force. You can also run `build-ubuntu20.yml` directly with `ref`, `version` and `release_line`; `ref` must be an annotated tag, not a moving branch. Binary artifacts are attached only after all selected jobs succeed.

The source archive preserves the tagged tree; external SDKs/submodules, model downloads and site configuration remain separate prerequisites. A dependency or SDK build failure is not successful release acceptance. Build success does not establish single-node or Gateway-chain `dora run`, hardware, real-model, sustained-run or rollback acceptance. Every acceptance chain must include `adapter-forge-gateway` from the same compatibility line. Forge 2.x is a **breaking change**: align Forge libraries, node versions and Dora across the entire deployment; keep 1.x on its maintenance branch.
