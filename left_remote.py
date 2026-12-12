from bimanual import EncoderArm, SingleArm, Loading
from bimanual.ui import tick
from typing import Dict, Any
import traceback
import time

# 仅左侧遥操作 (基于 test_2023gripper_OpenX5_remote_encoder.py)
# can1 左从   can2 左主


GRIPPER_SCALE = 10
GRIPPER_OFFSET_LEFT = -0.1


def gripper_to_slave_left(enc_rad: float) -> float:
    return GRIPPER_OFFSET_LEFT + abs(enc_rad * GRIPPER_SCALE)


def left_remote(master_left: EncoderArm, slave_left: SingleArm):
    with Loading("左从臂回零"):
        slave_left.go_home(1, wait=True)

    n = 0
    while True:

        if master_left.is_online:
            # 主臂 7 维 [J1..J6, 夹爪扳机原始角]; J1..J6 直接透传, 夹爪映射
            pos = master_left.get_joint_positions()
            slave_left.set_joint_positions(pos[:6], duration=0)
            slave_left.set_gripper_pos(gripper_to_slave_left(pos[6]))

        if slave_left.fault:
            print(f"\n🛑 左从臂安全保护: {slave_left.fault}\n程序退出。")
            raise SystemExit(1)

        tick(n, "运行中 (Ctrl+C 退出)" if master_left.is_online
                else "⚠ 左主臂离线, 从臂保持原位 (上电自动恢复)")
        n += 1

        time.sleep(0.01)          # ~100Hz 协调循环; 200Hz 下发在从臂控制线程里


if __name__ == "__main__":

    # 主臂=编码器 can2, 从臂=电机臂 can1
    master_left_config: Dict[str, Any] = {"can_port": "can2"}
    # 0>2023  2>2025  3>A5
    slave_left_config: Dict[str, Any] = {"can_port": "can1", "type": 0}

    _built = []
    try:
        with Loading(f"连接编码器示教臂 {master_left_config['can_port']}"):
            _built.append(EncoderArm(master_left_config))
        with Loading(f"连接 {slave_left_config['can_port']} / 初始化"):
            _built.append(SingleArm(slave_left_config))
    except Exception:
        traceback.print_exc()
        for _a in _built:
            try:
                _a.close()
            except Exception:
                pass
        raise SystemExit(1)
    master_left, slave_left = _built
    try:
        left_remote(master_left, slave_left)
    except KeyboardInterrupt:
        print("\nCtrl+C -> 左从臂复位并阻尼保护")
        slave_left.go_home(1, wait=True)
        slave_left.protect_mode()
        SingleArm.hold(1.0)
    except SystemExit:
        if slave_left.fault is None:
            slave_left.protect_mode()
        SingleArm.hold(1.0)
        raise
    finally:
        for _a in _built:
            try:
                _a.close()
            except Exception:
                pass
