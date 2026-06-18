
import numpy as np
#import matplotlib.pyplot as plt
#from PIL import Image
import shutil
from cellpose.source import file
import random
import cv2
from cellpose.mb import Center
import pandas as pd
import os
import time
from cellpose import models, io
start_time = time.time()
from cellpose import models

# def draw_dashed_contours(image, masks):
#     """
#     在图像上绘制虚线轮廓。
#     Args:
#         image (numpy.ndarray): 输入图像。
#         masks (numpy.ndarray): 分割结果，每个掩码区域对应一个物体。
#     """
#     for mask in masks:
#         # 将mask转换为二值图像，确保背景为0，前景为255
#         mask_image = (mask * 255).astype(np.uint8)
#
#         # 寻找轮廓
#         contours, _ = cv2.findContours(mask_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#         # 绘制虚线轮廓
#         for contour in contours:
#             for i in range(len(contour)):
#                 pt1 = tuple(contour[i][0])
#                 pt2 = tuple(contour[(i + 1) % len(contour)][0])
#
#                 # 设置虚线样式
#                 cv2.line(image, pt1, pt2, (0, 255, 0), thickness=2, lineType=cv2.LINE_AA)
#
#     return image 实线
def draw_cross(img, center, size, color, thickness):
    cx, cy = center
    half_size = size // 2

    # 绘制水平线
    cv2.line(img, (cx - half_size, cy), (cx + half_size, cy), color, thickness)
    # 绘制垂直线
    cv2.line(img, (cx, cy - half_size), (cx, cy + half_size), color, thickness)
def _draw_dashed_line(img, pt1, pt2, color, thickness=2, dash_len=10):
    """
    在 img 上画一条虚线段（pt1 -> pt2）。
    dash_len 控制每段实线/空白的长度。
    """
    x0, y0 = pt1
    x1, y1 = pt2
    dx = x1 - x0
    dy = y1 - y0
    length = np.hypot(dx, dy)
    if length == 0:
        return
    dx /= length
    dy /= length

    step = dash_len * 2          # 一个完整周期（实+空）
    n = int(np.ceil(length / step))

    for i in range(n):
        s = i * step
        e = s + dash_len
        if e > length:
            e = length

        # 起点/终点
        xs = int(x0 + dx * s)
        ys = int(y0 + dy * s)
        xe = int(x0 + dx * e)
        ye = int(y0 + dy * e)

        cv2.line(img, (xs, ys), (xe, ye), color, thickness, cv2.LINE_AA)


def draw_dashed_contours(image, masks,
                         color=(0, 255, 255),   # 黄色
                         thickness=7,
                         dash_len=7):
    """
    在图像上绘制黄色虚线轮廓。
    Args:
        image (numpy.ndarray): 输入图像。
        masks (numpy.ndarray): 分割结果，每个掩码区域对应一个物体。
    """
    for mask in masks:
        mask_img = (mask * 255).astype(np.uint8)
        contours, _ = cv2.findContours(mask_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            # 把轮廓近似成多边形，可让虚线更平滑，也可省略
            cnt = cv2.approxPolyDP(cnt, 1.0, True)
            for i in range(len(cnt)):
                pt1 = tuple(cnt[i][0])
                pt2 = tuple(cnt[(i + 1) % len(cnt)][0])
                _draw_dashed_line(image, pt1, pt2, color, thickness, dash_len)

    return image



def wait_for_file_path(file, check_interval=1):
    while not os.path.exists(file):
        elapsed_time = time.time() - start_time  # 计算经过的时间
        formatted_time = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))  # 格式化时间为时:分:秒
        print(f"\r程序已运行: {formatted_time} - 文件路径 '{file}' 不存在，等待文件接入", end='', flush=True)
        time.sleep(check_interval)  # 每隔指定的时间检查一次路径
