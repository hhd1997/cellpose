import numpy as np
import shutil
import random
import cv2
from cellpose.mb import Center
import pandas as pd
import os
import time
from cellpose import models, io
from cellpose.source import file

start_time = time.time()


def draw_cross(img, center, size, color, thickness):
    cx, cy = center
    half_size = size // 2
    cv2.line(img, (cx - half_size, cy), (cx + half_size, cy), color, thickness)
    cv2.line(img, (cx, cy - half_size), (cx, cy + half_size), color, thickness)


def _draw_dashed_line(img, pt1, pt2, color, thickness=2, dash_len=10):
    x0, y0 = pt1
    x1, y1 = pt2
    dx = x1 - x0
    dy = y1 - y0
    length = np.hypot(dx, dy)
    if length == 0:
        return
    dx /= length
    dy /= length

    step = dash_len * 2
    n = int(np.ceil(length / step))

    for i in range(n):
        s = i * step
        e = s + dash_len
        if e > length:
            e = length

        xs = int(x0 + dx * s)
        ys = int(y0 + dy * s)
        xe = int(x0 + dx * e)
        ye = int(y0 + dy * e)
        cv2.line(img, (xs, ys), (xe, ye), color, thickness, cv2.LINE_AA)


def draw_dashed_contours(image, masks,
                         color=(0, 255, 255),
                         thickness=7,
                         dash_len=7):
    for mask in masks:
        mask_img = (mask * 255).astype(np.uint8)
        contours, _ = cv2.findContours(mask_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            cnt = cv2.approxPolyDP(cnt, 1.0, True)
            for i in range(len(cnt)):
                pt1 = tuple(cnt[i][0])
                pt2 = tuple(cnt[(i + 1) % len(cnt)][0])
                _draw_dashed_line(image, pt1, pt2, color, thickness, dash_len)
    return image


def wait_for_file_path(file, check_interval=1):
    while not os.path.exists(file):
        elapsed_time = time.time() - start_time
        formatted_time = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))
        print(f"\r程序已运行: {formatted_time} - 文件路径 '{file}' 不存在，等待文件接入", end='', flush=True)
        time.sleep(check_interval)


def apply_uniform_color(image, masks, color=(255, 0, 0)):
    if len(image.shape) == 2 or image.shape[2] != 3:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

    for mask in masks:
        mask = mask.astype(bool)
        image[mask] = color
    return image


