#!/usr/bin/env bash
# RunPod pod 引导脚本。在每个新 pod 上跑一次。
#
#   bash /workspace/repos/dfa-vla/scripts/runpod_setup.sh
#
# 处理 RunPod + LIBERO 组合上最容易踩的坑：
#   1. 容器盘随 pod 销毁 -> 所有持久内容放 /workspace 网络卷
#   2. HF_HOME 不改 -> 每次开 pod 重下 14GB 权重
#   3. MuJoCo 在无头容器里默认走 GLFW -> 直接崩；必须 MUJOCO_GL=egl
set -euo pipefail

WS=/workspace
REPOS=$WS/repos
export DEBIAN_FRONTEND=noninteractive

echo "==> 检查网络卷"
if ! mountpoint -q $WS 2>/dev/null && [ ! -d $WS ]; then
    echo "错误：$WS 不存在。开 pod 时必须挂 Network Volume，否则一切随 pod 销毁。" >&2
    exit 1
fi
mkdir -p "$WS"/{hf_cache,datasets,runs} "$REPOS"

echo "==> 系统依赖（MuJoCo/robosuite 无头渲染）"
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
    git git-lfs tmux htop rsync unzip build-essential \
    libgl1 libglew-dev libosmesa6-dev libegl1 libglib2.0-0 \
    libsm6 libxext6 libxrender1 patchelf ffmpeg >/dev/null
git lfs install --skip-repo >/dev/null 2>&1 || true

echo "==> 环境变量 -> ~/.bashrc"
cat > /etc/profile.d/dfavla.sh <<'ENVEOF'
# --- DFA-VLA / RunPod ---
export HF_HOME=/workspace/hf_cache
export HUGGINGFACE_HUB_CACHE=/workspace/hf_cache/hub
export TORCH_HOME=/workspace/hf_cache/torch
export TRANSFORMERS_CACHE=/workspace/hf_cache/transformers

# 无头渲染：不设这个，LIBERO 评测会直接报 GL context 错误
export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
export MUJOCO_EGL_DEVICE_ID=0

export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export DFAVLA_RUNS=/workspace/runs
ENVEOF
grep -q dfavla.sh ~/.bashrc || echo 'source /etc/profile.d/dfavla.sh' >> ~/.bashrc
# shellcheck disable=SC1091
source /etc/profile.d/dfavla.sh

echo "==> 仓库"
clone_if_absent() {  # $1=url $2=dir
    if [ ! -d "$REPOS/$2" ]; then
        git clone --depth 1 "$1" "$REPOS/$2"
    else
        echo "    $2 已存在，跳过"
    fi
}
clone_if_absent https://github.com/openvla/openvla.git openvla
clone_if_absent https://github.com/Lifelong-Robot-Learning/LIBERO.git LIBERO

echo "==> Python 依赖"
pip install -q --upgrade pip
# torch 按 pod 镜像自带的 CUDA 版本来；RunPod 的 pytorch 模板通常已装好
python -c "import torch" 2>/dev/null || \
    pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install -q transformers peft accelerate timm einops \
    wandb tensorboard jsonlines opencv-python-headless

( cd "$REPOS/LIBERO"  && pip install -q -e . )
( cd "$REPOS/openvla" && pip install -q -e . )

echo "==> 自检"
python - <<'PYEOF'
import json, os, subprocess, sys, torch

info = {
    "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    "gpu_count": torch.cuda.device_count(),
    "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1)
               if torch.cuda.is_available() else None,
    "torch": torch.__version__,
    "cuda": torch.version.cuda,
    "mujoco_gl": os.environ.get("MUJOCO_GL"),
    "hf_home": os.environ.get("HF_HOME"),
}

def sha(p):
    try:
        return subprocess.check_output(
            ["git", "-C", p, "rev-parse", "HEAD"], text=True).strip()[:12]
    except Exception:
        return None

info["openvla_sha"] = sha("/workspace/repos/openvla")
info["libero_sha"] = sha("/workspace/repos/LIBERO")

os.makedirs("/workspace/runs", exist_ok=True)
with open("/workspace/runs/pod_meta.json", "w") as f:
    json.dump(info, f, indent=2)

print(json.dumps(info, indent=2))
if not torch.cuda.is_available():
    print("\n警告：未检测到 GPU。", file=sys.stderr)
if info["vram_gb"] and info["vram_gb"] < 45:
    print(f"\n警告：{info['vram_gb']}GB 显存，7B LoRA 微调很可能 OOM。"
          "训练请用 A100 80GB；这张卡适合做评测。", file=sys.stderr)
PYEOF

echo
echo "==> 渲染自检（LIBERO 在无头容器里能不能出图）"
python - <<'PYEOF' || echo "渲染自检失败 —— 先解决这个再跑评测，否则所有 rollout 都会挂"
import os
os.environ.setdefault("MUJOCO_GL", "egl")
import numpy as np
from libero.libero import benchmark
bm = benchmark.get_benchmark_dict()["libero_spatial"]()
print(f"  libero_spatial: {bm.n_tasks} tasks, task[0] = {bm.get_task(0).name}")
print("  OK（完整渲染测试请在第一次评测时确认 obs 图像非全黑）")
PYEOF

cat <<'EOF'

============================================================
setup 完成。

下一步（协议 Gate 0）：
  1. tmux new -s gate0
  2. 在 openvla 仓库里按官方 LIBERO 微调配方跑 libero_spatial，单卡 LoRA
  3. 记录实测墙钟时间，填进 EXPERIMENT_PROTOCOL.md §4
  4. python scripts/estimate_cost.py --train-hours <实测> ...

提醒：
  * 长任务一律在 tmux 里跑，SSH 断线不会杀进程
  * interruptible 实例必须配 checkpoint-resume（RUNPOD_PLAN.md §4）
  * 定期把 /workspace/runs 同步到 RunPod 之外，网络卷销毁 = 回到原点
============================================================
EOF
