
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




def draw_cross(img, center, size, color, thickness):
    """
     Draw cross mark at target coordinate on image
     :param img: Input BGR image array
     :param center: Tuple (cx, cy) target coordinate
     :param size: Total pixel length of cross line
     :param color: BGR color tuple for cross
     :param thickness: Line thickness of cross
     """
    cx, cy = center
    half_size = size // 2

    # Draw horizontal cross line
    cv2.line(img, (cx - half_size, cy), (cx + half_size, cy), color, thickness)
    # Draw vertical cross line
    cv2.line(img, (cx, cy - half_size), (cx, cy + half_size), color, thickness)
def _draw_dashed_line(img, pt1, pt2, color, thickness=2, dash_len=10):
    """
    Draw single dashed straight line between two points
    :param img: Target image to draw on
    :param pt1: Start coordinate (x,y)
    :param pt2: End coordinate (x,y)
    :param color: BGR line color
    :param thickness: Line pixel thickness
    :param dash_len: Pixel length of solid dash segment / blank gap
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

    step = dash_len * 2           # Full dash cycle: solid segment + blank gap
    n = int(np.ceil(length / step))

    for i in range(n):
        s = i * step
        e = s + dash_len
        if e > length:
            e = length

        # Calculate start and end pixel of current solid dash
        xs = int(x0 + dx * s)
        ys = int(y0 + dy * s)
        xe = int(x0 + dx * e)
        ye = int(y0 + dy * e)

        cv2.line(img, (xs, ys), (xe, ye), color, thickness, cv2.LINE_AA)


def draw_dashed_contours(image, masks,
                         color=(0, 255, 255),
                         thickness=7,
                         dash_len=7):#4,5
    """
    Draw yellow dashed contour for all cell segmentation masks
    :param image: Original input BGR image
    :param masks: List of binary cell mask arrays, each mask represents one single cell
    :param color: BGR color for contour dash line
    :param thickness: Contour line pixel thickness
    :param dash_len: Pixel length of dash segment
    :return: Image overlayed with dashed cell contours
    """
    for mask in masks:
        mask_img = (mask * 255).astype(np.uint8)
        # Extract external cell contour from binary mask
        contours, _ = cv2.findContours(mask_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            # Approximate contour polygon to smooth dash rendering
            cnt = cv2.approxPolyDP(cnt, 1.0, True)
            for i in range(len(cnt)):
                pt1 = tuple(cnt[i][0])
                pt2 = tuple(cnt[(i + 1) % len(cnt)][0])
                _draw_dashed_line(image, pt1, pt2, color, thickness, dash_len)

    return image



def wait_for_file_path(file, check_interval=1):
    """
    Block program execution until target file exists, print real-time waiting log
    :param file: Full path of target monitoring file
    :param check_interval: Time interval (seconds) between each existence check
    """
    while not os.path.exists(file):
        elapsed_time = time.time() - start_time
        formatted_time = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))
        print(f"\rProgram running time: {formatted_time} - File '{file}' not found，waiting for file input", end='', flush=True)
        time.sleep(check_interval)
# 加载模型
def apply_uniform_color(image, masks, color=(255, 0, 0)):
    """
      Fill all segmented cell regions with identical solid color
    :param image: Raw input image (grayscale or BGR)
    :param masks: List of binary cell segmentation masks
    :param color: BGR fill color for cell areas
    :return: Image with solid color filled cell regions
    """
    # Convert single-channel grayscale image to 3-channel BGR
    if len(image.shape) == 2 or image.shape[2] != 3:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

    for mask in masks:  # Iterate over each segmentation mask
        mask = mask.astype(bool)  # Convert array to boolean type
        image[mask] = color  # Fill target regions with uniform color

    return image

# Main infinite auto-detection loop
while 1:
            # Block until target image file is detected
            wait_for_file_path(file)
            # Custom trained Cellpose model directory
            custom_model_path = "E:/cellpose/data/hela/models/CP_hela 5 LW"
            # Load Cellpose segmentation model with GPU acceleration
            cellpose_model = models.CellposeModel(gpu=True, pretrained_model=custom_model_path)
            # Read raw input image
            img = cv2.imread(file)
            # Segmentation channel config: single grayscale image uses [0,0]
            channels = [0, 0]
            # Execute cell segmentation inference
            masks, flows, styles = cellpose_model.eval(img, channels=channels)

            # Extract unique cell IDs, exclude background ID=0
            cell_ids = np.unique(masks)[1:]
            # Split single integer mask array into independent binary mask for each single cell
            cell_masks = [(masks == id) for id in cell_ids]








            # Convert grayscale image to BGR if single channel
            if len(img.shape) == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            # Probe tip center coordinate loaded from external module
            a = Center
            # Rectangle drawing parameters for ROI box around probe tip
            half_width = 250
            half_height = 250
            # Calculate four corner coordinates of ROI rectangle
            top_left = (a[0] - half_width, a[1] - half_height)
            top_right = (a[0] + half_width, a[1] - half_height)
            bottom_right = (a[0] + half_width, a[1]+ half_height)
            bottom_left = (a[0] - half_width, a[1] + half_height)
            q1=(int(top_left[0]),int(top_left[1]))
            q2=(int(bottom_right[0]),int(bottom_right[1]))
            print(a)
            # Draw red ROI bounding box around probe tip area
            cv2.rectangle(img, q1, q2 ,(0, 0, 255), 4)



            # Initialize empty dataframe to store cell centroid coordinate data

            excel = pd.DataFrame(columns=['X', 'Y'])

            # Overlay dashed yellow cell contour on original image
            img = draw_dashed_contours(img, cell_masks)
            # Iterate each single cell mask to calculate centroid
            for idx, mask in enumerate(cell_masks):
                mask_uint8 = (mask * 255).astype(np.uint8)
                # Calculate image moments for centroid computation
                moments = cv2.moments(mask_uint8)
                if moments["m00"] != 0:
                    cx = int(moments["m10"] / moments["m00"])
                    cy = int(moments["m01"] / moments["m00"])
                else:
                    # Assign invalid coordinate if mask area equals zero
                    cx, cy = -1, -1

                if cx != -1 and cy != -1:
                    # Draw yellow cross mark at cell centroid
                    draw_cross(img, (cx, cy), 20, (0, 255, 255), 4)



                # Convert pixel coordinate to actual physical micrometer coordinate (scale factor -0.2 um/pixel)
                probe_y = round((cx - a[0]) * -0.2, 2)
                probe_x = round((cy - a[1]) * -0.2, 2)
                disC=(probe_x,probe_y)
                # Draw red cross mark at AFM probe tip center
                draw_cross(img, (int(a[0]), int(a[1])), 20, (0, 0, 255), 4)
                # Append current cell physical coordinate to dataframe
                new_row = pd.DataFrame({'X': [probe_x], 'Y': [probe_y]})
                excel = pd.concat([excel, new_row], ignore_index=True)
                # Sort all cell data by X axis coordinate ascending
                excel = excel.sort_values(by='X', ascending=True).reset_index(drop=True)
            # Export all cell centroid physical coordinates to temporary csv file
            excel.to_csv('1.csv', index=False)
            df1 = pd.read_csv('1.csv')

            # Initialize dataframe to store target measurement points
            start_contain = pd.DataFrame(columns=['X', 'Y'])
            # Filter cells within 50 um range of probe tip as primary target points
            for index,row in df1.iterrows():
                x1, y1 = row['X'], row['Y']

                if abs(x1) <50 and abs(y1)<50:
                    # Convert micrometer unit to meter (10^-6 m)
                    d_x = float((x1) * 10 ** -6)
                    d_y = float((y1) * 10 ** -6)
                    new2_row = pd.DataFrame({'X': [d_x], 'Y': [d_y]})

                    start_contain= pd.concat([start_contain, new2_row], ignore_index=True)

            c = []
            x1 = df1['X'].values
            y1 = df1['Y'].values
            # Screen candidate cell clusters matching position threshold rules
            for i in range(len(x1)):
                #Position filter: X > 30 um, absolute Y offset >90 um from probe tip
                if x1[i] > 30 and abs(y1[i]) > 90:
                    count = 0
                    # Count neighbor cells within 50 um offset range of current candidate
                    for k in range(len(x1)):
                        if i != k and abs(x1[i]-x1[k]) < 50 and abs(y1[i] - y1[k]) < 50:
                            count += 1
                    # Keep candidate if at least 1 adjacent neighbor cell exists
                    if count >=1:
                        c.append(i)
            if c:
                # Extract all qualified candidate cluster coordinates
                net_x, net_y = x1[c], y1[c]
                chosen_x, chosen_y = np.abs(x1[c]), np.abs(y1[c])
                # Select candidate with minimal absolute distance sum to probe tip
                total_abs_values = chosen_x + chosen_y
                min_idx = np.argmin(total_abs_values)
                min_chosen_x = net_x[min_idx]
                min_chosen_y = net_y[min_idx]
                # Convert micrometer to meter unit
                diff_x = float((min_chosen_x) * 10**-6)
                diff_y = float((min_chosen_y) * 10**-6)

                print(f"Point with minimum absolute value: ({min_chosen_x}, {min_chosen_y})")
                new3_row = pd.DataFrame({'X': [diff_x], 'Y': [diff_y]})
                start_contain = pd.concat([start_contain, new3_row], ignore_index=True)
                # Save filtered target measurement points to temporary csv
                path = '2.csv'
                start_contain.to_csv(path, index=False)

            else:
                # Log message when no qualified cell clusters found
                print("No qualified target points detected")
            # Load filtered target coordinate dataset
            df2=pd.read_csv('2.csv')
            # Initialize traveling path planning: start from first target point
            current_point = df2.iloc[0]
            path = [current_point]
            remaining_points = df2.iloc[1:].reset_index(drop=True)

            # Nearest Neighbor path planning algorithm for AFM measurement sequence
            while not remaining_points.empty:
                # Calculate Euclidean distance from current position to all unvisited points
                distances = np.sqrt((remaining_points['X'] - current_point['X'])**2 +
                                    (remaining_points['Y'] - current_point['Y'])**2)
                # Locate index of closest unvisited point
                nearest_index = distances.idxmin()
                # Update current position and measurement path list
                current_point = remaining_points.iloc[nearest_index]
                path.append(current_point)
                # Remove visited point from candidate pool
                remaining_points = remaining_points.drop(index=nearest_index).reset_index(drop=True)

            # Convert ordered measurement path to dataframe
            path_df = pd.DataFrame(path)
            # Clean up temporary intermediate csv files
            os.remove('1.csv')
            os.remove('2.csv')
            # Export optimized AFM measurement coordinate sequence to target csv file
            path2='F:/Users/hhd/Desktop/jpk/hhd.csv'
            path_df.to_csv(path2, index=False)
            # Save visualized segmentation result image to local disk
            f = "cs7.18.jpg"
            cv2.imwrite(f, img)
            # Delete processed raw input image file to trigger next round detection
            os.remove(file)




























