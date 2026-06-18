============================================================
Cellpose Single-cell Segmentation & AFM Image Bidirectional Synchronization Project
============================================================

1. Project Introduction
This project builds a complete unattended automatic workflow: Cellpose manual annotation - model training - automatic segmentation inference - AFM cell centroid coordinate calculation - bidirectional file synchronization between local device and remote server. It is specially developed for atomic force microscope (AFM) cell mechanical measurement experiments.

2. Core Code Description (Two Main Scripts)
【1】auto.py: Automatic Cell Segmentation & Coordinate Calculation Program (Cell segmentation inference main program)
Functions: Load custom trained Cellpose weights for single-cell instance segmentation; extract cell contours and centroid pixel coordinates; convert pixel coordinates to actual physical coordinates with AFM calibration coefficient; output coordinate table files and visualized segmentation images.

【2】autosyn2.py: Bidirectional SFTP File Synchronization Program (Bidirectional automatic file synchronization main program)
Functions: Real-time monitoring of file changes in local and remote server directories; support bidirectional synchronization for file creation, modification and deletion; automatically download new images from remote server and trigger predict.py for cell segmentation; built-in automatic reconnection, operation retry, log recording and junk file filtering modules.

3. Operating Environment
Operating System: Windows 11
Python Version: 3.8.20
Deep Learning Framework: PyTorch 2.4.1+cu118, complete CUDA environment with valid GPU acceleration
Required Dependencies: cellpose, opencv-python, paramiko, watchdog, numpy

4. Step-by-Step Operation Guide
Step 1: Annotate Datasets via Cellpose GUI
1. Run command in terminal: python -m cellpose to launch the official graphical annotation interface
2. Import bright-field cell microscopic images (TIFF format), set single grayscale input channel
3. Manually revise auto-generated segmentation masks, add missing cell masks and delete wrong segmentation regions
4. Export mask files with suffix _seg.npy, match original images and mask files one-to-one to build training dataset

Step 2: Train Custom Cellpose Model
1. Conduct small-sample transfer learning based on official pre-trained cyto model
2. Key training hyperparameters: initial learning rate 0.1, weight decay 0.0001, total 100 training epochs, average cell diameter 30 pixels
3. Enable official built-in data augmentation functions, adopt GPU acceleration for training, and save final custom segmentation weights

Step 3: Local Test for Automatic Segmentation
1. Modify custom model path and pixel calibration coefficient (0.2μm per pixel) in predict.py
2. Run predict.py directly; the program will automatically process input images, segment cells and export coordinate results

Step 4: Start Bidirectional SFTP Synchronization Service
1. Modify server IP, port, account password, local and remote directory paths in autosyn2.py
2. Run autosyn2.py; full initial file synchronization will be executed first, followed by real-time background directory monitoring
3. New images uploaded from remote server will be downloaded automatically, and segmentation program will be triggered automatically to realize fully automatic closed-loop operation

5. Core Technical Details
1. Coordinate conversion: Take AFM probe tip as the origin point, and calculate actual physical cell position with the calibration coefficient of 0.2μm per pixel
2. Synchronization mechanism: Support automatic reconnection after disconnection and retry for failed operations; automatically filter log files and temporary cache files
3. Whole workflow: Remote image upload - automatic download - automatic cell segmentation - result synchronization back to remote server

6. Precautions
1. Please modify hard-coded file paths and SFTP login information before running codes to match your local operating environment
2. Disable GPU acceleration manually and switch to CPU mode if no NVIDIA independent graphics card is available
3. Do not modify the built-in excluded file rules arbitrarily, to avoid infinite loop synchronization
4. This project is optimized for Windows system; please revise file path separators when running on Linux system

7. Project Directory Structure
auto.py            Automatic cell segmentation and coordinate calculation script
autosyn2.py        Background bidirectional SFTP file synchronization script
All scripts are stored in the cellpose folder
models             Folder for saved custom Cellpose training weights