# ===================== 主循环 =====================
while True:
    # 请手动填写监听的文件路径

    wait_for_file_path(file)
    custom_model_path = "E:/cellpose-2.3.2/ZP/hela/models/CP_20260108_helacmj"
    cellpose_model = models.CellposeModel(gpu=True, pretrained_model=custom_model_path)
    img = cv2.imread(file)
    channels = [0, 0]
    masks, flows, styles = cellpose_model.eval(img, channels=channels)

    a = Center  # 探针中心点

    # ===================== 探针中心转整数，定义矩形区域 =====================
    cx_probe = int(round(a[0]))
    cy_probe = int(round(a[1]))
    half_width = 220
    half_height = 220
    # 矩形四边界（包含边界）
    rect_x1 = cx_probe - half_width
    rect_y1 = cy_probe - half_height
    rect_x2 = cx_probe + half_width
    rect_y2 = cy_probe + half_height
    # =======================================================================

    # ===================== ✅ 核心修改：只保留中心点在矩形内的细胞 =====================
    cell_ids = np.unique(masks)
    cell_ids = cell_ids[cell_ids != 0]  # 剔除背景0
    keep_masks = []  # 存储符合条件的细胞掩码

    for cid in cell_ids:
        cell_mask = (masks == cid).astype(np.uint8)
        # 计算当前细胞的中心点
        moments = cv2.moments(cell_mask)
        if moments["m00"] != 0:  # 避免除零错误
            cx = moments["m10"] / moments["m00"]  # 浮点型中心点，保留精度
            cy = moments["m01"] / moments["m00"]
            # 判断中心点是否在矩形内/边界上：x∈[x1,x2] 且 y∈[y1,y2]
            if (rect_x1 <= cx <= rect_x2) and (rect_y1 <= cy <= rect_y2):
                keep_masks.append(cell_mask.astype(bool))
    # ==================================================================================

    if len(img.shape) == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    # 绘制红色矩形框（探针中心区域）
    cv2.rectangle(img, (rect_x1, rect_y1), (rect_x2, rect_y2), (0, 0, 255), 4)

    # 绘制符合条件细胞的虚线轮廓
    img = draw_dashed_contours(img, keep_masks)
    excel = pd.DataFrame(columns=['X', 'Y'])

    # 遍历符合条件的细胞，绘制中心点、计算探针相对坐标
    for idx, mask in enumerate(keep_masks):
        mask_uint8 = (mask * 255).astype(np.uint8)
        moments = cv2.moments(mask_uint8)
        if moments["m00"] != 0:
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
        else:
            cx, cy = -1, -1

        # 绘制细胞中心点黄色十字
        if cx != -1 and cy != -1:
            draw_cross(img, (cx, cy), 20, (0, 255, 255), 4)

        # 计算探针相对坐标（保留浮点精度后四舍五入）
        probe_y = round((a[0] - cx) * 0.2, 2)
        probe_x = round((a[1] - cy) * 0.2, 2)

        # 绘制探针中心红色粗十字
        draw_cross(img, (cx_probe, cy_probe), 20, (0, 0, 255), 8)
        # 追加坐标到CSV
        new_row = pd.DataFrame({'X': [probe_x], 'Y': [probe_y]})
        excel = pd.concat([excel, new_row], ignore_index=True)
        # 按X轴升序排序
        excel = excel.sort_values(by='X', ascending=True).reset_index(drop=True)

    # 输出原始坐标CSV
    excel.to_csv('1.csv', index=False)
    df1 = pd.read_csv('1.csv')
    start_contain = pd.DataFrame(columns=['X', 'Y'])

    # 筛选X/Y绝对值小于50的点，转换为10^-6量级
    for index, row in df1.iterrows():
        x1, y1 = row['X'], row['Y']
        if abs(x1) < 50 and abs(y1) < 50:
            d_x = float((x1) * 10 ** -6)
            d_y = float((y1) * 10 ** -6)
            new2_row = pd.DataFrame({'X': [d_x], 'Y': [d_y]})
            start_contain = pd.concat([start_contain, new2_row], ignore_index=True)

    # 筛选X>30且Y绝对值>90的点，统计相邻点数量
    c = []
    x1 = df1['X'].values
    y1 = df1['Y'].values
    for i in range(len(x1)):
        if x1[i] > 30 and abs(y1[i]) > 90:
            count = 0
            for k in range(len(x1)):
                if i != k and abs(x1[i] - x1[k]) < 50 and abs(y1[i] - y1[k]) < 50:
                    count += 1
            if count >= 1:
                c.append(i)

    # 处理筛选后的点，追加到start_contain
    if c:
        net_x, net_y = x1[c], y1[c]
        chosen_x, chosen_y = np.abs(x1[c]), np.abs(y1[c])
        total_abs_values = chosen_x + chosen_y
        min_idx = np.argmin(total_abs_values)
        min_chosen_x = net_x[min_idx]
        min_chosen_y = net_y[min_idx]
        diff_x = float((min_chosen_x) * 10 ** -6)
        diff_y = float((min_chosen_y) * 10 ** -6)
        new3_row = pd.DataFrame({'X': [diff_x], 'Y': [diff_y]})
        start_contain = pd.concat([start_contain, new3_row], ignore_index=True)
        start_contain.to_csv('2.csv', index=False)
    else:
        print("没有找到符合条件的筛选点")

    # 按距离生成路径并输出到hhd.csv
    try:
        df2 = pd.read_csv('2.csv')
        if not df2.empty:
            current_point = df2.iloc[0]
            path = [current_point]
            remaining_points = df2.iloc[1:].reset_index(drop=True)

            # 贪心算法找最近点，生成路径
            while not remaining_points.empty:
                distances = np.sqrt((remaining_points['X'] - current_point['X']) ** 2 +
                                    (remaining_points['Y'] - current_point['Y']) ** 2)
                nearest_index = distances.idxmin()
                current_point = remaining_points.iloc[nearest_index]
                path.append(current_point)
                remaining_points = remaining_points.drop(index=nearest_index).reset_index(drop=True)

            path_df = pd.DataFrame(path)
            path_df.to_csv('F:/Users/hhd/Desktop/jpk/hhd.csv', index=False)
    except Exception as e:
        print(f"无有效路径点，原因：{e}")

    # 删除临时CSV文件
    for temp_file in ['1.csv', '2.csv']:
        if os.path.exists(temp_file):
            os.remove(temp_file)

    # 保存标注后的图片，删除原始输入文件
    cv2.imwrite("cs7.18.jpg", img)
    if os.path.exists(file):
        os.remove(file)