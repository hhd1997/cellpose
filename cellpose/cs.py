import os
import time
import numpy as np
import torch
from cellpose import models, io, metrics


def calculate_detailed_metrics():
    # ============================================================
    # 1. 路径配置 (请根据你的实际情况检查这三个路径)
    # ============================================================
    img_path = r'E:\cellpose-2.3.2\cellpose\test_images'
    gt_path = r'E:\cellpose-2.3.2\cellpose\test_masks'
    # 注意：确保模型路径末尾没有多余的空格


    print("正在准备数据...")

    # 获取图片列表，同时排除掉可能混在里面的 _seg.npy 文件
    image_files = io.get_image_files(img_path, mask_filter='_seg.npy')

    imgs = []
    true_masks = []

    for f in image_files:
        # A. 读取原图
        imgs.append(io.imread(f))

        # B. 寻找对应的标签文件 (_seg.npy)
        base_name = os.path.basename(f)
        mask_name = base_name.replace('.tif', '_seg.npy')  # 适配 Untitled1.tif -> Untitled1_seg.npy
        mask_full_path = os.path.join(gt_path, mask_name)

        if os.path.exists(mask_full_path):
            # 关键：Cellpose生成的标签是二进制npy，必须这样读取
            data = np.load(mask_full_path, allow_pickle=True).item()
            true_masks.append(data['masks'])
        else:
            print(f"警告：图片 {base_name} 找不到对应的标签文件 {mask_name}")

    n_imgs = len(imgs)
    if n_imgs == 0:
        print("错误：未找到有效的数据，请检查路径。")
        return

    # ============================================================
    # 2. 初始化模型 (RTX 4060 环境)
    # ============================================================
    device = "GPU" if torch.cuda.is_available() else "CPU"


    # 启动模型
    model = models.Cellpose(gpu=torch.cuda.is_available(), model_type="E:/cellpose-2.3.2/ZP/LW/hela/models/CP_hela 5 LW")

    print(f"开始测试... 设备: {device} | 样本量: {n_imgs}")

    # ============================================================
    # 3. 推理速度测试 (FPS)
    # ============================================================
    # 预热 (第一次运行通常包含加载开销，不计入测速)
    _ = model.eval(imgs[0], channels=[0, 0], diameter=30)

    start_time = time.time()
    # 执行批量推理
    masks_pred, flows, styles, diams = model.eval(imgs, channels=[0, 0], diameter=30)
    end_time = time.time()

    total_time = end_time - start_time
    fps = n_imgs / total_time

    # ============================================================
    # 4. 精度指标计算 (Precision, F1, mAP)
    # ============================================================
    print("正在计算精度指标...")
    # 定义 IoU 阈值从 0.5 到 0.95，步长 0.05
    iou_thresholds = np.arange(0.5, 1.0, 0.05)

    # 计算 AP, TP, FP, FN
    ap, tp, fp, fn = metrics.average_precision(true_masks, masks_pred, threshold=iou_thresholds)

    # 提取 mAP50
    map50 = ap[:, 0].mean()
    # 提取 mAP50-95
    map50_95 = ap.mean()

    # 计算 Precision 和 F1 (基于 IoU=0.5 阈值)
    sum_tp = tp[:, 0].sum()
    sum_fp = fp[:, 0].sum()
    sum_fn = fn[:, 0].sum()

    precision = sum_tp / (sum_tp + sum_fp + 1e-6)
    recall = sum_tp / (sum_tp + sum_fn + 1e-6)
    f1_score = 2 * (precision * recall) / (precision + recall + 1e-6)

    # ============================================================
    # 5. 打印最终性能报告表
    # ============================================================
    print("\n" + "=" * 90)
    # 这里的表头完全对应你的图片需求
    header = f"{'Precision':<12} | {'F1 Score':<12} | {'FPS (RTX4060)':<18} | {'mAP50':<12} | {'mAP50-95':<12}"
    print(header)
    print("-" * 90)

    fps_display = f"{fps:.2f}"
    results = f"{precision:<12.4f} | {f1_score:<12.4f} | {fps_display:<18} | {map50:<12.4f} | {map50_95:<12.4f}"
    print(results)
    print("=" * 90)


if __name__ == "__main__":
    try:
        calculate_detailed_metrics()
    except Exception as e:
        print(f"\n运行中发生错误: {e}")
        print("排查建议：")
        print("1. 检查模型路径是否正确，是否包含空格。")
        print("2. 检查 test_masks 文件夹里是否全是 _seg.npy 文件。")