# 加载模型
def apply_uniform_color(image, masks, color=(255, 0, 0)):
    """
    将分割区域填充为统一颜色。

    Args:
        image (numpy.ndarray): 原始图像。
        masks (numpy.ndarray): 分割结果，形状为 (N, H, W) 的布尔数组。
        color (tuple): BGR 颜色值，例如 (0, 0, 255) 表示红色。

    Returns:
        numpy.ndarray: 填充了分割区域颜色的图像。
    """
    if len(image.shape) == 2 or image.shape[2] != 3:  # 确保图像是 3 通道
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

    for mask in masks:  # 遍历每个分割 mask
        mask = mask.astype(bool)  # 转换为布尔数组
        image[mask] = color  # 将目标区域填充为统一颜色

    return image

while 1:

            wait_for_file_path(file)
            custom_model_path = "E:/cellpose-2.3.2/ZP/LW/hela/models/CP_20260108_helacmj"
            cellpose_model = models.CellposeModel(gpu=True, pretrained_model=custom_model_path)  # 细胞质+细胞核分割
            # 读取图像
            img = cv2.imread(file)  # Cellpose的io.imread支持多种格式
            # 分割参数（通道设置：[细胞通道, 细胞核通道]，灰度图设为[0,0]）
            channels = [0, 0]  # 若为RGB图且细胞核在第3通道，可设为[0, 2]（注意通道索引从0开始）
            # 运行分割
            masks, flows, styles = cellpose_model.eval(img, channels=channels)

            # 提取每个细胞的掩码（Cellpose的masks是单通道整数数组，每个细胞用唯一ID标记）
            cell_ids = np.unique(masks)[1:]  # 排除背景（0）
            cell_masks = [(masks == id) for id in cell_ids]








           #把file改成out_img就可以分割各种颜色
            if len(img.shape) == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            a = Center #探针中心点
            #---------------------绘制矩形-------------------------------
            half_width = 250
            half_height = 250

            top_left = (a[0] - half_width, a[1] - half_height)
            top_right = (a[0] + half_width, a[1] - half_height)
            bottom_right = (a[0] + half_width, a[1]+ half_height)
            bottom_left = (a[0] - half_width, a[1] + half_height)
            q1=(int(top_left[0]),int(top_left[1]))
            q2=(int(bottom_right[0]),int(bottom_right[1]))
            print(a)
            #cv2.rectangle(img, q1, q2 ,(0, 0, 255), 4)



            #---------------------------------------分割后取得中心点位置---------------

            excel = pd.DataFrame(columns=['X', 'Y'])

            #colored_image = apply_uniform_color(img, masks, color=(255, 0, 0))#填充统一颜色颜色
            img = draw_dashed_contours(img, cell_masks)

            for idx, mask in enumerate(cell_masks):
                # 计算质心（基于掩码的矩）
                mask_uint8 = (mask * 255).astype(np.uint8)
                moments = cv2.moments(mask_uint8)
                if moments["m00"] != 0:
                    cx = int(moments["m10"] / moments["m00"])  # X坐标
                    cy = int(moments["m01"] / moments["m00"])  # Y坐标
                else:
                    cx, cy = -1, -1

                if cx != -1 and cy != -1:
                    #cv2.circle(img, (cx, cy), 0, (0, 0, 255), 0)# 原始是img，绘制点，如果统一就把img改成colored_image，
                    #draw_cross(img, (cx, cy), 20, (0, 255, 255), 4)
                    #print(f"Mask {index} centroid: ({cx}, {cy})")
                #cv2.circle(img, (cx, cy), 2, (0, 0, 255), 2) #这是不同区域的点
                    print(cx, cy)

                # -----------------开始计算细胞与探针中心点距离-----------
                 # 探针的中心点
                probe_y = round((cx - a[0]) * -0.2, 2)  # 探针的y坐标
                probe_x = round((cy - a[1]) * -0.2, 2)
                disC=(probe_x,probe_y)
                #cv2.putText(img, str(disC), (cx, cy), 0, 0.5,(255, 0, 0), thickness=2, lineType=cv2.LINE_AA)
                #cv2.circle(img, (int(a[0]), int(a[1])), 2, (0, 0, 255), 2)#绘制探针中心点
                #draw_cross(img, (int(a[0]), int(a[1])), 20, (0, 0, 255), 4)
                new_row = pd.DataFrame({'X': [probe_x], 'Y': [probe_y]})
                excel = pd.concat([excel, new_row], ignore_index=True)
                excel = excel.sort_values(by='X', ascending=True).reset_index(drop=True)  # 排序X坐标
            excel.to_csv('1.csv', index=False)
            df1 = pd.read_csv('1.csv')

            #print(a)
            start_contain = pd.DataFrame(columns=['X', 'Y'])
            for index,row in df1.iterrows():
                x1, y1 = row['X'], row['Y']

                if abs(x1) <50 and abs(y1)<50:

                    d_x = float((x1) * 10 ** -6)
                    d_y = float((y1) * 10 ** -6)
                    new2_row = pd.DataFrame({'X': [d_x], 'Y': [d_y]})

                    start_contain= pd.concat([start_contain, new2_row], ignore_index=True)
            #print(start_contain)
            c = []
            x1 = df1['X'].values
            y1 = df1['Y'].values
            for i in range(len(x1)):
                #Check whether the absolute value of the difference between the abscissa and ordinate of the point in Table 1 is greater than 600
                if x1[i] > 30 and abs(y1[i]) > 90:#if x1[i] > 30 and abs(y1[i]) > 90:
                    #print(f"point({x1[i]}, {y1[i]}) meets the condition of distance to probe tip")
                    #Check if there are at least three other points around this point, the absolute value of the abscissa and ordinate difference is less than 250
                    count = 0
                    for k in range(len(x1)):
                        if i != k and abs(x1[i]-x1[k]) < 50 and abs(y1[i] - y1[k]) < 50:
                            count += 1

                    if count >=1:  #There are at least 3 points nearby, plus at least 4 points on its own
                        #print(f"Point({x1[i]}, {y1[i]})  has {count - 1} neighbors that match the criteria.")
                        c.append(i)
            if c:
                # Randomly select a point that matches the criteria
                net_x, net_y = x1[c], y1[c]
                chosen_x, chosen_y = np.abs(x1[c]), np.abs(y1[c])
                # print(f"The selected point coordinates are: ({net_x}, {net_y})")
                total_abs_values = chosen_x + chosen_y
                min_idx = np.argmin(total_abs_values)
                min_chosen_x = net_x[min_idx]
                min_chosen_y = net_y[min_idx]
                diff_x = float((min_chosen_x) * 10**-6)
                diff_y = float((min_chosen_y) * 10**-6)

                print(f"Point with minimum absolute value: ({min_chosen_x}, {min_chosen_y})")
                new3_row = pd.DataFrame({'X': [diff_x], 'Y': [diff_y]})
                start_contain = pd.concat([start_contain, new3_row], ignore_index=True)
                path = '2.csv'
                start_contain.to_csv(path, index=False)

                #path='G/hhd.csv'
            else:
                print("没有找到有关的点")

            df2=pd.read_csv('2.csv')
            # 初始化起点
            current_point = df2.iloc[0]  # 从第一个点开始
            path = [current_point]  # 路径列表
            remaining_points = df2.iloc[1:].reset_index(drop=True)  # 剩余点

            # 迭代寻找最近点
            while not remaining_points.empty:
                # 计算当前点到所有剩余点的欧几里得距离
                distances = np.sqrt((remaining_points['X'] - current_point['X'])**2 +
                                    (remaining_points['Y'] - current_point['Y'])**2)
                # 找到最近点的索引
                nearest_index = distances.idxmin()
                # 更新路径和当前点
                current_point = remaining_points.iloc[nearest_index]
                path.append(current_point)
                # 删除已访问点
                remaining_points = remaining_points.drop(index=nearest_index).reset_index(drop=True)

            # 转换路径为 DataFrame
            path_df = pd.DataFrame(path)
            os.remove('1.csv')
            os.remove('2.csv')
            path2='F:/Users/hhd/Desktop/jpk/hhd.csv'

            path_df.to_csv(path2, index=False)
            #cv2.imshow("Image", img)
            f="cs7.18.jpg"
            cv2.imwrite(f, img)
            os.remove(file)






























