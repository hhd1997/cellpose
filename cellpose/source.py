import cv2
import time
import os
import subprocess
import logging
#---------------------------------------old=----------------------------------
# start_time = time.time()
# file="F:/Users/hhd/Desktop/jpk/1.tif.tif"
# def wait_for_file_path(file, check_interval=1):
#     while not os.path.exists(file):
#         elapsed_time = time.time() - start_time  # 计算经过的时间
#         formatted_time = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))  # 格式化时间为时:分:秒
#         print(f"\r程序已运行: {formatted_time} - 文件路径 '{file}' 不存在，等待文件接入", end='', flush=True)
#         time.sleep(check_interval)
#         time.sleep(2)
#
# #G:/1.tif.tif
# wait_for_file_path(file)
# target = cv2.imread(file)
# #target = cv2.imread("zp/ces/132.tif")
# #读取模板图片
# template = cv2.imread("j.png")
#-------------------------------------------------------------------------new
start_time = time.time()


file="F:/Users/hhd/Desktop/jpk/1.tif.tif"
def wait_for_file_path(file, check_interval=1):
    while not os.path.exists(file):
        elapsed_time = time.time() - start_time  # 计算经过的时间
        formatted_time = time.strftime("%H:%M:%S", time.gmtime(elapsed_time))  # 格式化时间为时:分:秒
        print(f"\r程序已运行: {formatted_time} - 文件路径 '{file}' 不存在，等待文件接入", end='', flush=True)
        time.sleep(check_interval)
        time.sleep(2)

wait_for_file_path(file)

target = cv2.imread(file)
template = cv2.imread("j.png")
